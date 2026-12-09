"""HadeethEnc hadislerini Câmiu'l-Usûl maddelerine bağlar (HESAPLANMIŞ eşleşme).

Skor: HadeethEnc Arapça metnindeki nadir kelimelerin Câmi' maddesinde geçme oranı (idf ağırlıklı).
Kabul: skor >= 0.6 ve HadeethEnc'in verdiği kaynak altı kitaptansa Câmi' kodlarıyla örtüşme;
örtüşme yoksa ya da kaynak altı kitap dışındaysa skor >= 0.8.
Kalibrasyon (v1.71.0): eşik 0.6'da altı kitaptan rivayetlerin %88'i eşleşti, %98'inde kodlar örtüştü;
kaynak bilgisi örtüşmeyen ama skoru >= 0.8 olan örneklerin elle kontrolünde hepsi doğruydu.

Kullanım: python -m hadis.importers.link_hadeethenc [--db yol]
"""
import argparse
import collections
import json

from hadis.db import connect, init_schema
from hadis.importers.openiti_jamiusul import Index
from hadis.normalize import normalize_arabic

RELATION = "hadeethenc_jamiusul"
METHOD = "idf-cover-he-v1"
MIN_SCORE = 0.6
MIN_SCORE_UNCONFIRMED = 0.8
MIN_IDF = 2.5
# Anahtarlar normalize_turkish ile yazılmıştır (küçük harf, şapkasız)
ATTRIBUTION_BOOKS = {
    "buhari": {"bukhari"}, "muslim": {"muslim"}, "muttefekun": {"bukhari", "muslim"}, "muttefakun": {"bukhari", "muslim"},
    "ebu davud": {"abudawud"}, "ebu davut": {"abudawud"}, "tirmizi": {"tirmidhi"}, "nesai": {"nasai"},
    "malik": {"malik"}, "muvatta": {"malik"},
}
SIX = {"bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "malik"}


def attribution_books(text):
    from hadis.normalize import normalize_turkish
    t = normalize_turkish(text or "")
    out = set()
    for k, v in ATTRIBUTION_BOOKS.items():
        if k in t:
            out |= v
    return out


def run(db_path=None, log=print):
    conn = connect(db_path)
    init_schema(conn)
    entries, codes = {}, {}
    for hid, text, attrs in conn.execute(
            """SELECT h.id, t.text, h.attributes_json FROM hadiths h JOIN collections c ON c.id = h.collection_id
               JOIN hadith_texts t ON t.hadith_id = h.id WHERE c.slug = 'jamiusul'"""):
        entries[hid] = (hid, set(normalize_arabic(text).split()))
        codes[hid] = set(json.loads(attrs or "{}").get("books", []))
    if not entries:
        log("Câmiu'l-Usûl yok, bağlantı kurulmadı")
        return conn
    index = Index({"j": entries}, MIN_IDF)
    he = conn.execute(
        """SELECT h.id, t.text, json_extract(h.attributes_json, '$.attribution') FROM hadiths h
           JOIN collections c ON c.id = h.collection_id JOIN hadith_texts t ON t.hadith_id = h.id
           JOIN editions e ON e.id = t.edition_id WHERE c.slug = 'hadeethenc' AND e.code = 'hadeethenc-ar'""").fetchall()
    src = conn.execute("SELECT id FROM sources WHERE code='hadeethenc'").fetchone()
    stats = collections.Counter()
    with conn:
        conn.execute("DELETE FROM hadith_links WHERE relation=?", (RELATION,))
        for hid, text, attribution in he:
            words = set(normalize_arabic(text).split())
            rare = [w for w in words if index.idf.get(w, 0) > MIN_IDF]
            total = sum(index.idf[w] for w in rare) or 1.0
            best = None
            for k, _ in index.candidates(words, "j", top=15):
                ew = entries[k][1]
                cov = sum(index.idf[w] for w in rare if w in ew) / total
                if best is None or cov > best[1]:
                    best = (k, cov)
            if not best:
                stats["no_candidate"] += 1
                continue
            k, score = best
            books = attribution_books(attribution)
            agrees = bool(books & codes[k])
            ok = score >= MIN_SCORE and agrees or score >= MIN_SCORE_UNCONFIRMED
            if not ok:
                stats["below_threshold"] += 1
                continue
            note = {"method": METHOD, "computed": True, "score": round(score, 3), "attribution_agrees": agrees}
            conn.execute("""INSERT OR REPLACE INTO hadith_links(hadith_id_a, hadith_id_b, relation, source_id, note)
                            VALUES (?,?,?,?,?)""", (hid, k, RELATION, src[0] if src else None, json.dumps(note)))
            stats["linked"] += 1
            stats["linked_six" if books & SIX else "linked_other"] += 1
    covered = conn.execute(f"SELECT COUNT(DISTINCT hadith_id_b) FROM hadith_links WHERE relation=?", (RELATION,)).fetchone()[0]
    log(f"HadeethEnc ↔ Câmi': {dict(stats)}; HadeethEnc'li Câmi' maddesi: {covered}")
    return conn


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db")
    run(p.parse_args(argv).db)


if __name__ == "__main__":
    main()
