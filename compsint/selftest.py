from __future__ import annotations

import asyncio
import json
import random
import string

from .scanner import FOUND, NOT_FOUND, Scanner
from .sites import Site


def random_username() -> str:
    rnd = random.Random()
    return rnd.choice(string.ascii_lowercase) + "".join(
        rnd.choice(string.ascii_lowercase + string.digits) for _ in range(11))


async def run_selftest(sites: list[Site], timeout: float = 20.0, proxy: str | None = None) -> list[dict]:
    fake = random_username()
    targets = [s for s in sites if not s.manual and s.known]
    async with Scanner(timeout=timeout, proxy=proxy, concurrency=30) as sc:
        async def one(site: Site) -> dict:
            known, missing = await asyncio.gather(sc.check(site, site.known), sc.check(site, fake))
            if known.status == FOUND and missing.status == NOT_FOUND:
                verdict = "OK"
            elif known.status == FOUND and missing.status == FOUND:
                verdict = "FALSE_POSITIVE"
            elif known.status == NOT_FOUND:
                verdict = "FALSE_NEGATIVE"
            else:
                verdict = "UNRELIABLE"
            return {
                "site": site.name, "verdict": verdict,
                "known": f"{known.status} ({known.reason})",
                "fake": f"{missing.status} ({missing.reason})",
            }
        return list(await asyncio.gather(*(one(s) for s in targets)))


def print_report(rows: list[dict], as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return
    from rich.console import Console
    from rich.table import Table

    order = {"FALSE_POSITIVE": 0, "FALSE_NEGATIVE": 1, "UNRELIABLE": 2, "OK": 3}
    rows = sorted(rows, key=lambda r: (order[r["verdict"]], r["site"]))
    colors = {"OK": "green", "FALSE_POSITIVE": "red", "FALSE_NEGATIVE": "yellow", "UNRELIABLE": "magenta"}
    table = Table(title="Site self-test")
    for col in ("Site", "Sonuç", "Bilinen hesap", "Rastgele hesap"):
        table.add_column(col)
    for r in rows:
        c = colors[r["verdict"]]
        table.add_row(r["site"], f"[{c}]{r['verdict']}[/{c}]", r["known"], r["fake"])
    console = Console()
    console.print(table)
    ok = sum(r["verdict"] == "OK" for r in rows)
    console.print(f"[bold]{ok}/{len(rows)}[/bold] site doğru çalışıyor.")
