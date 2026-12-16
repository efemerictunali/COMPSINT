from __future__ import annotations

import asyncio
import socket
from typing import Any

import httpcore


DOH_URL = "https://1.1.1.1/dns-query"


class DNSCache:
    def __init__(self, timeout: float = 4.0, concurrency: int = 8, doh: bool = True, doh_after: float = 1.0):
        self.timeout = timeout
        self.doh = doh
        self.doh_after = doh_after
        self.ips: dict[str, str] = {}
        self.failed: set[str] = set()
        self.via_doh: set[str] = set()
        self._locks: dict[str, asyncio.Lock] = {}
        self._sem = asyncio.Semaphore(concurrency)
        self._doh_sem = asyncio.Semaphore(32)
        self._doh_client: Any = None

    async def _system(self, host: str) -> str | None:
        loop = asyncio.get_running_loop()
        tries = 1 if self.doh else 2
        async with self._sem:
            for attempt in range(tries):
                try:
                    infos = await asyncio.wait_for(
                        loop.getaddrinfo(host, 443, type=socket.SOCK_STREAM), self.timeout)
                    v4 = [i[4][0] for i in infos if i[0] == socket.AF_INET]
                    v6 = [i[4][0] for i in infos if i[0] == socket.AF_INET6]
                    ip = (v4 or v6 or [None])[0]
                    if ip:
                        return ip
                except (OSError, asyncio.TimeoutError):
                    pass
                if attempt + 1 < tries:
                    await asyncio.sleep(0.3)
        return None

    async def _doh(self, host: str) -> str | None:
        import httpx
        if self._doh_client is None:
            self._doh_client = httpx.AsyncClient(timeout=5.0, headers={"Accept": "application/dns-json"})
        async with self._doh_sem:
            for _ in range(2):
                try:
                    resp = await self._doh_client.get(DOH_URL, params={"name": host, "type": "A"})
                    data = resp.json()
                    for ans in data.get("Answer", []):
                        if ans.get("type") == 1:
                            return ans["data"]
                    if data.get("Status") == 3:
                        return None
                except Exception:
                    pass
        return None

    async def _lookup(self, host: str) -> tuple[str | None, bool]:
        sys_task = asyncio.create_task(self._system(host))
        if not self.doh:
            return await sys_task, False
        await asyncio.wait({sys_task}, timeout=self.doh_after)
        if sys_task.done() and sys_task.result():
            return sys_task.result(), False
        doh_task = asyncio.create_task(self._doh(host))
        pending = {t for t in (sys_task, doh_task) if not t.done()}
        while pending:
            done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
            for t in done:
                if t.result():
                    for p in pending:
                        p.cancel()
                    return t.result(), t is doh_task
        return (doh_task.result() if doh_task.done() else None), True

    async def aclose(self) -> None:
        if self._doh_client is not None:
            await self._doh_client.aclose()

    async def resolve(self, host: str) -> str | None:
        if host in self.ips:
            return self.ips[host]
        if host in self.failed:
            return None
        lock = self._locks.setdefault(host, asyncio.Lock())
        async with lock:
            if host in self.ips:
                return self.ips[host]
            if host in self.failed:
                return None
            ip, by_doh = await self._lookup(host)
            if ip and by_doh:
                self.via_doh.add(host)
            if ip:
                self.ips[host] = ip
                return ip
            self.failed.add(host)
            return None


class CachedDNSBackend(httpcore.AsyncNetworkBackend):
    def __init__(self, cache: DNSCache):
        self.cache = cache
        self._inner = httpcore.AnyIOBackend()

    async def connect_tcp(self, host: str, port: int, timeout: float | None = None,
                          local_address: str | None = None, socket_options: Any = None):
        ip = await self.cache.resolve(host)
        if ip is None:
            raise httpcore.ConnectError(f"DNS çözümlenemedi: {host}")
        return await self._inner.connect_tcp(ip, port, timeout=timeout, local_address=local_address,
                                             socket_options=socket_options)

    async def connect_unix_socket(self, path: str, timeout: float | None = None, socket_options: Any = None):
        return await self._inner.connect_unix_socket(path, timeout=timeout, socket_options=socket_options)

    async def sleep(self, seconds: float) -> None:
        await self._inner.sleep(seconds)


def install(client_transport: Any, cache: DNSCache) -> bool:
    pool = getattr(client_transport, "_pool", None)
    if pool is None or not hasattr(pool, "_network_backend"):
        return False
    pool._network_backend = CachedDNSBackend(cache)
    return True
