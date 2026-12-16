from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

DATA_FILE = Path(__file__).parent / "data" / "sites.json"

CATEGORY_LABELS = {
    "social": "Sosyal Medya",
    "video": "Video & Film",
    "music": "Müzik",
    "dev": "Yazılım",
    "gaming": "Oyun",
    "art": "Sanat & Fotoğraf",
    "blog": "Blog & Yazı",
    "business": "İş & Ödeme",
    "education": "Eğitim",
    "forum": "Forum & Topluluk",
    "shopping": "Alışveriş",
    "links": "Link Sayfaları",
    "other": "Diğer",
}


@dataclass
class Site:
    name: str
    url: str
    category: str = "other"
    check: str = "status"
    probe: str | None = None
    absent: list[str] = field(default_factory=list)
    present: list[str] = field(default_factory=list)
    absent_url: list[str] = field(default_factory=list)
    not_found_codes: list[int] = field(default_factory=lambda: [404, 410])
    headers: dict[str, str] = field(default_factory=dict)
    regex: str | None = None
    known: str | None = None
    extractor: str | None = None
    manual: bool = False
    alias_of: str | None = None

    def profile_url(self, username: str) -> str:
        return self.url.replace("{}", username)

    def probe_url(self, username: str) -> str:
        return (self.probe or self.url).replace("{}", username)

    def accepts(self, username: str) -> bool:
        return self.regex is None or re.fullmatch(self.regex, username) is not None


def load_sites(path: Path = DATA_FILE) -> list[Site]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    sites = [Site(**entry) for entry in raw]
    names = [s.name for s in sites]
    dupes = {n for n in names if names.count(n) > 1}
    if dupes:
        raise ValueError(f"sites.json içinde tekrar eden site adları: {dupes}")
    return sites
