"""OpenITI: el-Humeydî, el-Cem' beyne's-Sahîhayn içe aktarıcı.

Humeydî Buhârî ve Müslim'i tekrarsız birleştirir; her hadisi "müttefekun aleyh", "Buhârî'nin
ferdi" ya da "Müslim'in ferdi" başlıkları altında verir (kategori KAYNAKTAN gelir).
Kaynakta Buhârî/Müslim numarası yoktur: karşılık gelen hadis, kategoride adı geçen kitap(lar)da
metin benzerliğiyle BULUNUR (hesaplanmış eşleşme, skoruyla saklanır).

Kullanım: python -m hadis.importers.openiti_humaydi [--db yol] [--refresh] [--md rapor.md]
"""
import argparse
import collections
import hashlib
import json
import math
import re
from datetime import datetime, timezone

from hadis.db import connect, init_schema
from hadis.importers.openiti_common import body, clean_line, fetch, join, raw_url
from hadis.normalize import normalize_arabic

SOURCE = {"code": "openiti", "name": "OpenITI: a Machine-Readable Corpus of Islamicate Texts",
          "url": "https://github.com/OpenITI", "license": "CC BY-NC-SA 4.0"}
REPO = "0500AH"
COMMIT = "c79a6985c2f9fca4fe062106470509bf7f8d31c9"
# Shamela sürümü: kategori başlıkları (### |) işaretli. PRIMARY (JK) sürümünde başlık yapısı yok.
VERSION_URI = "0488IbnFutuhHumaydi.JamcBaynaSahihayn.Shamela0005567-ara1"
PATH = f"data/0488IbnFutuhHumaydi/0488IbnFutuhHumaydi.JamcBaynaSahihayn/{VERSION_URI}"
COLLECTION = ("jam-sahihayn", "el-Cem' beyne's-Sahîhayn (Humeydî)", "al-Jam' bayna al-Sahihayn (al-Humaydi)",
              "الجمع بين الصحيحين")
CATEGORY_BOOKS = {"both": ("bukhari", "muslim"), "bukhari": ("bukhari",), "muslim": ("muslim",)}
MIN_SCORE = 0.4       # aday hadisin nadir kelimelerinin girdide geçme oranı
MIN_IDF = 3.0
METHOD = "idf-coverage-v1"

NUMBERED = re.compile(r"^(\d+)(?: ms\d+)? *- *$")


def category_of(heading):
    if "المتفق" in heading or "متفق عليه" in heading or "المخرج في الصحيحين" in heading:
        return "both"
    if any(k in heading for k in ("انفرد البخاري", "أفراد البخاري", "دون مسلم")):
        return "bukhari"
    if any(k in heading for k in ("انفرد مسلم", "أفراد مسلم", "دون البخاري")):
        return "muslim"
    return None


def parse(text):
    cat, heading, entries, cur = None, None, [], None
    for raw in body(text).splitlines():
        if raw.startswith("### | "):
            h = raw[6:].strip()
            m = NUMBERED.match(h)
            if m:
                cur = {"number": int(m.group(1)), "category": cat, "heading": heading, "lines": []}
                entries.append(cur)
                continue
            c = category_of(h)
            if c:
                cat = c
            if not h.startswith("[ص"):
                heading = re.sub(r" ?ms\d+ ?", " ", h).strip()
            continue
        if cur is not None:
            line = clean_line(raw)
            if line is not None:
                cur["lines"].append(line)
    for e in entries:
        e["text"] = join(e.pop("lines"))
    return entries


class Matcher:
    """Nadir kelime (idf) kapsaması ile en iyi aday."""

    def __init__(self, docs):
        self.docs = docs  # {book: {number: (hadith_id, set(words))}}
        df, n = collections.Counter(), 0
        for d in docs.values():
            for _, ws in d.values():
                n += 1
                df.update(ws)
        self.idf = {w: math.log(n / (1 + c)) for w, c in df.items()}
        self.inv = {b: collections.defaultdict(list) for b in docs}
        self.weight = {}
        for b, d in docs.items():
            for k, (_, ws) in d.items():
                rare = [w for w in ws if self.idf[w] > MIN_IDF]
                self.weight[(b, k)] = sum(self.idf[w] for w in rare) or 1.0
                for w in rare:
                    self.inv[b][w].append(k)

    def best(self, text, book, top=2):
        ws = set(normalize_arabic(text).split())
        sc = collections.Counter()
        for w in ws:
            if self.idf.get(w, 0) > MIN_IDF:
                for k in self.inv[book].get(w, ()):
                    sc[k] += self.idf[w]
        cands = [(k, v / self.weight[(book, k)]) for k, v in sc.most_common(40)]
        cands.sort(key=lambda x: -x[1])
        return cands[:top]


def load_docs(conn, books):
    out = {}
    for b in books:
        out[b] = {r[0]: (r[1], set((r[2] or "").split())) for r in conn.execute(
            """SELECT n.value, n.hadith_id, t.text_normalized FROM hadith_numbers n
               JOIN collections c ON c.id = n.collection_id
               JOIN hadith_texts t ON t.hadith_id = n.hadith_id AND t.kind = 'original' AND t.language = 'ar'
               WHERE c.slug = ? AND n.scheme = 'fawaz.hadithnumber'""", (b,))}
    return out


def run(db_path=None, refresh=False, log=print):
    raw, _ = fetch(REPO, COMMIT, PATH, refresh)
    entries = parse(raw.decode("utf-8"))
    conn = connect(db_path)
    init_schema(conn)
    matcher = Matcher(load_docs(conn, ("bukhari", "muslim")))
    with conn:
        conn.execute("""INSERT INTO sources(code, name, url, license) VALUES (:code,:name,:url,:license)
                        ON CONFLICT(code) DO UPDATE SET name=excluded.name, url=excluded.url, license=excluded.license""",
                     SOURCE)
        src = conn.execute("SELECT id FROM sources WHERE code='openiti'").fetchone()[0]
        slug, tr, en, ar = COLLECTION
        conn.execute("""INSERT INTO collections(slug, name_tr, name_en, name_ar, kind) VALUES (?,?,?,?, 'abridgement')
                        ON CONFLICT(slug) DO UPDATE SET name_tr=excluded.name_tr, name_en=excluded.name_en,
                          name_ar=excluded.name_ar, kind=excluded.kind""", (slug, tr, en, ar))
        coll = conn.execute("SELECT id FROM collections WHERE slug=?", (slug,)).fetchone()[0]
        meta = {"repo": f"OpenITI/{REPO}", "commit": COMMIT, "path": PATH,
                "note": "mARkdown işaretleri kaldırıldı; metin değiştirilmedi. Buhârî/Müslim karşılıkları "
                        f"hesaplanmıştır ({METHOD}, eşik {MIN_SCORE})."}
        conn.execute(
            """INSERT INTO editions(source_id, code, collection_id, language, kind, author, version, url,
                                    content_sha256, fetched_at, metadata_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(source_id, code) DO UPDATE SET collection_id=excluded.collection_id, version=excluded.version,
                 url=excluded.url, content_sha256=excluded.content_sha256, fetched_at=excluded.fetched_at,
                 metadata_json=excluded.metadata_json, author=excluded.author""",
            (src, VERSION_URI, coll, "ar", "original", "el-Humeydî (ö. 488)", COMMIT, raw_url(REPO, COMMIT, PATH),
             hashlib.sha256(raw).hexdigest(), datetime.now(timezone.utc).isoformat(timespec="seconds"),
             json.dumps(meta, ensure_ascii=False)))
        ed = conn.execute("SELECT id FROM editions WHERE source_id=? AND code=?", (src, VERSION_URI)).fetchone()[0]
        conn.execute("DELETE FROM import_issues WHERE edition_id=?", (ed,))
        conn.execute("DELETE FROM hadith_links WHERE relation IN ('humaydi_bukhari', 'humaydi_muslim')")
        existing = {r[0]: r[1] for r in conn.execute(
            "SELECT value, hadith_id FROM hadith_numbers WHERE collection_id=? AND scheme='openiti.humaydi'", (coll,))}

        def issue(num, kind, detail=None):
            conn.execute("INSERT INTO import_issues(edition_id, number, issue, detail) VALUES (?,?,?,?)",
                         (ed, num, kind, detail))

        seen, counts = set(), collections.Counter()
        for i, e in enumerate(entries):
            value = str(e["number"])
            k = 2
            while value in seen:
                value = f"{e['number']}#{k}"
                k += 1
            if value != str(e["number"]):
                issue(value, "duplicate_number", "madde numarası kaynakta tekrar ediyor")
            seen.add(value)
            attrs = {"category": e["category"], "heading": e["heading"]}
            hid = existing.get(value)
            if hid is None:
                hid = conn.execute("INSERT INTO hadiths(collection_id, sort_key, attributes_json) VALUES (?,?,?)",
                                   (coll, float(i + 1), json.dumps(attrs, ensure_ascii=False))).lastrowid
            else:
                conn.execute("UPDATE hadiths SET sort_key=?, attributes_json=? WHERE id=?",
                             (float(i + 1), json.dumps(attrs, ensure_ascii=False), hid))
            conn.execute("DELETE FROM hadith_numbers WHERE hadith_id=?", (hid,))
            conn.execute("INSERT INTO hadith_numbers(hadith_id, scheme, value, source_id, collection_id) VALUES (?,?,?,?,?)",
                         (hid, "openiti.humaydi", value, src, coll))
            conn.execute("""INSERT INTO hadith_texts(hadith_id, edition_id, language, kind, text, text_normalized)
                            VALUES (?,?,?,?,?,?) ON CONFLICT(hadith_id, edition_id) DO UPDATE SET
                            text=excluded.text, text_normalized=excluded.text_normalized""",
                         (hid, ed, "ar", "original", e["text"], normalize_arabic(e["text"])))
            if e["category"] is None:
                issue(value, "no_category", "kategori başlığı bulunamadı")
                continue
            for book in CATEGORY_BOOKS[e["category"]]:
                cands = matcher.best(e["text"], book)
                if not cands or cands[0][1] < MIN_SCORE:
                    issue(value, f"unmatched_{book}", f"en iyi skor {cands[0][1]:.2f}" if cands else "aday yok")
                    counts[f"unmatched_{book}"] += 1
                    continue
                num, score = cands[0]
                note = {"method": METHOD, "computed": True, "ref": num, "score": round(score, 3),
                        "second": [cands[1][0], round(cands[1][1], 3)] if len(cands) > 1 else None,
                        "category": e["category"]}
                conn.execute("""INSERT OR REPLACE INTO hadith_links(hadith_id_a, hadith_id_b, relation, source_id, note)
                                VALUES (?,?,?,?,?)""",
                             (hid, matcher.docs[book][num][0], f"humaydi_{book}", src, json.dumps(note)))
                counts[f"matched_{book}"] += 1
        for value, hid in existing.items():
            if value not in seen:
                conn.execute("DELETE FROM hadiths WHERE id=?", (hid,))
        conn.execute("INSERT INTO texts_fts(texts_fts) VALUES ('rebuild')")
    cats = collections.Counter(e["category"] for e in entries)
    log(f"Humeydî: {len(entries)} madde, kategoriler {dict(cats)}, eşleşme {dict(counts)}")
    return conn, entries


def report(conn, md_path=None):
    ed = conn.execute("SELECT id FROM editions WHERE code=?", (VERSION_URI,)).fetchone()[0]
    rows = conn.execute("SELECT issue, COUNT(*) FROM import_issues WHERE edition_id=? GROUP BY 1", (ed,)).fetchall()
    links = conn.execute("""SELECT relation, COUNT(*), ROUND(AVG(json_extract(note,'$.score')),2) FROM hadith_links
                            WHERE relation LIKE 'humaydi_%' GROUP BY 1""").fetchall()
    print("Bağlantılar:", [tuple(r) for r in links])
    print("Sorunlar:", dict(rows))
    if md_path:
        lines = ["# el-Cem' beyne's-Sahîhayn (Humeydî) içe aktarma raporu", "",
                 f"Kaynak: OpenITI `{VERSION_URI}` (commit `{COMMIT}`), lisans {SOURCE['license']}", "",
                 "- Kategori (müttefekun aleyh / Buhârî ferdi / Müslim ferdi) kaynaktan gelir.",
                 f"- Buhârî/Müslim karşılığı HESAPLANMIŞTIR ({METHOD}): adayın nadir kelimelerinin Humeydî "
                 f"metninde geçme oranı; eşik {MIN_SCORE}.", "",
                 f"- Bağlantılar (ilişki, adet, ortalama skor): {[tuple(r) for r in links]}",
                 f"- Sorunlar: {dict(rows)}", ""]
        for issue, _ in rows:
            items = conn.execute("SELECT number, detail FROM import_issues WHERE edition_id=? AND issue=?",
                                 (ed, issue)).fetchall()
            lines.append(f"## {issue} ({len(items)})")
            lines += [f"- {n}" + (f": {d}" if d else "") for n, d in items]
            lines.append("")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db")
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--md")
    a = p.parse_args(argv)
    conn, _ = run(a.db, a.refresh)
    report(conn, a.md)


if __name__ == "__main__":
    main()
