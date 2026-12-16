from __future__ import annotations

import asyncio
import base64
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import __version__, geo
from .scanner import FOUND, MANUAL, UNKNOWN, Result, Scanner
from .sites import CATEGORY_LABELS

TEMPLATE_DIR = Path(__file__).parent / "templates"
MAX_IMAGE_BYTES = 3 * 1024 * 1024


def drop_shared_default_avatars(results: list[Result]) -> None:
    users_by_img: dict[tuple[str, str], set[str]] = defaultdict(set)
    for r in results:
        av = r.profile.get("avatar")
        if r.status == FOUND and av:
            users_by_img[(r.site.name, av)].add(r.username)
    for r in results:
        av = r.profile.get("avatar")
        if av and len(users_by_img.get((r.site.name, av), ())) > 1:
            r.profile["avatar"] = ""


async def embed_images(sc: Scanner, results: list[Result], on_progress=None) -> None:
    urls = sorted({r.profile["avatar"] for r in results
                   if r.status == FOUND and r.profile.get("avatar", "").startswith("http")})
    cache: dict[str, str] = {}

    async def one(url: str) -> None:
        try:
            resp = await sc.fetch(url, headers={"Accept": "image/avif,image/webp,image/*,*/*;q=0.8"})
            ctype = resp.headers.get("content-type", "").split(";")[0].strip().lower()
            if resp.status_code == 200 and ctype.startswith("image/") and len(resp.content) <= MAX_IMAGE_BYTES \
                    and "svg" not in ctype:
                cache[url] = f"data:{ctype};base64,{base64.b64encode(resp.content).decode()}"
        except Exception:
            pass
        if on_progress:
            on_progress()

    await asyncio.gather(*(one(u) for u in urls))
    for r in results:
        av = r.profile.get("avatar")
        if av in cache:
            r.profile["avatar"] = cache[av]


def build_data(target: str, usernames: list[dict[str, str]], results: list[Result], n_sites: int,
               n_manual: int = 0) -> dict[str, Any]:
    found, unresolved = [], []
    for r in results:
        if r.status == FOUND:
            p = r.profile
            loc = geo.normalize(p.get("location", "")) if p.get("location") else None
            found.append({
                "site": r.site.name, "category": r.site.category, "username": r.username, "url": r.url,
                "avatar": p.get("avatar", ""), "name": p.get("name", ""), "bio": p.get("bio", ""),
                "location": p.get("location", ""), "loc": loc, "fields": p.get("fields", []),
            })
        elif r.status in (UNKNOWN, MANUAL):
            reason = "giriş/bot koruması: manuel kontrol" if r.status == MANUAL else r.reason
            unresolved.append({"site": r.site.name, "category": r.site.category, "username": r.username,
                               "url": r.url, "reason": reason, "status": r.status})
    found_pairs = {(r.site.name, r.username) for r in results if r.status == FOUND}
    alias_of = {r.site.name: r.site.alias_of for r in results if r.site.alias_of}
    for f in found:
        parent = alias_of.get(f["site"])
        if parent and (parent, f["username"]) in found_pairs and f["loc"]:
            f["loc"] = None
            f["fields"] = f["fields"] + [["Not", f"{parent} hesabıyla aynı; konum analizde bir kez sayıldı"]]
    found.sort(key=lambda f: (f["site"].lower(), f["username"]))
    unresolved.sort(key=lambda u: (u["username"], u["site"].lower()))
    return {
        "version": __version__,
        "target": target,
        "generated_at": datetime.now().strftime("%d.%m.%Y %H:%M"),
        "usernames": usernames,
        "categories": CATEGORY_LABELS,
        "stats": {"sites": n_sites - n_manual, "manual_sites": n_manual,
                  "unresolved_sites": len({u["site"] for u in unresolved})},
        "found": found,
        "unresolved": unresolved,
    }


def render_html(data: dict[str, Any]) -> str:
    env = Environment(loader=FileSystemLoader(TEMPLATE_DIR), autoescape=select_autoescape(["html"]))
    return env.get_template("report.html").render(data=data, target=data["target"])


def write_report(data: dict[str, Any], path: Path, json_path: Path | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_html(data), encoding="utf-8")
    if json_path:
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
