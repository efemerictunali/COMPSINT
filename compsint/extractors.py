from __future__ import annotations

import asyncio
import html
import json
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .scanner import Result, Scanner

try:
    import lxml
    PARSER = "lxml"
except ImportError:
    PARSER = "html.parser"

Extractor = Callable[[Scanner, Result], Awaitable[dict[str, Any]]]
EXTRACTORS: dict[str, Extractor] = {}


def extractor(name: str):
    def deco(fn: Extractor) -> Extractor:
        EXTRACTORS[name] = fn
        return fn
    return deco


def clean(value: Any, limit: int = 600) -> str:
    if value is None:
        return ""
    text = str(value)
    if "<" in text and ">" in text:
        text = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>", " ", text)
        text = BeautifulSoup(text, "html.parser").get_text("")
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit] + ("…" if len(text) > limit else "")


def ts(value: Any, ms: bool = False) -> str:
    if value in (None, "", 0):
        return ""
    try:
        if isinstance(value, (int, float)) or str(value).isdigit():
            v = float(value) / (1000 if ms else 1)
            return datetime.fromtimestamp(v, tz=timezone.utc).strftime("%Y-%m-%d")
        return str(value)[:10]
    except (ValueError, OSError, OverflowError):
        return ""


def fields(*pairs: tuple[str, Any]) -> list[list[str]]:
    out = []
    for label, value in pairs:
        if value is None or value == "" or value == [] or value is False:
            continue
        out.append([label, clean(value, 300) if not isinstance(value, (int, float)) else f"{value:,}".replace(",", ".")])
    return out


def profile(name=None, bio=None, location=None, avatar=None, extra=None) -> dict[str, Any]:
    return {
        "name": clean(name, 150),
        "bio": clean(bio),
        "location": clean(location, 150),
        "avatar": avatar or "",
        "fields": extra or [],
    }


async def get_json(sc: Scanner, url: str, headers: dict | None = None) -> Any | None:
    try:
        resp = await sc.fetch(url, headers=headers)
    except Exception:
        return None
    if resp.status_code != 200:
        return None
    try:
        return resp.json()
    except ValueError:
        return None


_DEFAULT_IMG_HINTS = ("default", "placeholder", "logo", "favicon", "og-image", "og_image", "ogimage",
                      "social-share", "share-image", "sharing", "opengraph", "brand", "meta-image",
                      "twitter-card", "/static/", "apple-touch", "banner",
                      "no_avatar", "/resimler/avatar.png")


def looks_default_image(url: str) -> bool:
    low = url.lower()
    return any(h in low for h in _DEFAULT_IMG_HINTS)


async def parse_meta(body: str, base_url: str) -> dict[str, Any]:
    return await asyncio.to_thread(_parse_meta_sync, body, base_url)


def _parse_meta_sync(body: str, base_url: str) -> dict[str, Any]:
    soup = BeautifulSoup(body[:1_500_000], PARSER)

    def meta(*keys: str) -> str:
        for k in keys:
            tag = soup.find("meta", attrs={"property": k}) or soup.find("meta", attrs={"name": k})
            if tag and tag.get("content"):
                return tag["content"].strip()
        return ""

    title = meta("og:title", "twitter:title") or (soup.title.string.strip() if soup.title and soup.title.string else "")
    desc = meta("og:description", "twitter:description", "description")
    image = meta("og:image", "og:image:url", "twitter:image", "twitter:image:src")
    location = ""

    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(script.string or "")
        except (ValueError, TypeError):
            continue
        items = data if isinstance(data, list) else [data]
        for item in items:
            if not isinstance(item, dict):
                continue
            if item.get("@type") == "ProfilePage" and isinstance(item.get("mainEntity"), dict):
                item = item["mainEntity"]
            if item.get("@type") in ("Person", "Organization"):
                title = item.get("name") or title
                desc = item.get("description") or desc
                img = item.get("image")
                if isinstance(img, dict):
                    img = img.get("url") or img.get("contentUrl")
                if isinstance(img, str):
                    image = img
                loc = item.get("homeLocation") or item.get("address") or item.get("location")
                if isinstance(loc, dict):
                    loc = loc.get("name") or ", ".join(
                        str(loc[k]) for k in ("addressLocality", "addressRegion", "addressCountry") if loc.get(k))
                if isinstance(loc, str):
                    location = loc

    if not location:
        tag = soup.find(attrs={"itemprop": re.compile(r"^(homeLocation|addressLocality|location)$")})
        if tag:
            location = tag.get("content") or tag.get_text(" ")

    if image:
        image = urljoin(base_url, image)
        if looks_default_image(image):
            image = ""
    return profile(name=title, bio=desc, location=location, avatar=image)


async def generic(sc: Scanner, res: Result) -> dict[str, Any]:
    body, base = res.body, res.final_url or res.url
    if res.site.probe:
        try:
            resp = await sc.fetch(res.url)
            body, base = resp.text, str(resp.url)
        except Exception:
            return profile()
    if "<html" not in body[:5000].lower() and "<meta" not in body[:20000].lower():
        return profile()
    return await parse_meta(body, base)


@extractor("github")
async def _github(sc, res):
    headers = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    d = await get_json(sc, f"https://api.github.com/users/{res.username}", headers)
    if not d:
        return await parse_meta(res.body, res.final_url)
    return profile(d.get("name"), d.get("bio"), d.get("location"), d.get("avatar_url"), fields(
        ("Şirket", d.get("company")), ("Web sitesi", d.get("blog")), ("E-posta", d.get("email")),
        ("Twitter", d.get("twitter_username")), ("Public repo", d.get("public_repos")),
        ("Takipçi", d.get("followers")), ("Katılım", ts(d.get("created_at")))))


@extractor("gitlab")
async def _gitlab(sc, res):
    lst = res.json() or []
    if not lst:
        return profile()
    uid = lst[0]["id"]
    d = await get_json(sc, f"https://gitlab.com/api/v4/users/{uid}") or lst[0]
    return profile(d.get("name"), d.get("bio"), d.get("location"), d.get("avatar_url"), fields(
        ("Unvan", d.get("job_title")), ("Kurum", d.get("organization")), ("E-posta", d.get("public_email")),
        ("Web sitesi", d.get("website_url")), ("LinkedIn", d.get("linkedin")), ("Twitter", d.get("twitter")),
        ("Discord", d.get("discord")), ("Katılım", ts(d.get("created_at")))))


@extractor("gitea")
async def _gitea(sc, res):
    d = res.json() or {}
    return profile(d.get("full_name"), d.get("description"), d.get("location"), d.get("avatar_url"), fields(
        ("Web sitesi", d.get("website")), ("Takipçi", d.get("followers_count")), ("Katılım", ts(d.get("created")))))


@extractor("dockerhub")
async def _dockerhub(sc, res):
    d = res.json() or {}
    return profile(d.get("full_name"), None, d.get("location"), d.get("gravatar_url"), fields(
        ("Şirket", d.get("company")), ("Web sitesi", d.get("profile_url")), ("Katılım", ts(d.get("date_joined")))))


@extractor("crates")
async def _crates(sc, res):
    d = (res.json() or {}).get("user", {})
    return profile(d.get("name"), None, None, d.get("avatar"), fields(("GitHub", d.get("url"))))


@extractor("codewars")
async def _codewars(sc, res):
    d = res.json() or {}
    rank = (d.get("ranks") or {}).get("overall") or {}
    return profile(d.get("name"), None, None, None, fields(
        ("Klan", d.get("clan")), ("Seviye", rank.get("name")), ("Onur puanı", d.get("honor")),
        ("Yetenekler", ", ".join(d.get("skills") or []))))


@extractor("codeforces")
async def _codeforces(sc, res):
    lst = (res.json() or {}).get("result") or [{}]
    d = lst[0]
    name = " ".join(x for x in (d.get("firstName"), d.get("lastName")) if x)
    loc = ", ".join(x for x in (d.get("city"), d.get("country")) if x)
    avatar = d.get("titlePhoto") or d.get("avatar")
    if avatar and "no-title" in avatar:
        avatar = None
    return profile(name, None, loc, avatar, fields(
        ("Kurum", d.get("organization")), ("Rating", d.get("rating")), ("Rütbe", d.get("rank")),
        ("Kayıt", ts(d.get("registrationTimeSeconds")))))


@extractor("devto")
async def _devto(sc, res):
    d = res.json() or {}
    return profile(d.get("name"), d.get("summary"), d.get("location"), d.get("profile_image"), fields(
        ("Twitter", d.get("twitter_username")), ("GitHub", d.get("github_username")),
        ("Web sitesi", d.get("website_url")), ("Katılım", d.get("joined_at"))))


@extractor("hackernews")
async def _hn(sc, res):
    d = res.json() or {}
    return profile(None, d.get("about"), None, None, fields(
        ("Karma", d.get("karma")), ("Katılım", ts(d.get("created")))))


@extractor("keybase")
async def _keybase(sc, res):
    them = (res.json() or {}).get("them") or [None]
    d = them[0] or {}
    p = d.get("profile") or {}
    pic = ((d.get("pictures") or {}).get("primary") or {}).get("url")
    proofs = (d.get("proofs_summary") or {}).get("all") or []
    proof_txt = ", ".join(f"{x.get('proof_type')}: {x.get('nametag')}" for x in proofs[:10])
    return profile(p.get("full_name"), p.get("bio"), p.get("location"), pic, fields(
        ("Doğrulanmış hesaplar", proof_txt)))


@extractor("instagram")
async def _instagram(sc, res):
    u = ((res.json() or {}).get("data") or {}).get("user") or {}
    return profile(u.get("full_name"), u.get("biography"), None,
                   u.get("profile_pic_url_hd") or u.get("profile_pic_url"), fields(
        ("Takipçi", (u.get("edge_followed_by") or {}).get("count")),
        ("Takip", (u.get("edge_follow") or {}).get("count")),
        ("Gizli hesap", "Evet" if u.get("is_private") else None),
        ("Kategori", u.get("category_name")), ("Dış link", u.get("external_url"))))


@extractor("reddit")
async def _reddit(sc, res):
    d = (res.json() or {}).get("data") or {}
    sub = d.get("subreddit") or {}
    avatar = (d.get("snoovatar_img") or d.get("icon_img") or "").split("?")[0]
    return profile(sub.get("title"), sub.get("public_description"), None, avatar, fields(
        ("Toplam karma", d.get("total_karma")), ("Katılım", ts(d.get("created_utc")))))


@extractor("telegram")
async def _telegram(sc, res):
    soup = await asyncio.to_thread(BeautifulSoup, res.body, PARSER)

    def txt(cls):
        tag = soup.find(class_=cls)
        return tag.get_text(" ") if tag else None

    img = soup.find("img", class_="tgme_page_photo_image")
    return profile(txt("tgme_page_title"), txt("tgme_page_description"), None,
                   img.get("src") if img else None, fields(("Üye/abone", txt("tgme_page_extra"))))


_LOC_FIELD = re.compile(
    r"(📍|🌍|🌎|🌏|\b(location|konum|lokasyon|yer|city|şehir|sehir|based in|from|ort|wohnort|standort|"
    r"ubicación|ubicacion|lieu|ville|localização|città|место)\b)", re.I)


@extractor("mastodon")
async def _mastodon(sc, res):
    d = res.json() or {}
    extra, loc = [], None
    for f in d.get("fields") or []:
        name, value = clean(f.get("name"), 60), clean(f.get("value"), 200)
        if not loc and _LOC_FIELD.search(name):
            loc = value
        extra.append([name, value])
    avatar = d.get("avatar")
    if avatar and "missing" in avatar:
        avatar = None
    return profile(d.get("display_name"), d.get("note"), loc, avatar, extra + fields(
        ("Takipçi", d.get("followers_count")), ("Katılım", ts(d.get("created_at")))))


@extractor("bluesky")
async def _bluesky(sc, res):
    d = res.json() or {}
    return profile(d.get("displayName"), d.get("description"), None, d.get("avatar"), fields(
        ("Takipçi", d.get("followersCount")), ("Gönderi", d.get("postsCount")), ("Katılım", ts(d.get("createdAt")))))


@extractor("gravatar")
async def _gravatar(sc, res):
    e = ((res.json() or {}).get("entry") or [{}])[0]
    accounts = ", ".join(f"{a.get('shortname')}: {a.get('url')}" for a in (e.get("accounts") or [])[:10])
    return profile(e.get("displayName"), e.get("aboutMe"), e.get("currentLocation"),
                   (e.get("thumbnailUrl") or "") + "?s=400" if e.get("thumbnailUrl") else None, fields(
        ("Meslek", e.get("job_title")), ("Şirket", e.get("company")), ("Bağlı hesaplar", accounts)))


@extractor("myanimelist")
async def _mal(sc, res):
    d = (res.json() or {}).get("data") or {}
    img = ((d.get("images") or {}).get("jpg") or {}).get("image_url")
    return profile(None, None, d.get("location"), img, fields(
        ("Cinsiyet", d.get("gender")), ("Doğum günü", ts(d.get("birthday"))), ("Katılım", ts(d.get("joined")))))


@extractor("duolingo")
async def _duolingo(sc, res):
    users = (res.json() or {}).get("users") or [{}]
    d = users[0]
    pic = d.get("picture") or ""
    if pic.startswith("//"):
        pic = "https:" + pic
    if pic and "defaults" not in pic:
        pic += "/xlarge"
    else:
        pic = None
    return profile(d.get("name"), d.get("bio"), None, pic, fields(
        ("Öğrendiği dil", d.get("learningLanguage")), ("Ana dil", d.get("fromLanguage")),
        ("Seri (gün)", d.get("streak")), ("Toplam XP", d.get("totalXp")), ("Katılım", ts(d.get("creationDate")))))


@extractor("scratch")
async def _scratch(sc, res):
    d = res.json() or {}
    p = d.get("profile") or {}
    return profile(None, p.get("bio"), p.get("country"), (p.get("images") or {}).get("90x90"), fields(
        ("Ne üzerinde çalışıyor", p.get("status")), ("Katılım", ts((d.get("history") or {}).get("joined")))))


@extractor("wattpad")
async def _wattpad(sc, res):
    d = res.json() or {}
    return profile(d.get("name"), d.get("description"), d.get("location"), d.get("avatar"), fields(
        ("Takipçi", d.get("numFollowers")), ("Katılım", ts(d.get("createDate")))))


@extractor("speedrun")
async def _speedrun(sc, res):
    d = (res.json() or {}).get("data") or {}
    loc = d.get("location") or {}
    country = ((loc.get("country") or {}).get("names") or {}).get("international")
    region = ((loc.get("region") or {}).get("names") or {}).get("international")
    img = ((d.get("assets") or {}).get("image") or {}).get("uri")
    return profile((d.get("names") or {}).get("international"), None, region or country, img, fields(
        ("Twitch", (d.get("twitch") or {}).get("uri")), ("YouTube", (d.get("youtube") or {}).get("uri")),
        ("Twitter", (d.get("twitter") or {}).get("uri")), ("Katılım", ts(d.get("signup")))))


@extractor("chesscom")
async def _chesscom(sc, res):
    d = res.json() or {}
    country = (d.get("country") or "").rstrip("/").rsplit("/", 1)[-1] or None
    return profile(d.get("name"), None, d.get("location") or country, d.get("avatar"), fields(
        ("Ülke kodu", country), ("Unvan", d.get("title")), ("Takipçi", d.get("followers")),
        ("Katılım", ts(d.get("joined")))))


@extractor("lichess")
async def _lichess(sc, res):
    d = res.json() or {}
    p = d.get("profile") or {}
    name = p.get("realName") or " ".join(x for x in (p.get("firstName"), p.get("lastName")) if x)
    loc = p.get("location") or p.get("flag") or p.get("country")
    return profile(name, p.get("bio"), loc, None, fields(
        ("Bayrak", p.get("flag") or p.get("country")), ("FIDE", p.get("fideRating")),
        ("Oynanan oyun", (d.get("count") or {}).get("all")), ("Katılım", ts(d.get("createdAt"), ms=True))))


@extractor("steam")
async def _steam(sc, res):
    try:
        resp = await sc.fetch(f"https://steamcommunity.com/id/{res.username}/?xml=1")
        root = ET.fromstring(resp.content)
    except Exception:
        return await parse_meta(res.body, res.final_url)

    def g(tag):
        el = root.find(tag)
        return el.text.strip() if el is not None and el.text else None

    return profile(g("realname") or g("steamID"), g("summary"), g("location"), g("avatarFull"), fields(
        ("Steam adı", g("steamID")), ("SteamID64", g("steamID64")), ("Üyelik", g("memberSince"))))


@extractor("mixcloud")
async def _mixcloud(sc, res):
    d = res.json() or {}
    loc = ", ".join(x for x in (d.get("city"), d.get("country")) if x)
    pics = d.get("pictures") or {}
    return profile(d.get("name"), d.get("biog"), loc, pics.get("extra_large") or pics.get("large"), fields(
        ("Takipçi", d.get("follower_count")), ("Katılım", ts(d.get("created_time")))))


@extractor("dailymotion")
async def _dailymotion(sc, res):
    d = res.json() or {}
    loc = ", ".join(x for x in (d.get("city"), d.get("country")) if x)
    return profile(d.get("screenname"), d.get("description"), loc, d.get("avatar_720_url"))


@extractor("kitsu")
async def _kitsu(sc, res):
    lst = (res.json() or {}).get("data") or [{}]
    a = lst[0].get("attributes") or {}
    av = a.get("avatar") or {}
    return profile(a.get("name"), a.get("about"), a.get("location"), av.get("large") or av.get("original"), fields(
        ("Cinsiyet", a.get("gender")), ("Doğum günü", a.get("birthday")), ("Katılım", ts(a.get("createdAt")))))


@extractor("freecodecamp")
async def _fcc(sc, res):
    d = res.json() or {}
    users = (d.get("entities") or {}).get("user") or {}
    u = next(iter(users.values()), {})
    return profile(u.get("name"), u.get("about"), u.get("location"), u.get("picture"), fields(
        ("Katılım", ts(u.get("joinDate"))), ("GitHub", u.get("githubProfile")),
        ("LinkedIn", u.get("linkedin")), ("Twitter", u.get("twitter")), ("Web sitesi", u.get("website"))))


@extractor("minecraft")
async def _minecraft(sc, res):
    d = res.json() or {}
    uid = d.get("id")
    return profile(d.get("name"), None, None, f"https://mc-heads.net/avatar/{uid}/128" if uid else None,
                   fields(("UUID", uid)))


@extractor("tiktok")
async def _tiktok(sc, res):
    d = res.json() or {}
    return profile(name=d.get("author_name"))


_TR_NAME_SUFFIX = re.compile(
    r"\s*(?:\(@[^)]*\).*|[-|–]\s*(?:Onedio|Bionluk|1000Kitap)\s*|\s+at Taplink|\s+Gardrops'u\b.*)$", re.I)
_TR_BOILERPLATE_BIO = ("Bionluk girişimler", "Onedio üyesi", "Gardrops'ta", "Gardrops'u")


@extractor("trmeta")
async def trmeta(sc: Scanner, res: Result) -> dict[str, Any]:
    p = await generic(sc, res)
    name = _TR_NAME_SUFFIX.sub("", p.get("name") or "").strip()
    if name.lower() == res.username.lower():
        name = ""
    p["name"] = name
    bio = p.get("bio") or ""
    if any(b in bio for b in _TR_BOILERPLATE_BIO):
        p["bio"] = ""
    return p


@extractor("discourse")
async def _discourse(sc, res):
    u = (res.json() or {}).get("user") or {}
    avatar = u.get("avatar_template") or ""
    if avatar:
        avatar = urljoin(res.final_url or res.url, avatar.replace("{size}", "240"))
        if "letter_avatar" in avatar:
            avatar = ""
    return profile(u.get("name"), u.get("bio_excerpt") or u.get("bio_raw"), u.get("location"), avatar, fields(
        ("Unvan", u.get("title")), ("Web sitesi", u.get("website")),
        ("Katılım", ts(u.get("created_at"))), ("Son görülme", ts(u.get("last_seen_at")))))


@extractor("audius")
async def _audius(sc, res):
    d = (res.json() or {}).get("data") or {}
    pics = d.get("profile_picture") or {}
    return profile(d.get("name"), d.get("bio"), d.get("location"), pics.get("480x480") or pics.get("150x150"), fields(
        ("Takipçi", d.get("follower_count")), ("Twitter", d.get("twitter_handle")),
        ("Instagram", d.get("instagram_handle")), ("TikTok", d.get("tiktok_handle"))))


@extractor("amo")
async def _amo(sc, res):
    d = res.json() or {}
    return profile(d.get("name"), d.get("biography"), d.get("location"), d.get("picture_url"), fields(
        ("Meslek", d.get("occupation")), ("Web sitesi", d.get("homepage")),
        ("Eklenti sayısı", d.get("num_addons_listed")), ("Katılım", ts(d.get("created")))))


async def enrich(sc: Scanner, res: Result) -> None:
    fn = EXTRACTORS.get(res.site.extractor or "")
    data = await fn(sc, res) if fn else await generic(sc, res)
    if fn and not data.get("avatar") and not res.site.probe:
        meta = await parse_meta(res.body, res.final_url or res.url)
        data["avatar"] = meta.get("avatar", "")
    res.profile = data
