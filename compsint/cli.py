from __future__ import annotations

import argparse
import asyncio
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from rich.console import Console
from rich.progress import BarColumn, MofNCompleteColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table

from . import __version__, usernames
from .analysis import analyze
from .extractors import enrich
from .geo import normalize as normalize_location
from .geocode import Geocoder, resolve_known
from .report import build_data, drop_shared_default_avatars, embed_images, write_report
from .scanner import FOUND, MANUAL, UNKNOWN, Scanner
from .sites import CATEGORY_LABELS, load_sites

console = Console(highlight=False)

BANNER = r"""[bold cyan]
   ___   ___   __  __  ___  ___  ___  _  _  _____
  / __| / _ \ |  \/  || _ \/ __||_ _|| \| ||_   _|
 | (__ | (_) || |\/| ||  _/\__ \ | | | .` |  | |
  \___| \___/ |_|  |_||_|  |___/|___||_|\_|  |_|[/bold cyan] [dim]v{v}[/dim]
  [dim]Complete OSINT[/dim]
"""


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="compsint",
        description="COMPSINT (Complete OSINT): isimden kullanıcı adı tahmin eder, yüzlerce sitede arar "
                    "ve HTML rapor üretir.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""örnekler:
  compsint "Ahmet Aytekin"
  compsint "Ahmet Aytekin" -u aytekin34 -u ahmet.a --count 8
  compsint "Ahmet Aytekin" --location İstanbul
  compsint "Ahmet Aytekin" --category social,dev -o rapor.html
  compsint "Ahmet Aytekin" --dry-run        # sadece adayları göster
  compsint --selftest                       # site tanımlarını doğrula""")
    p.add_argument("name", nargs="?", help='aranacak kişinin adı soyadı, ör. "Ahmet Aytekin"')
    p.add_argument("-u", "--username", action="append", default=[], metavar="AD",
                   help="taramaya ek kullanıcı adı ekle (birden çok kez kullanılabilir)")
    p.add_argument("-n", "--count", type=int, default=5, help="üretilecek otomatik aday sayısı (varsayılan: 5)")
    p.add_argument("-o", "--output", type=Path, help="HTML rapor yolu (varsayılan: reports/<isim>_<tarih>.html)")
    p.add_argument("--json", action="store_true", help="ham veriyi rapor yanına .json olarak da kaydet")
    p.add_argument("--sites", help="sadece bu siteleri tara (virgülle ayrılmış adlar)")
    p.add_argument("--category", help=f"sadece bu kategoriler: {','.join(CATEGORY_LABELS)}")
    p.add_argument("--timeout", type=float, default=15.0, help="istek zaman aşımı, saniye (varsayılan: 15)")
    p.add_argument("--concurrency", type=int, default=20, help="eşzamanlı istek sayısı (varsayılan: 20)")
    p.add_argument("--proxy", help="HTTP/SOCKS proxy, ör. socks5://127.0.0.1:9050")
    p.add_argument("-l", "--location", action="append", default=[], metavar="KONUM",
                   help='hedefin bilinen konumu, ör. "İstanbul" (birden çok kez kullanılabilir). '
                        "Profiller bu konuma uyumuna göre işaretlenir.")
    p.add_argument("--no-geocode", action="store_true",
                   help="konumları OpenStreetMap Nominatim'e sorma (sadece ülke merkezleri kullanılır)")
    p.add_argument("--no-doh", action="store_true",
                   help="sistem DNS'i başarısız olduğunda DNS-over-HTTPS (1.1.1.1) yedeğini kullanma")
    p.add_argument("--no-images", action="store_true", help="profil fotoğraflarını rapora gömme (linkle)")
    p.add_argument("--no-manual", action="store_true", help="otomatik doğrulanamayan siteleri rapora ekleme")
    p.add_argument("--dry-run", action="store_true", help="tarama yapma, sadece kullanıcı adı adaylarını göster")
    p.add_argument("--list-sites", action="store_true", help="tanımlı siteleri listele")
    p.add_argument("--selftest", action="store_true", help="site tanımlarını bilinen hesaplarla doğrula")
    p.add_argument("-q", "--quiet", action="store_true", help="bulunan profilleri tek tek yazdırma")
    p.add_argument("-V", "--version", action="version", version=f"COMPSINT {__version__}")
    return p.parse_args(argv)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", usernames.fold(text)).strip("_") or "rapor"


def select_sites(args: argparse.Namespace):
    sites = load_sites()
    if args.sites:
        wanted = {s.strip().lower() for s in args.sites.split(",")}
        sites = [s for s in sites if s.name.lower() in wanted]
        missing = wanted - {s.name.lower() for s in sites}
        if missing:
            console.print(f"[yellow]Bilinmeyen site(ler): {', '.join(sorted(missing))}[/yellow]")
    if args.category:
        cats = {c.strip() for c in args.category.split(",")}
        bad = cats - set(CATEGORY_LABELS)
        if bad:
            raise SystemExit(f"Geçersiz kategori: {', '.join(bad)}. Geçerli: {', '.join(CATEGORY_LABELS)}")
        sites = [s for s in sites if s.category in cats]
    if args.no_manual:
        sites = [s for s in sites if not s.manual]
    return sites


def cmd_list_sites() -> int:
    sites = load_sites()
    table = Table(title=f"{len(sites)} site")
    for col in ("Site", "Kategori", "Tür", "URL"):
        table.add_column(col)
    for s in sorted(sites, key=lambda s: (s.category, s.name.lower())):
        kind = "[yellow]manuel[/yellow]" if s.manual else ("[green]API+veri[/green]" if s.extractor else "otomatik")
        table.add_row(s.name, CATEGORY_LABELS.get(s.category, s.category), kind, s.url)
    console.print(table)
    return 0


def cmd_selftest(args) -> int:
    from .selftest import print_report, run_selftest
    sites = select_sites(args)
    console.print(f"[bold]{len([s for s in sites if not s.manual])}[/bold] site doğrulanıyor…")
    rows = asyncio.run(run_selftest(sites, timeout=max(args.timeout, 20), proxy=args.proxy))
    print_report(rows, as_json=args.json)
    return 0


async def run_scan(args, target: str, user_list: list[dict], sites) -> tuple[dict, list]:
    names = [u["name"] for u in user_list]
    total = len(names) * len(sites)
    found_count = 0

    progress = Progress(SpinnerColumn(), TextColumn("[bold]{task.description}"), BarColumn(),
                        MofNCompleteColumn(), TextColumn("[green]{task.fields[found]} bulundu"),
                        TimeElapsedColumn(), console=console, transient=False)
    async with Scanner(timeout=args.timeout, concurrency=args.concurrency, proxy=args.proxy,
                       doh=not args.no_doh) as sc:
        with progress:
            task = progress.add_task("Taranıyor", total=total, found=0)
            dns_task = None

            def on_dns(done, n):
                nonlocal dns_task
                if dns_task is None:
                    dns_task = progress.add_task("DNS çözümleniyor", total=n, found=found_count)
                progress.update(dns_task, completed=done)

            def on_result(res):
                nonlocal found_count
                if res.status == FOUND:
                    found_count += 1
                    if not args.quiet:
                        loc = res.profile.get("location")
                        extra = f" [red]📍 {loc}[/red]" if loc else ""
                        progress.console.print(f"  [green]✔[/green] [bold]{res.site.name:<26}[/bold] "
                                               f"[cyan]@{res.username:<20}[/cyan] [dim]{res.url}[/dim]{extra}")
                progress.update(task, advance=1, found=found_count)

            results = await sc.scan(sites, names, on_result=on_result, enrich=enrich, on_dns=on_dns)
            if dns_task is not None:
                progress.remove_task(dns_task)

            drop_shared_default_avatars(results)
            if not args.no_images:
                n_img = len({r.profile.get("avatar") for r in results if r.status == FOUND and r.profile.get("avatar")})
                if n_img:
                    img_task = progress.add_task("Fotoğraflar gömülüyor", total=n_img, found=found_count)
                    await embed_images(sc, results, on_progress=lambda: progress.advance(img_task))
    data = build_data(target, user_list, results, len(sites), sum(1 for s in sites if s.manual))

    geocoder = Geocoder(online=not args.no_geocode, proxy=args.proxy)
    locs = [f["loc"] for f in data["found"] if f.get("loc")]
    if locs or args.location:
        n_unique = len({l["key"] for l in locs}) + len(args.location)
        with console.status(f"Konumlar haritalanıyor ({n_unique} benzersiz konum)…"):
            await geocoder.locate(locs)
            known = await resolve_known(args.location, geocoder)
    else:
        known = []
    data["known_locations"] = known
    data["analysis"] = analyze(data["found"], known)
    data["geocoder"] = {"online": geocoder.online, "queries": geocoder.queries}
    return data, results


CONFIDENCE_TR = {"high": "[green]yüksek[/green]", "medium": "[yellow]orta[/yellow]", "low": "[red]düşük[/red]"}


def print_location_analysis(data: dict) -> None:
    an = data.get("analysis") or {}
    home = an.get("home")
    known = data.get("known_locations") or []
    if known:
        console.print("[bold]🎯 Bilinen konum:[/bold] " + ", ".join(k["label"] for k in known))
    if home:
        line = f"{home['country']} (%{home['share'] * 100:.0f}, {home['count']}/{home['total']} profil)"
        if home.get("city"):
            c = home["city"]
            line = f"{c['label']} ({c['count']} profil) · " + line
        console.print(f"[bold]🏠 Olası yaşam yeri:[/bold] {line} · güven: {CONFIDENCE_TR[home['confidence']]}")
    cons = an.get("consistency") or {}
    if an.get("reference") and cons:
        ref_txt = "bilinen konuma" if an["reference"] == "known" else "olası yaşam yerine"
        console.print(f"[bold]🧭 Kullanıcı adı tutarlılığı[/bold] [dim]({ref_txt} göre)[/dim]")
        for user, c in sorted(cons.items(), key=lambda kv: -(kv[1]["score"] or 0)):
            if c["score"] is None:
                continue
            color = "green" if c["score"] >= 0.7 else ("yellow" if c["score"] >= 0.4 else "red")
            console.print(f"   [cyan]@{user:<20}[/cyan] [{color}]%{c['score'] * 100:.0f} uyumlu[/{color}] "
                          f"[dim]({c['match']} uyumlu, {c['conflict']} çelişen)[/dim]")
    if an.get("conflicts"):
        console.print(f"[yellow]⚠ {an['conflicts']} profilin konumu çelişiyor: aynı ada sahip farklı kişiler "
                      f"olabilir (raporda işaretli).[/yellow]")


def print_summary(data: dict, results: list, out: Path) -> None:
    found = data["found"]
    by_user = Counter(f["username"] for f in found)
    table = Table(title="Özet", show_lines=False)
    table.add_column("Kullanıcı adı", style="cyan")
    table.add_column("Bulunan", justify="right", style="green")
    table.add_column("Doğrulanamayan", justify="right", style="yellow")
    unres = Counter(u["username"] for u in data["unresolved"])
    for u in data["usernames"]:
        table.add_row(u["name"] + (" [dim](manuel)[/dim]" if u["source"] == "manual" else ""),
                      str(by_user.get(u["name"], 0)), str(unres.get(u["name"], 0)))
    console.print(table)

    locs = Counter(f["loc"]["label"] for f in found if f.get("loc"))
    if locs:
        total = sum(locs.values())
        console.print("[bold]📍 Konum dağılımı[/bold]")
        for label, n in locs.most_common(8):
            console.print(f"   {label:<36} {n:>3}  [red]%{n / total * 100:.1f}[/red]")
    print_location_analysis(data)

    checked = [r for r in results if r.status not in (MANUAL,)]
    timeouts = sum(1 for r in checked if r.status == UNKNOWN and "zaman aşımı" in r.reason)
    if checked and timeouts / len(checked) > 0.15:
        console.print(f"[yellow]⚠ İsteklerin %{timeouts / len(checked) * 100:.0f}'i zaman aşımına uğradı. "
                      f"Ağ yavaşsa --concurrency 10 --timeout 25 ile tekrar dene.[/yellow]")
    console.print(f"\n[bold green]Rapor:[/bold green] {out.resolve()}")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.list_sites:
        return cmd_list_sites()
    if args.selftest:
        return cmd_selftest(args)
    if not args.name and not args.username:
        console.print("[red]Bir isim (veya -u ile kullanıcı adı) vermelisin.[/red] Yardım için: compsint -h")
        return 2

    target = args.name or args.username[0]
    user_list: list[dict] = []
    if args.name:
        try:
            user_list = [{"name": n, "source": "auto"} for n in usernames.generate(args.name, args.count)]
        except ValueError as exc:
            console.print(f"[red]{exc}[/red]")
            return 2
    for m in args.username:
        m = usernames.clean_manual(m)
        if m and m not in [u["name"] for u in user_list]:
            user_list.append({"name": m, "source": "manual"})

    for raw in args.location:
        if normalize_location(raw) is None:
            console.print(f"[red]Konum anlaşılamadı: {raw!r}[/red] Ör: --location \"İstanbul\" veya --location Türkiye")
            return 2

    console.print(BANNER.format(v=__version__))
    console.print(f"[bold]Hedef:[/bold] {target}")
    if args.location:
        console.print("[bold]Bilinen konum:[/bold] " + ", ".join(
            normalize_location(raw)["label"] for raw in args.location))
    console.print("[bold]Kullanıcı adı adayları:[/bold] " + ", ".join(
        f"[cyan]{u['name']}[/cyan]" + (" [dim](manuel)[/dim]" if u["source"] == "manual" else "") for u in user_list))
    if args.dry_run:
        return 0

    sites = select_sites(args)
    if not sites:
        console.print("[red]Seçilen filtrelerle taranacak site kalmadı.[/red]")
        return 2
    n_auto = sum(1 for s in sites if not s.manual)
    console.print(f"[bold]Siteler:[/bold] {n_auto} otomatik + {len(sites) - n_auto} manuel kontrol "
                  f"→ {n_auto * len(user_list)} istek\n")

    out = args.output or Path("reports") / f"{slugify(target)}_{datetime.now():%Y%m%d_%H%M%S}.html"
    try:
        data, results = asyncio.run(run_scan(args, target, user_list, sites))
    except KeyboardInterrupt:
        console.print("\n[yellow]Tarama iptal edildi.[/yellow]")
        return 130
    write_report(data, out, out.with_suffix(".json") if args.json else None)
    print_summary(data, results, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
