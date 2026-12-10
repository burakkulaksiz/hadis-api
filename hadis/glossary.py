"""Hadis usulü sözlüğü (proje açıklaması) ve metin içindeki terimleri bulma."""
import json
import re
from functools import lru_cache
from pathlib import Path

from hadis.normalize import normalize_turkish

DATA = Path(__file__).with_name("data") / "terimler.json"


def _norm(s):
    s = normalize_turkish(s or "")
    s = re.sub(r"[‘’'`ʿʾ\-]", "", s)
    s = re.sub(r"[^\w؀-ۿ() ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


@lru_cache(maxsize=1)
def _load():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    terms = data["terms"]
    by_id = {t["id"]: t for t in terms}
    patterns = []
    for t in terms:
        for a in {t["term"], *t["aliases"]}:
            na = _norm(a)
            if len(na) >= 3:
                patterns.append((na, t["id"]))
    patterns.sort(key=lambda p: -len(p[0]))  # en uzun eşleşme önce ("hasan sahih" > "sahih")
    return data["categories"], terms, by_id, patterns


def categories():
    return _load()[0]


def all_terms():
    return _load()[1]


def get(term_id):
    return _load()[2].get(term_id)


def find(text):
    """Metinde geçen terimler (en uzun eşleşme önce, çakışmasız, sıralı)."""
    _, _, by_id, patterns = _load()
    s = f" {_norm(text)} "
    taken = [False] * len(s)
    hits = []
    for pat, tid in patterns:
        needle = f" {pat} " if pat.isascii() or " " in pat else pat
        start = 0
        while True:
            i = s.find(needle, start)
            if i < 0:
                break
            j = i + len(needle)
            a, b = (i + 1, j - 1) if needle.startswith(" ") else (i, j)  # sınır boşlukları paylaşılabilir
            if not any(taken[a:b]):
                for k in range(a, b):
                    taken[k] = True
                hits.append((i, tid))
            start = i + 1
    seen, out = set(), []
    for _, tid in sorted(hits):
        if tid not in seen:
            seen.add(tid)
            out.append(by_id[tid])
    return out


def search(q):
    nq = _norm(q)
    if not nq:
        return all_terms()
    return [t for t in all_terms() if nq in _norm(" ".join([t["term"], *t["aliases"], t["short"]]))]
