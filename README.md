# COMPSINT

**Complete OSINT.** İsimden olası kullanıcı adlarını tahmin eden, bunları ~200 sitede arayan ve bulunan
profilleri (fotoğraf, ad, bio, **konum**) tek dosyalık interaktif bir HTML rapora döken
Linux terminal aracı.

```
$ ./compsint.py "Ahmet Aytekin"
Kullanıcı adı adayları: ahmetaytekin, ahmet.aytekin, ahmet_aytekin, aaytekin, ahmetaytkn
Siteler: 198 otomatik + 57 manuel kontrol → 990 istek
  ✔ GitHub      @ahmetaytekin   https://github.com/ahmetaytekin  📍 İstanbul
  ...
Rapor: reports/ahmet_aytekin_20261216_143000.html
```

## Kurulum

Python 3.10+ gerekir.

```bash
git clone <repo-adresi> COMPSINT && cd COMPSINT
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
chmod +x compsint.py
```

Kali/Debian'da paketler sistemde varsa (`python3-httpx python3-bs4 python3-jinja2 python3-rich python3-lxml`)
sanal ortam gerekmez.

## Kullanım

```bash
./compsint.py "Ahmet Aytekin"
./compsint.py "Ahmet Aytekin" -u aytekin34 -u a.ayt
./compsint.py "Ahmet Aytekin" -n 8
./compsint.py "Ahmet Aytekin" --category social,dev
./compsint.py "Ahmet Aytekin" --location İstanbul
./compsint.py "Ahmet Aytekin" -l İstanbul -l Ankara
./compsint.py "Ahmet Aytekin" --dry-run
./compsint.py "Ahmet Aytekin" --json -o rapor.html
./compsint.py "Ahmet Aytekin" --proxy socks5://127.0.0.1:9050
./compsint.py --list-sites
./compsint.py --selftest
```

| Seçenek | Açıklama |
|---|---|
| `-u, --username` | Ek kullanıcı adı (tekrarlanabilir). Raporda "manuel" etiketiyle gösterilir. |
| `-n, --count` | Otomatik aday sayısı (varsayılan 5). |
| `-o, --output` | HTML raporun kaydedileceği yol (varsayılan `reports/<isim>_<tarih>.html`). |
| `--sites`, `--category` | Taranacak siteleri daralt. Kategoriler: `social video music dev gaming art blog business education forum shopping links other` |
| `-l, --location` | Hedefin bilinen konumu (tekrarlanabilir). Profiller bu konuma uyumlarına göre işaretlenir. |
| `--no-geocode` | Konumları OpenStreetMap Nominatim'e sorma; haritada yalnızca ülke merkezleri kullanılır. |
| `--no-doh` | Sistem DNS'i başarısız olduğunda DNS-over-HTTPS (1.1.1.1) yedeğini kullanma. |
| `--timeout`, `--concurrency` | Ağ ayarları (varsayılan 15 sn / 20 eşzamanlı). Yavaş ağda `--concurrency 10 --timeout 25`. |
| `--no-images` | Fotoğrafları rapora gömmek yerine linkle. |
| `--no-manual` | Otomatik doğrulanamayan siteleri rapordan çıkar. |
| `--dry-run` | Tarama yapmadan yalnızca kullanıcı adı adaylarını göster. |
| `--json` | Ham veriyi raporun yanına `.json` dosyası olarak da kaydet. |
| `--proxy` | İstekleri HTTP/SOCKS proxy üzerinden gönder (ör. Tor için `socks5://127.0.0.1:9050`). |
| `--list-sites` | Tanımlı tüm siteleri kategori ve kontrol türüyle listele. |
| `--selftest` | Site tanımlarını bilinen bir hesap ve rastgele bir adla doğrula; `--sites` ile daraltılabilir. |
| `-q, --quiet` | Tarama sırasında bulunan profilleri tek tek yazdırma; yalnızca ilerleme ve özet gösterilir. |
| `-V, --version` | Sürüm bilgisini göster. |

GitHub API'si saatte 60 istekle sınırlıdır; daha fazlası için `export GITHUB_TOKEN=...`.

## Rapor

Tek bir HTML dosyası; internetsiz açılır, fotoğraflar içine gömülüdür.

- **Profil kartları:** solda profil fotoğrafı, sağda siteye özel bilgiler (ad, bio, konum, takipçi,
  katılım tarihi, bağlı hesaplar…). Konumu olan kartlar kırmızı kenarlıkla işaretlenir.
- **Kullanıcı adı filtresi:** üstteki çiplerle istediğin adayları aç/kapa.
- **Konum analizi:** tüm profillerden toplanan konumlar normalize edilir ("İstanbul",
  "Istanbul, Turkey", "🇹🇷"… aynı sayılır) ve yüzdelik olarak sıralanır. *Konum* ve *Ülke*
  görünümleri vardır; bir satıra tıklayınca konumun hangi siteden geldiği görünür.
  Yüzdeler yalnızca kullanıcı adı filtresine göre yeniden hesaplanır.
- **Olası yaşam yeri:** en çok desteklenen şehir/ülke, kaç profilin desteklediği ve güven düzeyi
  (yüksek: ≥3 profil ve ≥%60 pay · orta: ≥2 profil ve ≥%40 pay · düşük: diğer).
- **Harita:** her konum profil sayısıyla orantılı bir daire; renk uyum durumunu gösterir
  (yeşil aynı şehir, mavi aynı ülke, turuncu çelişen). Kesikli daireler yalnızca ülke düzeyinde
  bilinen (yaklaşık) konumlardır. Haritanın yüklenmesi için internet gerekir; çevrimdışıyken
  rapor haritasız çalışır.
- **Uyum rozetleri:** her profil konumu, bilinen konuma (`--location`) ya da yoksa olası yaşam
  yerine göre ✓ aynı şehir (≤50 km) / ~ aynı ülke / ⚠ farklı ülke (km ile) olarak işaretlenir.
  Çelişen profiller **aynı ada sahip farklı bir kişiye** ait olabilir. Bilinen konum verilmemişse
  ve veri az ise (düşük güven) çelişki işaretlenmez.
- **Kullanıcı adı tutarlılığı:** her kullanıcı adının konumlu profillerinin ne kadarının uyumlu
  olduğu. Düşük oran, o adın başka kişilere ait olabileceğini gösterir.
- **Doğrulanamayan siteler:** bot koruması/erişim engeli olan siteler için tek tıkla
  manuel kontrol linkleri.

### Gizlilik notu: konum servisleri

Koordinatlar için normalize edilmiş konum metinleri (ör. "İstanbul, Türkiye") OpenStreetMap
Nominatim'e gönderilir (saniyede en fazla 1 istek; sonuçlar `~/.cache/compsint/geocode.json`
dosyasında önbelleklenir). Hedefin adı veya kullanıcı adları gönderilmez. Rapor açıldığında
harita karoları CARTO'dan, harita kütüphanesi unpkg'den yüklenir. Tamamen çevrimdışı çalışmak
için `--no-geocode` kullan.

## Nasıl çalışır

1. `usernames.py`: Türkçe karakterleri dönüştürür, `ad+soyad`, `ad.soyad`, `ad_soyad`,
   `a+soyad`, sessizleştirilmiş soyad (`aytkn`), ikilenmiş sesli (`ahmeet`)… gibi kalıpları
   olasılık sırasıyla üretir.
2. `scanner.py`: Siteleri asenkron tarar. Her site için hesabın var olup olmadığına HTTP
   durum kodu, sayfa içeriği ya da yönlendirme hedefiyle karar verilir (`data/sites.json`).
   Bot korumasına takılan istekler "bulunamadı" değil "doğrulanamadı" sayılır: yanlış negatif yok.
3. `extractors.py`: Açık API'si olan ~33 sitede (GitHub, GitLab, Keybase, Mastodon, Discourse
   forumları, Chess.com, Lichess, Steam, Duolingo, Codeforces…) siteye özel veri çıkarıcıları;
   diğerlerinde OpenGraph/JSON-LD meta verileri.
4. `geo.py`: Konum metinlerini şehir/ülke düzeyinde normalize eder.
5. `report.py` + `templates/report.html`: Raporu üretir. Profillerden gelen metinler yalnızca
   `textContent` ile basılır (XSS'e karşı güvenli).

## Site ekleme

`compsint/data/sites.json` içine bir satır ekle ve `./compsint.py --selftest --sites "Site Adı"` ile doğrula:

```json
{"name":"Örnek","category":"social","url":"https://ornek.com/{}","check":"status","known":"var_olan_hesap"}
```

| Alan | Anlamı |
|---|---|
| `check` | `status` (2xx=var, 404=yok) veya `message` (içerik işaretleri) |
| `probe` | Kontrol için farklı URL (genelde API) |
| `absent` / `present` | Yanıtta varsa hesap yok / yoksa hesap yok |
| `absent_url` | Son URL bunu içeriyorsa hesap yok (ör. `/signup`) |
| `not_found_codes` | "Yok" sayılacak HTTP kodları (varsayılan `[404, 410]`) |
| `regex` | Sitenin kabul ettiği kullanıcı adı biçimi |
| `extractor` | `extractors.py` içindeki siteye özel çıkarıcı adı |
| `manual` | Otomatik doğrulanamıyor; raporda sadece kontrol linki |
| `known` | Self-test için var olduğu bilinen hesap |

## Bilinen sınırlamalar

- Facebook, LinkedIn, Threads gibi siteler giriş yapılmadan profil göstermiyor veya bot koruması
  kullanıyor; bunlar manuel kontrol linki olarak listelenir. Instagram ve Reddit zaman zaman
  istekleri sınırlar; o durumda sonuç "doğrulanamadı" olur. Araç bot korumalarını aşmaya çalışmaz.
- TikTok, TikTok'un resmi oEmbed servisiyle kontrol edilir. Bu servis yalnızca görünen adı verir
  (fotoğraf yok) ve **gizli hesaplar için de "bulunamadı" dönebilir**; TikTok'ta "yok" sonucu kesin
  değildir.
- Bazı siteler ülkeden ülkeye erişim engelli olabilir (ör. Türkiye'de Roblox, Wattpad);
  bu durumda `--proxy` ile VPN/Tor kullanılabilir.
- Aynı kullanıcı adı farklı kişilere ait olabilir; sonuçlar ipucudur, kanıt değildir.

## Sorumlu kullanım

Bu araç yalnızca herkese açık bilgileri toplar. Kişisel verilerin korunmasına ilişkin
yasalara (KVKK, GDPR) ve sitelerin kullanım koşullarına uymak kullanıcının sorumluluğundadır.
Taciz, takip veya kimlik avı amaçlı kullanmayın.
