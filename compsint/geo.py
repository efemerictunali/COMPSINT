from __future__ import annotations

import re
from typing import Any

from .usernames import fold

COUNTRIES: dict[str, str] = {
    "AF": "Afganistan", "AL": "Arnavutluk", "DZ": "Cezayir", "AD": "Andorra", "AO": "Angola",
    "AR": "Arjantin", "AM": "Ermenistan", "AU": "Avustralya", "AT": "Avusturya", "AZ": "Azerbaycan",
    "BS": "Bahamalar", "BH": "Bahreyn", "BD": "Bangladeş", "BY": "Belarus", "BE": "Belçika",
    "BO": "Bolivya", "BA": "Bosna-Hersek", "BR": "Brezilya", "BG": "Bulgaristan", "KH": "Kamboçya",
    "CM": "Kamerun", "CA": "Kanada", "CL": "Şili", "CN": "Çin", "CO": "Kolombiya", "CR": "Kosta Rika",
    "HR": "Hırvatistan", "CU": "Küba", "CY": "Kıbrıs", "CZ": "Çekya", "DK": "Danimarka",
    "DO": "Dominik Cumhuriyeti", "EC": "Ekvador", "EG": "Mısır", "SV": "El Salvador", "EE": "Estonya",
    "ET": "Etiyopya", "FI": "Finlandiya", "FR": "Fransa", "GE": "Gürcistan", "DE": "Almanya",
    "GH": "Gana", "GR": "Yunanistan", "GT": "Guatemala", "HN": "Honduras", "HK": "Hong Kong",
    "HU": "Macaristan", "IS": "İzlanda", "IN": "Hindistan", "ID": "Endonezya", "IR": "İran",
    "IQ": "Irak", "IE": "İrlanda", "IL": "İsrail", "IT": "İtalya", "JM": "Jamaika", "JP": "Japonya",
    "JO": "Ürdün", "KZ": "Kazakistan", "KE": "Kenya", "KR": "Güney Kore", "KP": "Kuzey Kore",
    "XK": "Kosova", "KW": "Kuveyt", "KG": "Kırgızistan", "LV": "Letonya", "LB": "Lübnan", "LY": "Libya",
    "LI": "Lihtenştayn", "LT": "Litvanya", "LU": "Lüksemburg", "MO": "Makao", "MK": "Kuzey Makedonya",
    "MY": "Malezya", "MV": "Maldivler", "MT": "Malta", "MX": "Meksika", "MD": "Moldova", "MC": "Monako",
    "MN": "Moğolistan", "ME": "Karadağ", "MA": "Fas", "MZ": "Mozambik", "MM": "Myanmar", "NP": "Nepal",
    "NL": "Hollanda", "NZ": "Yeni Zelanda", "NI": "Nikaragua", "NG": "Nijerya", "NO": "Norveç",
    "OM": "Umman", "PK": "Pakistan", "PS": "Filistin", "PA": "Panama", "PY": "Paraguay", "PE": "Peru",
    "PH": "Filipinler", "PL": "Polonya", "PT": "Portekiz", "PR": "Porto Riko", "QA": "Katar",
    "RO": "Romanya", "RU": "Rusya", "RW": "Ruanda", "SA": "Suudi Arabistan", "SN": "Senegal",
    "RS": "Sırbistan", "SG": "Singapur", "SK": "Slovakya", "SI": "Slovenya", "ZA": "Güney Afrika",
    "ES": "İspanya", "LK": "Sri Lanka", "SD": "Sudan", "SE": "İsveç", "CH": "İsviçre", "SY": "Suriye",
    "TW": "Tayvan", "TJ": "Tacikistan", "TZ": "Tanzanya", "TH": "Tayland", "TN": "Tunus", "TR": "Türkiye",
    "TM": "Türkmenistan", "UG": "Uganda", "UA": "Ukrayna", "AE": "Birleşik Arap Emirlikleri",
    "GB": "Birleşik Krallık", "US": "ABD", "UY": "Uruguay", "UZ": "Özbekistan", "VE": "Venezuela",
    "VN": "Vietnam", "YE": "Yemen", "ZM": "Zambiya", "ZW": "Zimbabve", "CI": "Fildişi Sahili",
    "SO": "Somali", "SS": "Güney Sudan", "TT": "Trinidad ve Tobago", "BB": "Barbados", "BT": "Butan",
    "BN": "Brunei", "BW": "Botsvana", "CD": "Kongo DC", "CG": "Kongo", "FJ": "Fiji", "GL": "Grönland",
    "GN": "Gine", "HT": "Haiti", "LA": "Laos", "MG": "Madagaskar", "MW": "Malavi", "ML": "Mali",
    "MU": "Mauritius", "NA": "Namibya", "NE": "Nijer", "PG": "Papua Yeni Gine", "SM": "San Marino",
    "VA": "Vatikan", "AW": "Aruba", "BZ": "Belize", "CV": "Yeşil Burun", "GI": "Cebelitarık",
    "IM": "Man Adası", "JE": "Jersey", "FO": "Faroe Adaları", "TC": "Turks ve Caicos",
}

_COUNTRY_ALIASES: dict[str, str] = {
    "turkey": "TR", "turkiye": "TR", "turkei": "TR", "turquie": "TR", "turquia": "TR", "trkiye": "TR",
    "united states": "US", "united states of america": "US", "usa": "US", "u.s.a.": "US", "u.s.": "US",
    "us": "US", "america": "US", "amerika": "US", "abd": "US",
    "united kingdom": "GB", "uk": "GB", "u.k.": "GB", "great britain": "GB", "britain": "GB", "england": "GB",
    "scotland": "GB", "wales": "GB", "northern ireland": "GB", "ingiltere": "GB", "iskocya": "GB",
    "germany": "DE", "deutschland": "DE", "almanya": "DE", "france": "FR", "fransa": "FR",
    "netherlands": "NL", "the netherlands": "NL", "holland": "NL", "nederland": "NL", "hollanda": "NL",
    "spain": "ES", "espana": "ES", "ispanya": "ES", "italy": "IT", "italia": "IT", "italya": "IT",
    "russia": "RU", "russian federation": "RU", "rusya": "RU", "rossiya": "RU",
    "china": "CN", "cin": "CN", "japan": "JP", "japonya": "JP", "nippon": "JP",
    "south korea": "KR", "korea": "KR", "republic of korea": "KR", "guney kore": "KR",
    "north korea": "KP", "india": "IN", "hindistan": "IN", "brazil": "BR", "brasil": "BR", "brezilya": "BR",
    "canada": "CA", "kanada": "CA", "australia": "AU", "avustralya": "AU", "mexico": "MX", "meksika": "MX",
    "switzerland": "CH", "schweiz": "CH", "suisse": "CH", "isvicre": "CH", "austria": "AT", "osterreich": "AT",
    "avusturya": "AT", "belgium": "BE", "belgique": "BE", "belcika": "BE", "sweden": "SE", "sverige": "SE",
    "isvec": "SE", "norway": "NO", "norge": "NO", "norvec": "NO", "denmark": "DK", "danmark": "DK",
    "danimarka": "DK", "finland": "FI", "suomi": "FI", "finlandiya": "FI", "poland": "PL", "polska": "PL",
    "polonya": "PL", "portugal": "PT", "portekiz": "PT", "greece": "GR", "hellas": "GR", "yunanistan": "GR",
    "ireland": "IE", "irlanda": "IE", "czech republic": "CZ", "czechia": "CZ", "cekya": "CZ",
    "hungary": "HU", "magyarorszag": "HU", "macaristan": "HU", "romania": "RO", "romanya": "RO",
    "bulgaria": "BG", "bulgaristan": "BG", "ukraine": "UA", "ukrayna": "UA", "belarus": "BY",
    "azerbaijan": "AZ", "azerbaycan": "AZ", "georgia (country)": "GE", "gurcistan": "GE",
    "iran": "IR", "israel": "IL", "israil": "IL", "egypt": "EG", "misir": "EG", "saudi arabia": "SA",
    "suudi arabistan": "SA", "uae": "AE", "united arab emirates": "AE", "emirates": "AE", "bae": "AE",
    "dubai": "AE", "kktc": "CY", "trnc": "CY", "northern cyprus": "CY", "kibris": "CY", "cyprus": "CY",
    "kosovo": "XK", "serbia": "RS", "sirbistan": "RS", "croatia": "HR", "hrvatska": "HR", "hirvatistan": "HR",
    "bosnia": "BA", "bosnia and herzegovina": "BA", "bosna": "BA", "albania": "AL", "arnavutluk": "AL",
    "north macedonia": "MK", "macedonia": "MK", "makedonya": "MK", "kazakhstan": "KZ", "kazakistan": "KZ",
    "uzbekistan": "UZ", "ozbekistan": "UZ", "turkmenistan": "TM", "kyrgyzstan": "KG", "kirgizistan": "KG",
    "pakistan": "PK", "bangladesh": "BD", "indonesia": "ID", "endonezya": "ID", "malaysia": "MY",
    "malezya": "MY", "singapore": "SG", "singapur": "SG", "thailand": "TH", "tayland": "TH",
    "vietnam": "VN", "viet nam": "VN", "philippines": "PH", "filipinler": "PH", "taiwan": "TW",
    "tayvan": "TW", "hong kong": "HK", "new zealand": "NZ", "yeni zelanda": "NZ", "south africa": "ZA",
    "guney afrika": "ZA", "nigeria": "NG", "nijerya": "NG", "kenya": "KE", "morocco": "MA", "fas": "MA",
    "argentina": "AR", "arjantin": "AR", "chile": "CL", "sili": "CL", "colombia": "CO", "kolombiya": "CO",
    "peru": "PE", "venezuela": "VE", "iraq": "IQ", "irak": "IQ", "syria": "SY", "suriye": "SY",
    "lebanon": "LB", "lubnan": "LB", "jordan": "JO", "urdun": "JO", "qatar": "QA", "katar": "QA",
    "kuwait": "KW", "kuveyt": "KW", "estonia": "EE", "estonya": "EE", "latvia": "LV", "letonya": "LV",
    "lithuania": "LT", "litvanya": "LT", "slovakia": "SK", "slovakya": "SK", "slovenia": "SI",
    "slovenya": "SI", "iceland": "IS", "izlanda": "IS", "luxembourg": "LU", "luksemburg": "LU",
    "malta": "MT", "moldova": "MD", "montenegro": "ME", "karadag": "ME", "tunisia": "TN", "tunus": "TN",
    "algeria": "DZ", "cezayir": "DZ", "libya": "LY", "palestine": "PS", "filistin": "PS",
    "earth": "", "world": "", "worldwide": "", "internet": "", "remote": "", "dunya": "", "everywhere": "",
    "the internet": "", "online": "", "global": "", "planet earth": "", "anywhere": "",
}

_CITIES_RAW: dict[str, tuple[str, list[str]]] = {
    "TR": ("", [
        "Adana", "Adıyaman", "Afyonkarahisar|afyon", "Ağrı", "Amasya", "Ankara", "Antalya", "Artvin", "Aydın",
        "Balıkesir", "Bilecik", "Bingöl", "Bitlis", "Bolu", "Burdur", "Bursa", "Çanakkale", "Çankırı", "Çorum",
        "Denizli", "Diyarbakır", "Edirne", "Elazığ", "Erzincan", "Erzurum", "Eskişehir", "Gaziantep|antep",
        "Giresun", "Gümüşhane", "Hakkari", "Hatay|antakya", "Isparta", "Mersin|icel", "İstanbul|ist|stanbul|constantinople",
        "İzmir|smyrna", "Kars", "Kastamonu", "Kayseri", "Kırklareli", "Kırşehir", "Kocaeli|izmit", "Konya", "Kütahya",
        "Malatya", "Manisa", "Kahramanmaraş|maras", "Mardin", "Muğla|bodrum|marmaris|fethiye", "Muş", "Nevşehir|kapadokya|cappadocia",
        "Niğde", "Ordu", "Rize", "Sakarya|adapazari", "Samsun", "Siirt", "Sinop", "Sivas", "Tekirdağ", "Tokat",
        "Trabzon", "Tunceli", "Şanlıurfa|urfa", "Uşak", "Van", "Yozgat", "Zonguldak", "Aksaray", "Bayburt",
        "Karaman", "Kırıkkale", "Batman", "Şırnak", "Bartın", "Ardahan", "Iğdır", "Yalova", "Karabük", "Kilis",
        "Osmaniye", "Düzce", "Alanya", "Kadıköy|kadikoy", "Beşiktaş|besiktas", "Üsküdar|uskudar", "Çankaya|cankaya",
    ]),
    "US": ("", [
        "New York|nyc|new york city|ny, ny|manhattan|brooklyn", "Los Angeles|la", "San Francisco|sf|bay area|sf bay area|silicon valley",
        "Chicago", "Houston", "Phoenix", "Philadelphia", "San Antonio", "San Diego", "Dallas", "Austin",
        "Seattle", "Boston", "Denver", "Washington, D.C.|washington dc|dc|washington d.c|d.c", "Atlanta", "Miami",
        "Portland", "Las Vegas", "Detroit", "Minneapolis", "Nashville", "San Jose", "Oakland", "Pittsburgh",
        "Baltimore", "Salt Lake City", "Orlando", "Tampa", "Charlotte", "Raleigh", "Columbus", "Cleveland",
        "St. Louis|saint louis|st louis", "Kansas City", "Sacramento", "Honolulu", "Cambridge, MA|cambridge ma", "Brooklyn",
        "Somerville", "Palo Alto", "Mountain View", "Berkeley", "Redmond", "Cupertino",
    ]),
    "GB": ("", ["London|londra", "Manchester", "Birmingham", "Edinburgh", "Glasgow", "Liverpool", "Leeds",
                "Bristol", "Cambridge", "Oxford", "Belfast", "Cardiff", "Brighton", "Newcastle", "Sheffield", "Nottingham"]),
    "DE": ("", ["Berlin", "Munich|münchen|munih|munchen", "Hamburg", "Cologne|köln|koln|kolonya", "Frankfurt",
                "Stuttgart", "Düsseldorf|dusseldorf", "Dortmund", "Essen", "Leipzig", "Bremen", "Dresden", "Hannover", "Nürnberg|nurnberg|nuremberg"]),
    "FR": ("", ["Paris", "Lyon", "Marseille", "Toulouse", "Nice", "Nantes", "Strasbourg", "Bordeaux", "Lille", "Montpellier"]),
    "NL": ("", ["Amsterdam", "Rotterdam", "The Hague|den haag|lahey", "Utrecht", "Eindhoven", "Groningen"]),
    "BE": ("", ["Brussels|bruxelles|brüksel|bruksel", "Antwerp|antwerpen", "Ghent|gent", "Leuven"]),
    "ES": ("", ["Madrid", "Barcelona", "Valencia", "Seville|sevilla", "Bilbao", "Malaga|málaga"]),
    "IT": ("", ["Rome|roma", "Milan|milano", "Naples|napoli", "Turin|torino", "Florence|firenze", "Bologna", "Venice|venezia"]),
    "PT": ("", ["Lisbon|lisboa|lizbon", "Porto"]),
    "CH": ("", ["Zurich|zürich|zurih", "Geneva|genève|cenevre", "Basel", "Bern", "Lausanne"]),
    "AT": ("", ["Vienna|wien|viyana", "Graz", "Salzburg", "Linz", "Innsbruck"]),
    "SE": ("", ["Stockholm|stokholm", "Gothenburg|göteborg", "Malmö|malmo", "Uppsala"]),
    "NO": ("", ["Oslo", "Bergen", "Trondheim"]),
    "DK": ("", ["Copenhagen|københavn|kopenhag", "Aarhus"]),
    "FI": ("", ["Helsinki", "Espoo", "Tampere"]),
    "PL": ("", ["Warsaw|warszawa|varşova|varsova", "Krakow|kraków", "Wroclaw|wrocław", "Gdansk|gdańsk", "Poznan|poznań"]),
    "CZ": ("", ["Prague|praha|prag", "Brno"]),
    "HU": ("", ["Budapest|budapeşte|budapeste"]),
    "RO": ("", ["Bucharest|bucurești|bükreş|bukres", "Cluj-Napoca|cluj"]),
    "GR": ("", ["Athens|athina|atina", "Thessaloniki|selanik"]),
    "BG": ("", ["Sofia|sofya", "Plovdiv|filibe", "Varna"]),
    "UA": ("", ["Kyiv|kiev|kiyiv", "Kharkiv|kharkov", "Lviv", "Odesa|odessa"]),
    "RU": ("", ["Moscow|moskva|moskova", "Saint Petersburg|st petersburg|st. petersburg|petersburg", "Novosibirsk", "Kazan"]),
    "BY": ("", ["Minsk", "Gomel"]),
    "IE": ("", ["Dublin", "Cork"]),
    "AZ": ("", ["Baku|bakü|baku"]),
    "GE": ("", ["Tbilisi|tiflis", "Batumi|batum"]),
    "CY": ("", ["Nicosia|lefkoşa|lefkosa", "Kyrenia|girne", "Famagusta|gazimağusa|gazimagusa", "Limassol", "Larnaca"]),
    "CA": ("", ["Toronto", "Vancouver", "Montreal|montréal", "Ottawa", "Calgary", "Edmonton", "Waterloo", "Quebec City"]),
    "AU": ("", ["Sydney", "Melbourne", "Brisbane", "Perth", "Adelaide", "Canberra"]),
    "NZ": ("", ["Auckland", "Wellington", "Christchurch"]),
    "JP": ("", ["Tokyo|tokyo-to", "Osaka", "Kyoto", "Yokohama", "Nagoya", "Sapporo", "Fukuoka"]),
    "KR": ("", ["Seoul|seul", "Busan"]),
    "CN": ("", ["Beijing|pekin", "Shanghai|şanghay", "Shenzhen", "Guangzhou", "Hangzhou", "Chengdu"]),
    "HK": ("", []), "SG": ("", []),
    "TW": ("", ["Taipei"]),
    "IN": ("", ["Bangalore|bengaluru", "Mumbai|bombay", "Delhi|new delhi", "Hyderabad", "Chennai", "Pune", "Kolkata"]),
    "BR": ("", ["São Paulo|sao paulo", "Rio de Janeiro|rio", "Brasília|brasilia", "Belo Horizonte", "Porto Alegre", "Curitiba"]),
    "AR": ("", ["Buenos Aires"]), "MX": ("", ["Mexico City|ciudad de mexico|cdmx", "Guadalajara", "Monterrey"]),
    "CL": ("", ["Santiago"]), "CO": ("", ["Bogotá|bogota", "Medellín|medellin"]), "PE": ("", ["Lima"]),
    "AE": ("", ["Abu Dhabi"]), "SA": ("", ["Riyadh|riyad", "Jeddah|cidde"]), "QA": ("", ["Doha"]),
    "IL": ("", ["Tel Aviv|tel-aviv", "Jerusalem|kudüs|kudus", "Haifa"]), "EG": ("", ["Cairo|kahire", "Alexandria|iskenderiye"]),
    "IR": ("", ["Tehran|tahran"]), "IQ": ("", ["Baghdad|bağdat|bagdat", "Erbil"]), "SY": ("", ["Damascus|şam", "Aleppo|halep"]),
    "ZA": ("", ["Cape Town", "Johannesburg", "Durban"]), "NG": ("", ["Lagos", "Abuja"]), "KE": ("", ["Nairobi"]),
    "MA": ("", ["Casablanca|kazablanka", "Rabat", "Marrakesh|marrakech"]), "TN": ("", ["Tunis"]),
    "TH": ("", ["Bangkok"]), "VN": ("", ["Hanoi", "Ho Chi Minh City|saigon"]), "ID": ("", ["Jakarta", "Bali"]),
    "MY": ("", ["Kuala Lumpur"]), "PH": ("", ["Manila"]), "PK": ("", ["Karachi", "Lahore", "Islamabad"]),
    "KZ": ("", ["Almaty", "Astana"]), "UZ": ("", ["Tashkent|taşkent|taskent"]), "RS": ("", ["Belgrade|beograd|belgrad"]),
    "HR": ("", ["Zagreb"]), "BA": ("", ["Sarajevo|saraybosna"]), "MK": ("", ["Skopje|üsküp|uskup"]),
    "AL": ("", ["Tirana|tiran"]), "XK": ("", ["Pristina|priştine|pristine", "Prizren"]), "EE": ("", ["Tallinn"]),
    "LV": ("", ["Riga"]), "LT": ("", ["Vilnius"]), "SK": ("", ["Bratislava"]), "SI": ("", ["Ljubljana"]),
    "IS": ("", ["Reykjavik|reykjavík"]), "LU": ("", []), "MT": ("", ["Valletta"]),
}

US_STATES = {
    "al": "Alabama", "ak": "Alaska", "az": "Arizona", "ar": "Arkansas", "ca": "California", "co": "Colorado",
    "ct": "Connecticut", "de": "Delaware", "fl": "Florida", "ga": "Georgia", "hi": "Hawaii", "id": "Idaho",
    "il": "Illinois", "in": "Indiana", "ia": "Iowa", "ks": "Kansas", "ky": "Kentucky", "la": "Louisiana",
    "me": "Maine", "md": "Maryland", "ma": "Massachusetts", "mi": "Michigan", "mn": "Minnesota",
    "ms": "Mississippi", "mo": "Missouri", "mt": "Montana", "ne": "Nebraska", "nv": "Nevada",
    "nh": "New Hampshire", "nj": "New Jersey", "nm": "New Mexico", "ny": "New York", "nc": "North Carolina",
    "nd": "North Dakota", "oh": "Ohio", "ok": "Oklahoma", "or": "Oregon", "pa": "Pennsylvania",
    "ri": "Rhode Island", "sc": "South Carolina", "sd": "South Dakota", "tn": "Tennessee", "tx": "Texas",
    "ut": "Utah", "vt": "Vermont", "va": "Virginia", "wa": "Washington", "wv": "West Virginia",
    "wi": "Wisconsin", "wy": "Wyoming", "dc": "District of Columbia",
}
CA_PROVINCES = {"on": "Ontario", "qc": "Quebec", "bc": "British Columbia", "ab": "Alberta", "mb": "Manitoba",
                "sk": "Saskatchewan", "ns": "Nova Scotia", "nb": "New Brunswick"}


def _build() -> tuple[dict[str, str], dict[str, tuple[str, str]], dict[str, str]]:
    countries: dict[str, str] = {}
    for code, name in COUNTRIES.items():
        countries[fold(name)] = code
    countries.update(_COUNTRY_ALIASES)
    cities: dict[str, tuple[str, str]] = {}
    for code, (_, entries) in _CITIES_RAW.items():
        for entry in entries:
            names = entry.split("|")
            display = names[0]
            for n in names:
                cities[fold(n)] = (display, code)
    states: dict[str, str] = {}
    for abbr, name in US_STATES.items():
        states[fold(name)] = "US"
        states[abbr] = "US"
    for abbr, name in CA_PROVINCES.items():
        states[fold(name)] = "CA"
        states[abbr] = "CA"
    states["georgia"] = "US"
    return countries, cities, states


_COUNTRY_IDX, _CITY_IDX, _STATE_IDX = _build()
_ISO_IDX = {code.lower(): code for code in COUNTRIES}
_AMBIGUOUS_SHORT = {"la", "sf", "dc", "ist", "rio", "bali", "nice", "van", "batman", "mus", "ordu",
                    "essen", "bath", "reading", "split", "mobile", "orange", "kars", "rize"}


def _flag_to_code(text: str) -> str | None:
    chars = [c for c in text if 0x1F1E6 <= ord(c) <= 0x1F1FF]
    if len(chars) >= 2:
        return "".join(chr(ord(c) - 0x1F1E6 + ord("A")) for c in chars[:2])
    return None


def normalize(raw: str) -> dict[str, Any] | None:
    if not raw:
        return None
    raw = raw.strip()
    if not raw or len(raw) > 120 or raw.lower().startswith(("http://", "https://", "www.")):
        return None

    flag_code = _flag_to_code(raw)
    if re.fullmatch(r"[A-Z]{2}", raw) and raw in COUNTRIES:
        flag_code = raw
    text = re.sub(r"[\U0001F000-\U0001FAFF☀-➿]", " ", raw)
    folded = fold(text)
    folded = re.sub(r"[()\[\]\"“”]", " ", folded)
    parts = [p.strip(" .") for p in re.split(r"[,/|;·•\-–—]+| - ", folded) if p.strip(" .")]

    if not parts and not flag_code:
        return None
    whole = " ".join(parts)
    if all(_COUNTRY_IDX.get(p) == "" for p in parts) and parts:
        return None

    city_hits: list[tuple[str, str, int]] = []
    if whole in _CITY_IDX and (len(parts) > 1 or whole not in _AMBIGUOUS_SHORT):
        d, c = _CITY_IDX[whole]
        city_hits.append((d, c, -1))
    for idx, p in enumerate(parts):
        if p in _CITY_IDX and not (len(parts) == 1 and p in _AMBIGUOUS_SHORT):
            d, c = _CITY_IDX[p]
            city_hits.append((d, c, idx))

    cand_sets: list[set[str]] = []
    for idx, p in enumerate(parts):
        s: set[str] = set()
        if _COUNTRY_IDX.get(p):
            s.add(_COUNTRY_IDX[p])
        if len(p) == 2 and len(parts) > 1:
            if p in _ISO_IDX:
                s.add(_ISO_IDX[p])
            if p in US_STATES:
                s.add("US")
            if p in CA_PROVINCES:
                s.add("CA")
        elif p in _STATE_IDX and len(p) > 2:
            s.add(_STATE_IDX[p])
        if s:
            cand_sets.append(s)
    if flag_code and flag_code in COUNTRIES:
        cand_sets.append({flag_code})
    union = set().union(*cand_sets) if cand_sets else set()

    city = country = None
    for d, c, _ in city_hits:
        if not union or c in union:
            city, country = d, c
            break
    if not country and cand_sets:
        last = cand_sets[-1]
        if len(last) == 1:
            country = next(iter(last))
        else:
            country = "US" if "US" in last else sorted(last)[0]

    if not city and not country:
        words = folded.split()
        for n in (3, 2, 1):
            for j in range(len(words) - n + 1):
                chunk = " ".join(words[j:j + n])
                if len(chunk) < 3 or chunk in _AMBIGUOUS_SHORT:
                    continue
                if not city and chunk in _CITY_IDX:
                    cd, cc = _CITY_IDX[chunk]
                    if not country or country == cc:
                        city, country = cd, cc
                elif not country and _COUNTRY_IDX.get(chunk):
                    country = _COUNTRY_IDX[chunk]

    if city:
        cname = COUNTRIES.get(country or "", "")
        label = f"{city}, {cname}" if cname else city
        key = f"city:{fold(city)}|{country or ''}"
    elif country:
        label = COUNTRIES.get(country, country)
        key = f"country:{country}"
    else:
        label = re.sub(r"\s+", " ", raw).strip()
        key = "raw:" + re.sub(r"[^a-z0-9]+", " ", folded).strip()
        if key == "raw:":
            return None
    return {
        "raw": raw,
        "key": key,
        "label": label,
        "city": city,
        "country_code": country,
        "country": COUNTRIES.get(country or "", "") if country else "",
    }
