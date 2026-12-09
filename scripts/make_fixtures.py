"""Test fixture'larını gerçek kaynak dosyalardan kesit alarak üretir (veri elle yazılmaz).

Önce import çalışmış olmalı (data/raw önbelleği). Kullanım: uv run python scripts/make_fixtures.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from hadis.importers.fawaz import RAW_DIR, edition_specs, fetch, num_str  # noqa: E402

OUT = ROOT / "tests" / "fixtures" / "fawazahmed0" / "1"

# kitap -> alınacak hadis numaraları (bölüm sınırları ve kenar durumlar)
PICK = {
    "bukhari": lambda n: n <= 10 or n in (402.2, 403, 5710),     # ondalıklı no, boş Arapça metin
    "abudawud": lambda n: n <= 12,                                # çok âlimli dereceler
    "nasai": lambda n: n <= 6,                                    # boş Türkçe metinler
}


def main():
    editions = json.loads(fetch("editions")[0])
    subset = {}
    for book, pick in PICK.items():
        subset[book] = editions[book]
        keep_sections = set()
        for code, _, _ in edition_specs(book):
            src = json.loads(fetch(f"editions/{code}")[0])
            hs = [h for h in src["hadiths"] if pick(float(h["hadithnumber"]))]
            md = src["metadata"]
            for num, det in md["section_details"].items():
                if any(det["hadithnumber_first"] <= float(h["hadithnumber"]) <= det["hadithnumber_last"] for h in hs):
                    keep_sections.add(num)
            meta = {"name": md["name"],
                    "sections": {k: v for k, v in md["sections"].items() if k in keep_sections},
                    "section_details": {k: v for k, v in md["section_details"].items() if k in keep_sections}}
            p = OUT / "editions" / f"{code}.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"metadata": meta, "hadiths": hs}, ensure_ascii=False, indent=1), encoding="utf-8")
            print(code, [num_str(h["hadithnumber"]) for h in hs])
    (OUT / "editions.json").write_text(json.dumps(subset, ensure_ascii=False, indent=1), encoding="utf-8")
    tajrid_fixture()
    humaydi_fixture()
    jamiusul_fixture()
    hadeethenc_fixture()


def hadeethenc_fixture():
    """HadeethEnc SQLite'tan kesit: bir kök kategori ağacı ve ilk 15 hadisi (gerçek veri)."""
    import io
    import sqlite3
    import zipfile
    from hadis.importers import hadeethenc as he
    version, db_bytes, _ = he.fetch()
    src_path = he.RAW / version / "hadeethenc-tr.sqlite"
    src_path.write_bytes(db_bytes)
    src = sqlite3.connect(src_path)
    out_dir = ROOT / "tests" / "fixtures" / "hadeethenc" / version
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / "hadeethenc-tr.sqlite"
    tmp.unlink(missing_ok=True)
    dst = sqlite3.connect(tmp)
    for (sql,) in src.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name != 'sqlite_sequence'"):
        dst.execute(sql)
    root = src.execute("SELECT id FROM categories WHERE parent_id = 0 ORDER BY id LIMIT 1").fetchone()[0]
    cats = [root]
    while True:
        more = [r[0] for r in src.execute(
            f"SELECT id FROM categories WHERE parent_id IN ({','.join('?' * len(cats))}) AND id NOT IN ({','.join('?' * len(cats))})",
            (*cats, *cats))]
        if not more:
            break
        cats += more
    dst.executemany("INSERT INTO categories VALUES (?,?,?,?)",
                    src.execute(f"SELECT * FROM categories WHERE id IN ({','.join('?' * len(cats))})", cats).fetchall())
    hids = [r[0] for r in src.execute(
        f"SELECT DISTINCT hadeeth_id FROM category_hadeeth WHERE category_id IN ({','.join('?' * len(cats))}) ORDER BY hadeeth_id LIMIT 15", cats)]
    dst.executemany(f"INSERT INTO hadeeths VALUES ({','.join('?' * 10)})",
                    src.execute(f"SELECT * FROM hadeeths WHERE id IN ({','.join('?' * len(hids))})", hids).fetchall())
    dst.executemany("INSERT INTO category_hadeeth(category_id, hadeeth_id) VALUES (?,?)", src.execute(
        f"SELECT category_id, hadeeth_id FROM category_hadeeth WHERE hadeeth_id IN ({','.join('?' * len(hids))}) "
        f"AND category_id IN ({','.join('?' * len(cats))})", (*hids, *cats)).fetchall())
    dst.commit()
    dst.close()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(tmp, "tr.sqlite")
    (out_dir / "hadeethenc-tr.zip").write_bytes(buf.getvalue())
    tmp.unlink()
    print("hadeethenc fixture:", len(cats), "kategori,", len(hids), "hadis")


def jamiusul_fixture():
    """Câmiu'l-Usûl'ün başı (başlık hiyerarşisi, ilk maddeler, garîb bölümleri): gerçek dosyadan kesit."""
    from hadis.importers import openiti_jamiusul as j
    from hadis.importers.openiti_common import fetch as ofetch
    raw, cache = ofetch(j.REPO, j.COMMIT, j.PATH)
    lines = raw.decode("utf-8").splitlines(keepends=True)
    end = next(i for i, l in enumerate(lines) if l.startswith("### | 9 -"))
    out = ROOT / "tests" / "fixtures" / "openiti" / cache.name
    out.write_text("".join(lines[:end]), encoding="utf-8")
    print("jamiusul fixture:", out.name, end, "satır")


def humaydi_fixture():
    """Humeydî dosyasının başı (ilk maddeler, iki kategori): gerçek dosyadan kesit."""
    from hadis.importers import openiti_humaydi as h
    from hadis.importers.openiti_common import fetch as ofetch
    raw, cache = ofetch(h.REPO, h.COMMIT, h.PATH)
    lines = raw.decode("utf-8").splitlines(keepends=True)
    end = next(i for i, l in enumerate(lines) if l.startswith("### | 13 -"))
    out = ROOT / "tests" / "fixtures" / "openiti" / cache.name
    out.write_text("".join(lines[:end]), encoding="utf-8")
    print("humaydi fixture:", out.name, end, "satır")


def tajrid_fixture():
    """Tecrîd dosyasının başı (başlık + ilk maddeler, bir zevâid dahil): gerçek dosyadan kesit."""
    from hadis.importers import openiti_tajrid as t
    lines = t.fetch().decode("utf-8").splitlines(keepends=True)
    end = next(i for i, l in enumerate(lines) if l.startswith("### | 8 -"))
    out = ROOT / "tests" / "fixtures" / "openiti" / t.RAW.name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(lines[:end]), encoding="utf-8")
    print("tajrid fixture:", out.name, end, "satır")


if __name__ == "__main__":
    main()
