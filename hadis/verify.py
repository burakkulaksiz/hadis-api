"""İçe aktarma sonrası kontrol: veritabanını kaynak dosyalarla karşılaştırır.

Kullanım: python -m hadis.verify [--db yol] [--md rapor.md]
"""
import argparse
import json
import sys
from collections import defaultdict

from hadis.db import connect
from hadis.importers.fawaz import BOOKS, edition_specs, fetch, num_str


def check(conn, books=None):
    rows, ok = [], True
    for book in books or BOOKS:
        coll = conn.execute("SELECT id FROM collections WHERE slug=?", (book,)).fetchone()
        db_hadiths = conn.execute("SELECT COUNT(*) FROM hadiths WHERE collection_id=?", (coll[0],)).fetchone()[0] if coll else 0
        union = set()
        for code, _, _ in edition_specs(book):
            src = json.loads(fetch(f"editions/{code}")[0])
            hs = src["hadiths"]
            union |= {num_str(h["hadithnumber"]) for h in hs}
            src_texts = sum(1 for h in hs if (h.get("text") or "").strip())
            src_grades = sum(len(h.get("grades") or []) for h in hs)
            ed = conn.execute("SELECT id, kind FROM editions WHERE code=?", (code,)).fetchone()
            db_texts = conn.execute("SELECT COUNT(*) FROM hadith_texts WHERE edition_id=?", (ed[0],)).fetchone()[0]
            db_empty = conn.execute(
                "SELECT COUNT(*) FROM import_issues WHERE edition_id=? AND issue='empty_text'", (ed[0],)).fetchone()[0]
            db_grades = conn.execute("SELECT COUNT(*) FROM grades WHERE edition_id=?", (ed[0],)).fetchone()[0]
            grades_ok = ed[1] != "original" or db_grades == src_grades
            row_ok = db_texts == src_texts and db_texts + db_empty == len(hs) and grades_ok
            rows.append(dict(book=book, edition=code, source=len(hs), texts=db_texts, empty=db_empty,
                             src_grades=src_grades if ed[1] == "original" else None,
                             db_grades=db_grades if ed[1] == "original" else None, ok=row_ok))
            ok &= row_ok
        if db_hadiths != len(union):
            ok = False
            rows.append(dict(book=book, edition="(hadis kaydı)", source=len(union), texts=db_hadiths,
                             empty=0, src_grades=None, db_grades=None, ok=False))
    return ok, rows


def issues(conn, books=None):
    out = defaultdict(lambda: defaultdict(list))
    q = """SELECT e.code, i.issue, i.number FROM import_issues i JOIN editions e ON e.id=i.edition_id
           JOIN collections c ON c.id=e.collection_id"""
    for code, kind, number in conn.execute(q):
        if books and not any(code.endswith("-" + b) or code.endswith("-" + b + "1") for b in books):
            continue
        out[code][kind].append(number)
    return out


def to_markdown(conn, books=None):
    ok, rows = check(conn, books)
    lines = ["# İçe aktarma raporu", "", f"Genel sonuç: {'✅ TAMAM' if ok else '❌ HATA'}", "",
             "| Baskı | Kaynak kayıt | DB metin | Boş metin | Derece (kaynak/DB) | Durum |",
             "|---|---|---|---|---|---|"]
    for r in rows:
        g = f"{r['src_grades']}/{r['db_grades']}" if r["src_grades"] is not None else "—"
        lines.append(f"| {r['edition']} | {r['source']} | {r['texts']} | {r['empty']} | {g} | {'✅' if r['ok'] else '❌'} |")
    lines += ["", "## Sorunlu kayıtlar (hadis numaraları)", ""]
    for code, kinds in sorted(issues(conn, books).items()):
        for kind, nums in sorted(kinds.items()):
            nums = sorted((n for n in nums if n is not None), key=float)
            lines.append(f"- **{code}** `{kind}` ({len(nums)}): {', '.join(nums) if nums else '—'}")
    return ok, "\n".join(lines) + "\n"


def report(conn, books=None, md_path=None):
    ok, rows = check(conn, books)
    print(f"\n{'Baskı':<16}{'Kaynak':>8}{'Metin':>8}{'Boş':>7}{'Derece':>14}  Durum")
    for r in rows:
        g = f"{r['src_grades']}/{r['db_grades']}" if r["src_grades"] is not None else "-"
        print(f"{r['edition']:<16}{r['source']:>8}{r['texts']:>8}{r['empty']:>7}{g:>14}  {'OK' if r['ok'] else 'HATA'}")
    print("\nSonuç:", "TAMAM" if ok else "HATA")
    if md_path:
        _, md = to_markdown(conn, books)
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(md)
    return ok


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db")
    p.add_argument("--md", help="Markdown rapor dosyası")
    a = p.parse_args(argv)
    sys.exit(0 if report(connect(a.db), md_path=a.md) else 1)


if __name__ == "__main__":
    main()
