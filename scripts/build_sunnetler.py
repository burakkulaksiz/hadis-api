"""Sünnet-i Seniyye derlemesini (hadis/data/sunnetler.json) üretir.

Derleme: proje (yapay zekâ yardımıyla), kaynak hadisler veritabanından seçildi; metin yazılmaz, yalnızca
(koleksiyon, numara) referansı tutulur. Başlıklar "proje açıklaması"dır; fıkhî hüküm bildirmez.
Kimlikler (s001…) kalıcıdır: kullanıcı işaretleri bunlara bağlıdır; yeni maddeler sona eklenir.
Kullanım: python scripts/build_sunnetler.py MADDELER.txt  (satır: kategori|heid,heid|başlık)
"""
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "hadis" / "data" / "sunnetler.json"
CATEGORIES = [  # (id, ad, birleştirilen ham etiketler)
    ("temizlik", "Temizlik ve fıtrat", ["temizlik"]),
    ("abdest", "Abdest ve gusül", ["abdest", "gusul"]),
    ("namaz", "Namaz ve ezan", ["namaz", "ezan"]),
    ("mescid", "Mescid, cemaat ve cuma", ["mescid", "cuma", "bayram"]),
    ("nafile", "Nafile ve gece namazı", ["nafile"]),
    ("kuran", "Kur'an", ["kuran"]),
    ("zikir", "Zikir ve istiğfar", ["zikir"]),
    ("dua", "Dua", ["dua"]),
    ("oruc", "Oruç ve Ramazan", ["oruc", "ramazan"]),
    ("yemek", "Yeme ve içme", ["yemek"]),
    ("uyku", "Uyku, uyanma ve rüya", ["uyku", "ruya", "gece"]),
    ("giyim", "Giyim ve süslenme", ["giyim"]),
    ("yol", "Ev, yol ve yolculuk", ["ev", "yol", "yolculuk"]),
    ("selam", "Selam, ziyaret ve meclis", ["selam", "meclis", "davet", "hapsirma"]),
    ("konusma", "Dil ve konuşma", ["konusma"]),
    ("ahlak", "Güzel ahlak", ["ahlak", "musibet"]),
    ("aile", "Aile ve çocuk", ["aile"]),
    ("akraba", "Anne-baba, akraba ve komşu", ["akraba", "komsu"]),
    ("sadaka", "Sadaka, infak ve alışveriş", ["sadaka", "ticaret"]),
    ("hasta", "Hastalık, şifa ve vefat", ["hasta", "cenaze"]),
    ("hac", "Hac, umre ve mübarek günler", ["hac"]),
]


def main(src):
    raw = {tag: cid for cid, _, tags in CATEGORIES for tag in tags}
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"items": []}
    by_key = {tuple(r["n"] for r in it["refs"]): it["id"] for it in old["items"]}
    next_id = max([int(i["id"][1:]) for i in old["items"]] or [0]) + 1
    items, seen = [], set()
    for line in Path(src).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        tag, ids, title = line.split("|", 2)
        refs = [{"c": "hadeethenc", "n": n.strip()} for n in ids.split(",")]
        key = tuple(r["n"] for r in refs)
        assert key not in seen, line
        seen.add(key)
        iid = by_key.get(key)
        if iid is None:
            iid, next_id = f"s{next_id:03d}", next_id + 1
        items.append({"id": iid, "cat": raw[tag], "title": title.strip(), "refs": refs})
    order = {c[0]: i for i, c in enumerate(CATEGORIES)}
    items.sort(key=lambda it: (order[it["cat"]], it["id"]))
    data = {
        "_note": "Proje derlemesi: başlıklar proje açıklamasıdır, fıkhî hüküm bildirmez. Hadis metinleri veritabanından gelir.",
        "version": "2026-12-10",
        "categories": [{"id": c, "name": n} for c, n, _ in CATEGORIES],
        "items": items,
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(items)} madde")


if __name__ == "__main__":
    main(sys.argv[1])
