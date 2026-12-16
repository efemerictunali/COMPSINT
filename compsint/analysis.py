from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Any

SAME_CITY_KM = 50

CITY, COUNTRY, CONFLICT, UNKNOWN = "city", "country", "conflict", "unknown"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _is_city(loc: dict[str, Any]) -> bool:
    return loc.get("key", "").startswith("city:") or (
        loc.get("key", "").startswith("raw:") and loc.get("geo_source") == "nominatim")


def infer_home(locs: list[dict[str, Any]]) -> dict[str, Any] | None:
    with_country = [l for l in locs if l.get("country_code")]
    if not with_country:
        return None
    countries = Counter(l["country_code"] for l in with_country)
    cc, c_count = countries.most_common(1)[0]
    c_share = c_count / len(with_country)

    cities = [l for l in with_country if l["country_code"] == cc and l["key"].startswith("city:")]
    city = None
    if cities:
        ck = Counter(l["key"] for l in cities)
        key, n = ck.most_common(1)[0]
        sample = next(l for l in cities if l["key"] == key)
        city = {"key": key, "label": sample["label"], "count": n, "share": n / len(with_country),
                "lat": sample.get("lat"), "lon": sample.get("lon")}

    if c_count >= 3 and c_share >= 0.6:
        confidence = "high"
    elif c_count >= 2 and c_share >= 0.4:
        confidence = "medium"
    else:
        confidence = "low"
    sample_c = next(l for l in with_country if l["country_code"] == cc)
    return {
        "country_code": cc, "country": sample_c.get("country") or cc, "count": c_count, "share": c_share,
        "total": len(with_country), "city": city, "confidence": confidence,
    }


def reference_from_home(home: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not home or home["confidence"] == "low":
        return []
    ref = {"country_code": home["country_code"], "key": None, "lat": None, "lon": None}
    if home["city"] and home["city"]["count"] >= 2:
        ref.update(key=home["city"]["key"], lat=home["city"]["lat"], lon=home["city"]["lon"])
    return [ref]


def match(loc: dict[str, Any], refs: list[dict[str, Any]]) -> dict[str, Any]:
    if not loc or not refs:
        return {"status": UNKNOWN, "km": None}
    best: dict[str, Any] = {"status": None, "km": None}
    rank = {CITY: 0, COUNTRY: 1, UNKNOWN: 2, CONFLICT: 3}
    for ref in refs:
        km = None
        if None not in (loc.get("lat"), loc.get("lon"), ref.get("lat"), ref.get("lon")):
            km = haversine_km(loc["lat"], loc["lon"], ref["lat"], ref["lon"])
        loc_precise = _is_city(loc)
        ref_precise = ref.get("key") is not None and ref["key"].startswith(("city:", "raw:"))
        if (ref.get("key") and loc["key"] == ref["key"]) or (
                km is not None and loc_precise and ref_precise and km <= SAME_CITY_KM):
            status = CITY
        elif loc.get("country_code") and ref.get("country_code"):
            status = COUNTRY if loc["country_code"] == ref["country_code"] else CONFLICT
        else:
            status = UNKNOWN
        cand = {"status": status, "km": round(km) if km is not None else None}
        if best["status"] is None or rank[status] < rank[best["status"]]:
            best = cand
    return best


def username_consistency(found: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    stats: dict[str, Counter] = defaultdict(Counter)
    for f in found:
        if f.get("loc") and f.get("match"):
            stats[f["username"]][f["match"]["status"]] += 1
    out = {}
    for user, c in stats.items():
        judged = c[CITY] + c[COUNTRY] + c[CONFLICT]
        out[user] = {
            "located": sum(c.values()), "match": c[CITY] + c[COUNTRY], "conflict": c[CONFLICT],
            "score": (c[CITY] + c[COUNTRY]) / judged if judged else None,
        }
    return out


def analyze(found: list[dict[str, Any]], known: list[dict[str, Any]]) -> dict[str, Any]:
    locs = [f["loc"] for f in found if f.get("loc")]
    home = infer_home(locs)
    refs = known or reference_from_home(home)
    for f in found:
        f["match"] = match(f["loc"], refs) if f.get("loc") else None
    return {
        "home": home,
        "reference": "known" if known else ("inferred" if refs else None),
        "consistency": username_consistency(found),
        "conflicts": sum(1 for f in found if f.get("match") and f["match"]["status"] == CONFLICT),
    }
