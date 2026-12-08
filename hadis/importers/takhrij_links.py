"""Derece metinlerindeki tahric atıflarından kitaplar arası bağlantı üretir.

Kaynak: fawazahmed0 derece verisinde Zubair Ali Zai'nin "Sahih Bukhari (N) Sahih Muslim (M)" atıfları.
- Buhârî numarası: fawaz.hadithnumber
- Müslim numarası: Abdülbâkî numarası = fawaz.arabicnumber tabanı (ör. 191 -> 191.01 ilk rivayet)
Bağlantı kaynaktan gelir (hesaplanmış değildir). Kullanım: python -m hadis.importers.takhrij_links
"""
import argparse
import collections
import json
import re

from hadis.db import connect, init_schema

PATTERN = re.compile(r"Sahih (Bukhari|Muslim)\s*\((\d+)")
RELATION = "takhrij"


def run(db_path=None, log=print):
    conn = connect(db_path)
    init_schema(conn)
    with conn:
        src = conn.execute("SELECT id FROM sources WHERE code='fawazahmed0'").fetchone()[0]
        bukhari = {v: h for v, h in conn.execute(
            """SELECT n.value, n.hadith_id FROM hadith_numbers n JOIN collections c ON c.id=n.collection_id
               WHERE c.slug='bukhari' AND n.scheme='fawaz.hadithnumber'""")}
        muslim = {}
        for v, h in conn.execute(
                """SELECT n.value, n.hadith_id FROM hadith_numbers n JOIN collections c ON c.id=n.collection_id
                   WHERE c.slug='muslim' AND n.scheme='fawaz.arabicnumber' ORDER BY CAST(n.value AS REAL)"""):
            muslim.setdefault(v.split(".")[0], h)
        targets = {"Bukhari": bukhari, "Muslim": muslim}
        conn.execute("DELETE FROM hadith_links WHERE relation=? AND source_id=?", (RELATION, src))
        stats, missing = collections.Counter(), collections.Counter()
        for hid, slug, scholar, grade in conn.execute(
                """SELECT g.hadith_id, c.slug, s.name, g.grade FROM grades g JOIN scholars s ON s.id=g.scholar_id
                   JOIN hadiths h ON h.id=g.hadith_id JOIN collections c ON c.id=h.collection_id
                   WHERE g.grade LIKE '%Sahih Bukhari (%' OR g.grade LIKE '%Sahih Muslim (%'""").fetchall():
            for book, num in PATTERN.findall(grade):
                tgt = targets[book].get(num)
                if tgt is None:
                    missing[(slug, book)] += 1
                    continue
                note = {"scholar": scholar, "book": book.lower(), "ref": num, "raw": grade}
                conn.execute("""INSERT OR REPLACE INTO hadith_links(hadith_id_a, hadith_id_b, relation, source_id, note)
                                VALUES (?,?,?,?,?)""", (hid, tgt, RELATION, src, json.dumps(note, ensure_ascii=False)))
                stats[(slug, book)] += 1
    log(f"Tahric bağlantıları: {dict(stats)}; bulunamayan numara: {dict(missing)}")
    return conn


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db")
    run(p.parse_args(argv).db)


if __name__ == "__main__":
    main()
