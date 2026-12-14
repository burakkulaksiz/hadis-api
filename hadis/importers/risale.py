"""Risale-i Nur'daki hadis alıntıları (hadis/data/risale_hadisler.json) içe aktarıcı + hadislerimizle eşleştirme.

- Kaynak: erisale.com (sitenin "hadis" olarak işaretlediği alıntılar, meali ve kaynak notu); yalnızca alıntı ve
  çevresindeki paragraflar (bağlam) saklanır. Metinler değiştirilmez.
- Eşleştirme HESAPLANMIŞTIR: alıntının nadir kelimelerinin aday hadiste bulunma oranı (IDF ağırlıklı) + kısa
  alıntılarda ardışık ifade kontrolü; kaynak notunda kitap adı geçiyorsa eşik düşer.

Kullanım: python -m hadis.importers.risale [--db yol]
"""
import argparse
import collections
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from hadis.db import connect, init_schema
from hadis.importers.openiti_jamiusul import Index
from hadis.normalize import normalize, normalize_arabic

DATA = Path(__file__).resolve().parent.parent / "data" / "risale_hadisler.json"
SLUG = "risale"
RELATION = "risale_quote"
METHOD = "idf-coverage+phrase-v2"
MIN_IDF = 2.5
MIN_COV = 0.8            # kaynak notu kitabı doğrulamıyorsa
MIN_COV_REF = 0.65       # kaynak notunda o kitap geçiyorsa
MIN_PHRASE_SHORT = 0.6   # 3'ten az nadir kelimeli kısa alıntı: kaynak notu kitabı gösteriyorsa ardışık ifade oranı
MIN_PHRASE_NOREF = 0.25  # kaynak notu kitabı göstermiyorsa en az ifade oranı
TARGETS = ["bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah", "malik", "hadeethenc", "jamiusul"]
REF_NAMES = {  # kaynak notundaki adlar (normalize edilmiş Türkçe) -> koleksiyon
    "bukhari": ["buhari"], "muslim": ["muslim"], "abudawud": ["ebu davud", "ebû dâvûd"],
    "tirmidhi": ["tirmizi"], "nasai": ["nesai"], "ibnmajah": ["ibni mace", "ibn mace", "ibn-i mace"],
    "malik": ["muvatta"],
}


def ref_books(ref):
    from hadis.normalize import normalize_turkish
    r = normalize_turkish(ref or "").replace("-", " ").replace("'", "")
    return {b for b, names in REF_NAMES.items() if any(normalize_turkish(n) in r for n in names)}


def load_targets(conn):
    docs, texts = {}, {}
    for slug in TARGETS:
        scheme = {"hadeethenc": "hadeethenc.id", "jamiusul": "openiti.jamiusul"}.get(slug, "fawaz.hadithnumber")
        rows = conn.execute(
            """SELECT n.value, n.hadith_id, t.text_normalized FROM hadith_numbers n
               JOIN collections c ON c.id = n.collection_id
               JOIN hadith_texts t ON t.hadith_id = n.hadith_id AND t.kind = 'original' AND t.language = 'ar'
               WHERE c.slug = ? AND n.scheme = ?""", (slug, scheme)).fetchall()
        if rows:
            docs[slug] = {hid: (num, set((txt or "").split())) for num, hid, txt in rows}
            texts[slug] = {hid: " " + (txt or "") + " " for _, hid, txt in rows}
    return docs, texts


def phrase_ratio(words, text):
    """Alıntının en uzun ardışık kelime dizisinin metinde geçme oranı."""
    best, n = 0, len(words)
    for i in range(n):
        for j in range(n, i + best, -1):
            if " " + " ".join(words[i:j]) + " " in text:
                best = j - i
                break
    return best / n if n else 0


def match(index, texts, quote_ar, ref):
    words = normalize_arabic(quote_ar).split()
    rare = [w for w in set(words) if index.idf.get(w, 0) > MIN_IDF]
    total = sum(index.idf[w] for w in rare)
    if not rare or total == 0:
        return []
    named = ref_books(ref)
    out = []
    for book in index.docs:
        best = None
        for k, _ in index.candidates(set(words), book, top=15):
            dw = index.docs[book][k][1]
            cov = sum(index.idf[w] for w in rare if w in dw) / total
            if cov < MIN_COV_REF:
                continue
            ph = phrase_ratio(words, texts[book][k])
            if len(rare) < 3 and ph < (MIN_PHRASE_SHORT if book in named else 1.0):
                continue  # kısa alıntı: not kitabı göstermiyorsa ifade tam geçmeli
            if book not in named and ph < (0.5 if len(words) <= 8 else MIN_PHRASE_NOREF):
                continue  # not kitabı göstermiyorsa: kısa alıntıda ifadenin yarısı ardışık geçmeli
            if cov < (MIN_COV_REF if book in named else MIN_COV):
                continue
            if cov < MIN_COV and ph < 0.5:  # yalnız kaynak notuna dayanan zayıf eşleşmede ifade de tutmalı
                continue
            key = (cov, ph)
            if best is None or key > best[1]:
                best = (k, key)
        if best:
            k, (cov, ph) = best
            out.append({"book": book, "hadith_id": k, "number": index.docs[book][k][0], "score": round(cov, 3),
                        "phrase": round(ph, 3), "ref_agrees": book in named})
    return out


def run(db_path=None, log=print):
    raw = DATA.read_bytes()
    data = json.loads(raw)
    conn = connect(db_path)
    init_schema(conn)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sha = hashlib.sha256(raw).hexdigest()
    with conn:
        conn.execute("""INSERT INTO sources(code, name, url, license) VALUES ('erisale', 'eRisale (erisale.com)', ?, ?)
                        ON CONFLICT(code) DO UPDATE SET name=excluded.name, url=excluded.url, license=excluded.license""",
                     (data["source"], "Kişisel, ticari olmayan kullanım (erisale.com kullanım şartları); yalnızca alıntılar"))
        src = conn.execute("SELECT id FROM sources WHERE code='erisale'").fetchone()[0]
        conn.execute("""INSERT INTO collections(slug, name_tr, name_en, name_ar, kind) VALUES (?,?,?,?, 'risale')
                        ON CONFLICT(slug) DO UPDATE SET name_tr=excluded.name_tr, kind=excluded.kind""",
                     (SLUG, "Risale-i Nur'daki hadisler", "Hadiths in the Risale-i Nur", None))
        coll = conn.execute("SELECT id FROM collections WHERE slug=?", (SLUG,)).fetchone()[0]
        eds = {}
        for code, lang, kind, author in (("erisale-ar", "ar", "original", "Bediüzzaman Said Nursî (alıntıladığı metin)"),
                                         ("erisale-meal", "tr", "translation", "eRisale meali"),
                                         ("erisale-baglam", "tr", "context", "Bediüzzaman Said Nursî, Risale-i Nur")):
            conn.execute("""INSERT INTO editions(source_id, code, collection_id, language, kind, author, version, url,
                                                 content_sha256, fetched_at, metadata_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)
                            ON CONFLICT(source_id, code) DO UPDATE SET collection_id=excluded.collection_id,
                              kind=excluded.kind, author=excluded.author, version=excluded.version,
                              content_sha256=excluded.content_sha256, fetched_at=excluded.fetched_at""",
                         (src, code, coll, lang, kind, author, data["fetched"], data["source"], sha, now,
                          json.dumps({"note": data["_note"]}, ensure_ascii=False)))
            eds[code] = conn.execute("SELECT id FROM editions WHERE source_id=? AND code=?", (src, code)).fetchone()[0]
        # kitaplar = bölümler
        secs = {}
        for n, (book, name) in enumerate(data["books"].items(), 1):
            if not any(q["book"] == book for q in data["quotes"]):
                continue
            row = conn.execute("SELECT id FROM sections WHERE collection_id=? AND number=?", (coll, str(n))).fetchone()
            if row:
                conn.execute("UPDATE sections SET name_tr=?, name_en=? WHERE id=?", (name, book, row[0]))
                secs[book] = row[0]
            else:
                secs[book] = conn.execute("""INSERT INTO sections(collection_id, source_id, number, sort_key, name_tr, name_en, level)
                                             VALUES (?,?,?,?,?,?,1)""", (coll, src, str(n), float(n), name, book)).lastrowid
        existing = {v: h for v, h in conn.execute(
            "SELECT value, hadith_id FROM hadith_numbers WHERE collection_id=? AND scheme='risale.id'", (coll,))}
        keep = set()
        for i, q in enumerate(data["quotes"], 1):
            attrs = {k: q.get(k) for k in ("book", "page", "section", "url", "ref", "basis")}
            hid = existing.get(q["id"])
            if hid is None:
                hid = conn.execute("INSERT INTO hadiths(collection_id, section_id, sort_key, attributes_json) VALUES (?,?,?,?)",
                                   (coll, secs[q["book"]], float(i), json.dumps(attrs, ensure_ascii=False))).lastrowid
                conn.execute("INSERT INTO hadith_numbers(hadith_id, scheme, value, source_id, collection_id) VALUES (?,?,?,?,?)",
                             (hid, "risale.id", q["id"], src, coll))
            else:
                conn.execute("UPDATE hadiths SET section_id=?, sort_key=?, attributes_json=? WHERE id=?",
                             (secs[q["book"]], float(i), json.dumps(attrs, ensure_ascii=False), hid))
            keep.add(hid)
            layers = [("erisale-ar", "ar", "original", q["ar"])]
            if q["meal"]:
                layers.append(("erisale-meal", "tr", "translation", q["meal"]))
            layers.append(("erisale-baglam", "tr", "context", json.dumps(q["context"], ensure_ascii=False)))
            for code, lang, kind, text in layers:
                norm = normalize(text, lang) if kind != "context" else None
                conn.execute("""INSERT INTO hadith_texts(hadith_id, edition_id, language, kind, text, text_normalized)
                                VALUES (?,?,?,?,?,?) ON CONFLICT(hadith_id, edition_id) DO UPDATE SET
                                text=excluded.text, text_normalized=excluded.text_normalized""",
                             (hid, eds[code], lang, kind, text, norm))
        stale = set(existing.values()) - keep
        for hid in stale:
            conn.execute("DELETE FROM hadiths WHERE id=?", (hid,))
        conn.execute("INSERT INTO texts_fts(texts_fts) VALUES ('rebuild')")
        # eşleştirme
        docs, texts = load_targets(conn)
        stats = collections.Counter()
        conn.execute("DELETE FROM hadith_links WHERE relation=?", (RELATION,))
        if docs:
            index = Index(docs, MIN_IDF)
            for q in data["quotes"]:
                hid = existing.get(q["id"]) or conn.execute(
                    "SELECT hadith_id FROM hadith_numbers WHERE collection_id=? AND scheme='risale.id' AND value=?",
                    (coll, q["id"])).fetchone()[0]
                ms = match(index, texts, q["ar"], q["ref"])
                stats["matched" if ms else "unmatched"] += 1
                for m in ms:
                    note = {"method": METHOD, "computed": True, "score": m["score"], "phrase": m["phrase"],
                            "ref_agrees": m["ref_agrees"]}
                    conn.execute("""INSERT OR REPLACE INTO hadith_links(hadith_id_a, hadith_id_b, relation, source_id, note)
                                    VALUES (?,?,?,?,?)""", (hid, m["hadith_id"], RELATION, src, json.dumps(note)))
                    stats[f"link_{m['book']}"] += 1
    n = len(data["quotes"])
    log(f"Risale: {n} hadis alıntısı, mealsiz: {sum(1 for q in data['quotes'] if not q['meal'])}, eşleşme: {dict(stats)}")
    return conn, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db")
    a = ap.parse_args(argv)
    run(a.db)[0].close()


if __name__ == "__main__":
    main()
