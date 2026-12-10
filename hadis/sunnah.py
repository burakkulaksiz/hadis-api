"""Sünnet-i Seniyye: günlük hayatta uygulanan sünnetler derlemesi (hadis/data/sunnetler.json).

Başlıklar proje açıklamasıdır; hadis metinleri ve dereceleri veritabanından (HadeethEnc) gelir.
"""
import json
from datetime import date
from functools import lru_cache
from pathlib import Path

from hadis import topics

DATA = Path(__file__).parent / "data" / "sunnetler.json"


@lru_cache
def _load():
    d = json.loads(DATA.read_text(encoding="utf-8"))
    return d, {it["id"]: it for it in d["items"]}


def version():
    return _load()[0]["version"]


def categories():
    d, _ = _load()
    return [{**c, "count": sum(1 for it in d["items"] if it["cat"] == c["id"])} for c in d["categories"]]


def category(cat_id):
    return next((c for c in categories() if c["id"] == cat_id), None)


def all_items():
    return _load()[0]["items"]


def items(cat_id):
    return [it for it in all_items() if it["cat"] == cat_id]


def get(item_id):
    return _load()[1].get(item_id)


def daily(day: date | None = None):
    lst = all_items()
    return lst[((day or date.today()).toordinal() * 7919) % len(lst)]


def with_hadiths(item):
    """Maddeyi, dayandığı hadislerin veritabanındaki kayıtlarıyla döner (bulunamayanlar atlanır)."""
    hs = [topics.entry_by_number(r["n"], r["c"]) for r in item["refs"]]
    return {**item, "hadiths": [h for h in hs if h]}


def check(db_path=None):
    """Her referansın veritabanında bulunduğunu ve sahih/hasen derecesi taşıdığını doğrular (Docker build'de çalışır)."""
    from hadis.db import connect
    conn = connect(db_path) if db_path else connect()
    bad = []
    for it in all_items():
        for r in it["refs"]:
            row = conn.execute("""SELECT h.attributes_json FROM hadith_numbers n JOIN hadiths h ON h.id = n.hadith_id
                                  JOIN collections c ON c.id = n.collection_id
                                  WHERE c.slug = ? AND n.scheme = 'hadeethenc.id' AND n.value = ?""", (r["c"], r["n"])).fetchone()
            grade = json.loads(row[0] or "{}").get("grade", "").lower() if row else ""
            if not row or not ("sahih" in grade or "hasen" in grade):
                bad.append((it["id"], r["n"], grade or "yok"))
    if bad:
        raise SystemExit(f"Sünnet derlemesinde sorunlu referans: {bad}")
    print(f"Sünnet-i Seniyye: {len(all_items())} madde doğrulandı")


if __name__ == "__main__":
    check()
