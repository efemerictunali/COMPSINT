from __future__ import annotations

import asyncio
import json
import os
import time
from pathlib import Path
from typing import Any

import httpx

from . import __version__
from .geo import COUNTRIES, normalize

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = f"compsint/{__version__} (open-source OSINT username scanner)"
MIN_IMPORTANCE_RAW = 0.35

COUNTRY_CENTROIDS: dict[str, tuple[float, float]] = {
    "AF": (33.9, 67.7), "AL": (41.2, 20.2), "DZ": (28.0, 1.7), "AD": (42.5, 1.5), "AO": (-11.2, 17.9),
    "AR": (-38.4, -63.6), "AM": (40.1, 45.0), "AU": (-25.3, 133.8), "AT": (47.5, 14.6), "AZ": (40.1, 47.6),
    "BS": (25.0, -77.4), "BH": (26.0, 50.6), "BD": (23.7, 90.4), "BY": (53.7, 27.95), "BE": (50.5, 4.5),
    "BO": (-16.3, -63.6), "BA": (43.9, 17.7), "BR": (-14.2, -51.9), "BG": (42.7, 25.5), "KH": (12.6, 105.0),
    "CM": (7.4, 12.4), "CA": (56.1, -106.3), "CL": (-35.7, -71.5), "CN": (35.9, 104.2), "CO": (4.6, -74.3),
    "CR": (9.7, -83.8), "HR": (45.1, 15.2), "CU": (21.5, -77.8), "CY": (35.1, 33.4), "CZ": (49.8, 15.5),
    "DK": (56.3, 9.5), "DO": (18.7, -70.2), "EC": (-1.8, -78.2), "EG": (26.8, 30.8), "SV": (13.8, -88.9),
    "EE": (58.6, 25.0), "ET": (9.1, 40.5), "FI": (61.9, 25.7), "FR": (46.2, 2.2), "GE": (42.3, 43.4),
    "DE": (51.2, 10.5), "GH": (7.9, -1.0), "GR": (39.1, 21.8), "GT": (15.8, -90.2), "HN": (15.2, -86.2),
    "HK": (22.3, 114.2), "HU": (47.2, 19.5), "IS": (64.96, -19.0), "IN": (20.6, 79.0), "ID": (-0.8, 113.9),
    "IR": (32.4, 53.7), "IQ": (33.2, 43.7), "IE": (53.4, -8.2), "IL": (31.0, 34.9), "IT": (41.9, 12.6),
    "JM": (18.1, -77.3), "JP": (36.2, 138.3), "JO": (30.6, 36.2), "KZ": (48.0, 66.9), "KE": (-0.02, 37.9),
    "KR": (35.9, 127.8), "KP": (40.3, 127.5), "XK": (42.6, 20.9), "KW": (29.3, 47.5), "KG": (41.2, 74.8),
    "LV": (56.9, 24.6), "LB": (33.9, 35.9), "LY": (26.3, 17.2), "LI": (47.2, 9.6), "LT": (55.2, 23.9),
    "LU": (49.8, 6.1), "MO": (22.2, 113.5), "MK": (41.6, 21.7), "MY": (4.2, 101.98), "MV": (3.2, 73.2),
    "MT": (35.9, 14.4), "MX": (23.6, -102.6), "MD": (47.4, 28.4), "MC": (43.7, 7.4), "MN": (46.9, 103.8),
    "ME": (42.7, 19.4), "MA": (31.8, -7.1), "MZ": (-18.7, 35.5), "MM": (21.9, 95.96), "NP": (28.4, 84.1),
    "NL": (52.1, 5.3), "NZ": (-40.9, 174.9), "NI": (12.9, -85.2), "NG": (9.1, 8.7), "NO": (60.5, 8.5),
    "OM": (21.5, 55.9), "PK": (30.4, 69.3), "PS": (31.95, 35.2), "PA": (8.5, -80.8), "PY": (-23.4, -58.4),
    "PE": (-9.2, -75.0), "PH": (12.9, 121.8), "PL": (51.9, 19.1), "PT": (39.4, -8.2), "PR": (18.2, -66.6),
    "QA": (25.4, 51.2), "RO": (45.9, 24.97), "RU": (61.5, 105.3), "RW": (-1.9, 29.9), "SA": (23.9, 45.1),
    "SN": (14.5, -14.5), "RS": (44.0, 21.0), "SG": (1.35, 103.8), "SK": (48.7, 19.7), "SI": (46.2, 15.0),
    "ZA": (-30.6, 22.9), "ES": (40.5, -3.7), "LK": (7.9, 80.8), "SD": (12.9, 30.2), "SE": (60.1, 18.6),
    "CH": (46.8, 8.2), "SY": (34.8, 39.0), "TW": (23.7, 120.96), "TJ": (38.9, 71.3), "TZ": (-6.4, 34.9),
    "TH": (15.9, 100.99), "TN": (33.9, 9.5), "TR": (38.96, 35.2), "TM": (38.97, 59.6), "UG": (1.4, 32.3),
    "UA": (48.4, 31.2), "AE": (23.4, 53.8), "GB": (55.4, -3.4), "US": (39.8, -98.6), "UY": (-32.5, -55.8),
    "UZ": (41.4, 64.6), "VE": (6.4, -66.6), "VN": (14.1, 108.3), "YE": (15.6, 48.5), "ZM": (-13.1, 27.8),
    "ZW": (-19.0, 29.2), "CI": (7.5, -5.5), "SO": (5.2, 46.2), "SS": (6.9, 31.3), "TT": (10.7, -61.2),
    "BB": (13.2, -59.5), "BT": (27.5, 90.4), "BN": (4.5, 114.7), "BW": (-22.3, 24.7), "CD": (-4.0, 21.8),
    "CG": (-0.2, 15.8), "FJ": (-17.7, 178.1), "GL": (71.7, -42.6), "GN": (9.9, -9.7), "HT": (18.97, -72.3),
    "LA": (19.9, 102.5), "MG": (-18.8, 46.9), "MW": (-13.3, 34.3), "ML": (17.6, -4.0), "MU": (-20.3, 57.6),
    "NA": (-22.96, 18.5), "NE": (17.6, 8.1), "PG": (-6.3, 143.96), "SM": (43.9, 12.5), "VA": (41.9, 12.45),
    "AW": (12.5, -69.97), "BZ": (17.2, -88.5), "CV": (16.0, -24.0), "GI": (36.14, -5.35), "IM": (54.2, -4.5),
    "JE": (49.2, -2.1), "FO": (61.9, -6.9), "TC": (21.7, -71.8),
}


def cache_path() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    return Path(base) / "compsint" / "geocode.json"


class Geocoder:
    def __init__(self, online: bool = True, proxy: str | None = None):
        self.online = online
        self.proxy = proxy
        self.path = cache_path()
        try:
            self.cache: dict[str, Any] = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.cache = {}
        self._last = 0.0
        self.queries = 0

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    async def _nominatim(self, client: httpx.AsyncClient, query: str,
                         country_code: str | None) -> dict[str, Any] | None:
        key = f"{query}|{country_code or ''}"
        if key in self.cache:
            return self.cache[key]
        wait = 1.05 - (time.monotonic() - self._last)
        if wait > 0:
            await asyncio.sleep(wait)
        self._last = time.monotonic()
        params = {"q": query, "format": "jsonv2", "limit": 1, "addressdetails": 1, "accept-language": "tr,en"}
        if country_code:
            params["countrycodes"] = country_code.lower()
        try:
            resp = await client.get(NOMINATIM_URL, params=params)
            self.queries += 1
            if resp.status_code != 200:
                return None
            items = resp.json()
        except (httpx.HTTPError, ValueError):
            return None
        result = None
        if items:
            it = items[0]
            result = {
                "lat": float(it["lat"]), "lon": float(it["lon"]),
                "importance": float(it.get("importance") or 0),
                "country_code": ((it.get("address") or {}).get("country_code") or "").upper() or None,
                "display": it.get("display_name", ""),
            }
        self.cache[key] = result
        return result

    async def locate(self, locs: list[dict[str, Any]]) -> None:
        by_key: dict[str, list[dict[str, Any]]] = {}
        for loc in locs:
            by_key.setdefault(loc["key"], []).append(loc)

        client = httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, timeout=15.0, proxy=self.proxy) \
            if self.online else None
        try:
            for key, group in by_key.items():
                loc = group[0]
                coords = None
                if self.online and client is not None:
                    if loc["city"]:
                        res = await self._nominatim(client, loc["city"], loc["country_code"])
                        if res:
                            coords = (res["lat"], res["lon"], "nominatim")
                    elif key.startswith("raw:"):
                        res = await self._nominatim(client, loc["raw"], None)
                        if res and res["importance"] >= MIN_IMPORTANCE_RAW and res["country_code"] in COUNTRIES:
                            coords = (res["lat"], res["lon"], "nominatim")
                            cc = res["country_code"]
                            for g in group:
                                g["country_code"] = cc
                                g["country"] = COUNTRIES[cc]
                if coords is None and loc["country_code"] in COUNTRY_CENTROIDS:
                    lat, lon = COUNTRY_CENTROIDS[loc["country_code"]]
                    coords = (lat, lon, "country")
                for g in group:
                    if coords:
                        g["lat"], g["lon"], g["geo_source"] = coords
                    else:
                        g["lat"] = g["lon"] = None
                        g["geo_source"] = None
        finally:
            if client is not None:
                await client.aclose()
            self.save()


async def resolve_known(raw_locations: list[str], geocoder: Geocoder) -> list[dict[str, Any]]:
    out = []
    for raw in raw_locations:
        loc = normalize(raw)
        if loc is None:
            continue
        out.append(loc)
    await geocoder.locate(out)
    return out
