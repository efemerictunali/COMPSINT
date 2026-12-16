from __future__ import annotations

import re
import unicodedata

_TR_MAP = str.maketrans({
    "ç": "c", "Ç": "c", "ğ": "g", "Ğ": "g", "ı": "i", "İ": "i", "I": "i",
    "ö": "o", "Ö": "o", "ş": "s", "Ş": "s", "ü": "u", "Ü": "u",
})

VOWELS = set("aeiou")


def fold(text: str) -> str:
    text = text.translate(_TR_MAP)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lower()


def tokenize(full_name: str) -> list[str]:
    folded = fold(full_name)
    return [t for t in re.split(r"[^a-z0-9]+", folded) if t]


def devowel(word: str) -> str:
    if len(word) <= 2:
        return word
    return word[0] + "".join(c for c in word[1:] if c not in VOWELS)


def double_last_vowel(word: str) -> str:
    for i in range(len(word) - 1, -1, -1):
        if word[i] in VOWELS:
            return word[: i + 1] + word[i] + word[i + 1 :]
    return word + word[-1]


def generate(full_name: str, count: int = 5) -> list[str]:
    tokens = tokenize(full_name)
    if not tokens:
        raise ValueError("İsimden kullanıcı adı üretilemedi: geçerli harf yok.")

    candidates: list[str] = []
    if len(tokens) == 1:
        t = tokens[0]
        candidates = [t, f"{t}_", f"the{t}", f"{t}official", devowel(t),
                      double_last_vowel(t), f"real{t}", f"{t}1"]
    else:
        f, l = tokens[0], tokens[-1]
        mids = tokens[1:-1]
        if mids:
            m = mids[0]
            alls = "".join([f, *mids])
            candidates = [
                f + l,
                m + l,
                alls + l,
                f"{f}.{l}",
                f"{m}.{l}",
                f"{f}_{l}",
                f"{m}_{l}",
                f[0] + m[0] + l,
                f + m,
                f + devowel(l),
                m + devowel(l),
                f[0] + l, m[0] + l,
                l + f, l + m,
                double_last_vowel(f) + l, double_last_vowel(m) + l,
                f"{f}.{m}.{l}", f"{f}_{m}_{l}",
            ]
            candidates += [mid + l for mid in mids[1:]]
        else:
            candidates = [
                f + l,
                f"{f}.{l}",
                f"{f}_{l}",
                f[0] + l,
                f + devowel(l),
                l + f,
                double_last_vowel(f) + l,
            ]
        candidates += [
            f"{f}-{l}", f + l[0], f"{l}.{f}", f"{l}_{f}", f"{f[0]}.{l}",
            devowel(f) + devowel(l), f + l + "1", f"{f}{l}_", f"the{f}{l}",
        ]

    seen: list[str] = []
    for c in candidates:
        if len(c) >= 3 and c not in seen:
            seen.append(c)
    return seen[:count]


def clean_manual(username: str) -> str:
    return username.strip().lstrip("@")
