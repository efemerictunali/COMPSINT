from __future__ import annotations

import asyncio
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable
from urllib.parse import urlsplit

import httpx

from .dns import DNSCache
from .dns import install as install_dns
from .sites import Site

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
DEFAULT_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
    "Accept-Language": "en-US,en;q=0.9",
}

FOUND, NOT_FOUND, UNKNOWN, INVALID, MANUAL = "found", "not_found", "unknown", "invalid", "manual"

_BLOCK_MARKERS = (
    "cf-browser-verification", "<title>Just a moment...</title>",
    "Attention Required! | Cloudflare", "captcha-delivery.com", "px-captcha",
    "Request unsuccessful. Incapsula", "<title>Client Challenge</title>",
    "Checking your browser", "Making sure you&#39;re not a bot",
    "icon.gardrops.com/favicon.ico?_t=",
)


class HostUnreachable(Exception):
    pass


@dataclass
class Result:
    site: Site
    username: str
    status: str
    url: str
    reason: str = ""
    http_status: int | None = None
    body: str = field(default="", repr=False)
    final_url: str = ""
    profile: dict[str, Any] = field(default_factory=dict)

    def json(self) -> Any | None:
        try:
            return json.loads(self.body)
        except (ValueError, TypeError):
            return None


def _is_blocked(code: int, body: str) -> bool:
    if code in (403, 429, 503, 999) or code >= 500:
        return True
    head = body[:20000]
    return any(m in head for m in _BLOCK_MARKERS)


def evaluate(site: Site, code: int, body: str, final_url: str = "") -> tuple[str, str]:
    if code in site.not_found_codes:
        return NOT_FOUND, f"HTTP {code}"
    if any(marker in final_url for marker in site.absent_url):
        return NOT_FOUND, "yok-sayfasına yönlendirildi"
    if site.check == "message" and 200 <= code < 300:
        for marker in site.absent:
            if marker in body:
                return NOT_FOUND, "yok-işareti bulundu"
        if site.present and not any(m in body for m in site.present):
            if _is_blocked(code, body):
                return UNKNOWN, "bot koruması"
            return NOT_FOUND, "var-işareti bulunamadı"
    if _is_blocked(code, body):
        return UNKNOWN, "bot koruması / erişim engeli" if code < 500 else f"sunucu hatası (HTTP {code})"
    if 200 <= code < 300:
        return FOUND, f"HTTP {code}"
    if 300 <= code < 400:
        return NOT_FOUND, "yönlendirme"
    return UNKNOWN, f"beklenmeyen HTTP {code}"


class Scanner:
    def __init__(self, timeout: float = 15.0, concurrency: int = 20, per_host: int = 3,
                 proxy: str | None = None, retries: int = 1, doh: bool = True):
        self.timeout = timeout
        self.sem = asyncio.Semaphore(concurrency)
        self.per_host = per_host
        self.host_sems: dict[str, asyncio.Semaphore] = defaultdict(lambda: asyncio.Semaphore(per_host))
        self.retries = retries
        self.proxy = proxy
        self.dead_hosts: dict[str, str] = {}
        self._host_failures: Counter[str] = Counter()
        self.client = httpx.AsyncClient(
            headers=DEFAULT_HEADERS,
            timeout=httpx.Timeout(timeout, connect=min(8.0, timeout), pool=timeout * 2),
            follow_redirects=True,
            proxy=proxy,
            limits=httpx.Limits(max_connections=concurrency * 2, max_keepalive_connections=concurrency,
                                keepalive_expiry=10),
        )
        self.dns: DNSCache | None = None
        if not proxy:
            self.dns = DNSCache(doh=doh)
            if not install_dns(self.client._transport, self.dns):
                self.dns = None

    async def warmup_dns(self, urls: list[str],
                         on_progress: Callable[[int, int], None] | None = None) -> None:
        if self.dns is None:
            return
        hosts = sorted({urlsplit(u).hostname for u in urls if urlsplit(u).hostname})
        done = 0

        async def one(h: str) -> str | None:
            nonlocal done
            ip = await self.dns.resolve(h)
            done += 1
            if on_progress:
                on_progress(done, len(hosts))
            return ip

        ips = await asyncio.gather(*(one(h) for h in hosts))
        for host, ip in zip(hosts, ips):
            if ip is None:
                self.dead_hosts[host] = "DNS çözümlenemedi (erişim engeli olabilir)"

    async def close(self) -> None:
        await self.client.aclose()
        if self.dns is not None:
            await self.dns.aclose()

    async def __aenter__(self) -> "Scanner":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.close()

    async def fetch(self, url: str, headers: dict[str, str] | None = None,
                    follow_redirects: bool = True) -> httpx.Response:
        host = urlsplit(url).hostname or ""
        last_exc: Exception | None = None
        for attempt in range(self.retries + 1):
            if host in self.dead_hosts:
                raise HostUnreachable(self.dead_hosts[host])
            async with self.sem, self.host_sems[host]:
                if host in self.dead_hosts:
                    raise HostUnreachable(self.dead_hosts[host])
                try:
                    resp = await self.client.get(url, headers=headers, follow_redirects=follow_redirects)
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_exc, resp = exc, None
            if resp is not None:
                self._host_failures[host] = 0
                if resp.status_code == 429 and attempt < self.retries:
                    await asyncio.sleep(2.0 * (attempt + 1))
                    continue
                return resp
            if isinstance(last_exc, httpx.ConnectError):
                self._host_failures[host] += 1
                if self._host_failures[host] >= 3:
                    self.dead_hosts[host] = "bağlantı kurulamıyor (erişim engeli olabilir)"
            if isinstance(last_exc, httpx.TimeoutException):
                break
            if attempt < self.retries:
                await asyncio.sleep(1.0 * (attempt + 1))
        assert last_exc is not None
        raise last_exc

    async def check(self, site: Site, username: str) -> Result:
        url = site.profile_url(username)
        if site.manual:
            return Result(site, username, MANUAL, url, "otomatik doğrulanamıyor")
        if not site.accepts(username):
            return Result(site, username, INVALID, url, "bu sitede geçersiz kullanıcı adı biçimi")
        probe = site.probe_url(username)
        try:
            resp = await self.fetch(probe, headers=site.headers or None)
        except HostUnreachable as exc:
            return Result(site, username, UNKNOWN, url, str(exc))
        except httpx.TimeoutException as exc:
            kind = {"ConnectTimeout": "bağlantı", "ReadTimeout": "okuma", "PoolTimeout": "havuz",
                    "WriteTimeout": "yazma"}.get(type(exc).__name__, type(exc).__name__)
            return Result(site, username, UNKNOWN, url, f"zaman aşımı ({kind})")
        except httpx.HTTPError as exc:
            return Result(site, username, UNKNOWN, url, f"bağlantı hatası: {type(exc).__name__}")
        body = resp.text
        status, reason = evaluate(site, resp.status_code, body, str(resp.url))
        return Result(site, username, status, url, reason, resp.status_code, body, str(resp.url))

    async def scan(self, sites: list[Site], usernames: list[str],
                   on_result: Callable[[Result], None] | None = None,
                   enrich: Callable[["Scanner", Result], Awaitable[None]] | None = None,
                   on_dns: Callable[[int, int], None] | None = None) -> list[Result]:
        async def one(site: Site, user: str) -> Result:
            res = await self.check(site, user)
            if res.status == FOUND and enrich is not None:
                try:
                    await enrich(self, res)
                except Exception as exc:
                    res.profile.setdefault("_error", f"{type(exc).__name__}: {exc}")
            res.body = ""
            if on_result:
                on_result(res)
            return res

        await self.warmup_dns([s.probe_url("x") for s in sites if not s.manual], on_progress=on_dns)
        tasks = [one(s, u) for u in usernames for s in sites]
        return list(await asyncio.gather(*tasks))
