"""OpenITI: İbnü'l-Esîr, Câmiu'l-Usûl li-Ehâdîsi'r-Resûl içe aktarıcı (konu konu okuma).

- Konu ağacı (harf > kitap > bâb > fasıl > alt başlık) ve maddeler KAYNAKTAN gelir.
- Her maddenin başındaki (خ م د ت س ط) kodları kaynaktandır. Kodsuz / boş kodlu maddeler
  Rezîn ilavesi olarak işaretlenir.
- Kelime açıklamaları ([شرح الغريب]) alınmaz (şerh).
- Türkçe metin için her madde, kodlarındaki kitaplarda metin benzerliğiyle eşleştirilir
  (HESAPLANMIŞ; skor ve yöntemle saklanır).
- İbn Mâce ilavesi: hiçbir maddeyle eşleşmeyen İbn Mâce hadisleri (HESAPLANMIŞ).
- Başlıkların Türkçesi hadis/data/jamiusul_basliklar.json'dan (proje çevirisi).

Kullanım: python -m hadis.importers.openiti_jamiusul [--db yol] [--refresh] [--md rapor.md]
"""
import argparse
import collections
import hashlib
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

from hadis.db import connect, init_schema
from hadis.importers.openiti_common import body, clean_line, fetch, join, raw_url
from hadis.normalize import normalize_arabic

SOURCE = {"code": "openiti", "name": "OpenITI: a Machine-Readable Corpus of Islamicate Texts",
          "url": "https://github.com/OpenITI", "license": "CC BY-NC-SA 4.0"}
REPO = "0625AH"
COMMIT = "b342ddefaa277e3b0e21c1f4cb82be8733d65cf1"
# Shamela sürümü: madde numaraları ve başlık hiyerarşisi işaretli (PRIMARY JK sürümünde madde başlıkları yok).
VERSION_URI = "0606IbnAthirMajdDin.JamicUsul.Shamela0025800-ara1"
PATH = f"data/0606IbnAthirMajdDin/0606IbnAthirMajdDin.JamicUsul/{VERSION_URI}"
COLLECTION = ("jamiusul", "Câmiu'l-Usûl (İbnü'l-Esîr)", "Jami' al-Usul (Ibn al-Athir)", "جامع الأصول في أحاديث الرسول")
TITLES = Path(__file__).resolve().parent.parent / "data" / "jamiusul_basliklar.json"

CODE_BOOKS = {"خ": "bukhari", "م": "muslim", "د": "abudawud", "ت": "tirmidhi", "س": "nasai", "ط": "malik"}
LEVELS = {"حرف": 1, "الكتاب": 2, "كتاب": 2, "الباب": 3, "الفصل": 4, "القسم": 4, "[القسم]": 4, "سورة": 4}
LEVEL_NAMES = {1: "harf", 2: "kitap", 3: "bab", 4: "fasil", 5: "alt"}
NUMBERED = re.compile(r"^(\d+)(?: ms\d+)? *-")
FRAGMENT = re.compile(r"^(\.{3,}|\[\]|-\[.*|\[ص:.*\])$")
CODES = re.compile(r"\(([خمدتسط ]*)\)")
ORDINALS = ("الأول|الثاني|الثالث|الرابع|الخامس|السادس|السابع|الثامن|التاسع|العاشر|"
            "الحادي عشر|الثاني عشر|الثالث عشر|الرابع عشر|الخامس عشر")
# Kaynakta bazı başlıklar ### yerine düz paragraf (#) olarak işaretli
PLAIN_HEADING = re.compile(rf"^# ((?:الكتاب|الباب|الفصل|الفرع) (?:{ORDINALS})(?:[ :]|$).*|حرف [^\s،]+،\s*وفيه.*)$")
HEADING_TAIL = re.compile(r"[،,]?\s*وفيه\s.*$")

METHOD = "idf-two-way-matn-v2"
MIN_SCORE = 0.4          # madde -> altı kitap
IBNMAJAH_MIN_COVER = 0.4  # İbn Mâce hadisi -> Câmi' maddesi (altı: ilave)
FALLBACK_MIN_SCORE = 0.5  # Türkçesi olmayan maddeler için kodlu olmayan kitaplarda (İbn Mâce dahil) yedek arama
MIN_IDF = 3.0
TRANSMISSION = {"حدثنا", "اخبرنا", "حدثني", "اخبرني", "انبانا", "عن", "سمعت", "حدثه", "اخبره", "ان"}
VARIANT_SPLIT = re.compile(r"وفي رواية|وفي أخرى|وفي اخرى|أخرجه|اخرجه")


def parse(text):
    """Maddeler: number, path [(level, heading)], text, codes (None: bulunamadı, []: boş)"""
    entries, path, cur, skip = [], {}, None, False
    for raw in body(text).splitlines():
        plain = PLAIN_HEADING.match(raw)
        if raw.startswith("### |") or plain:
            h = plain.group(1).strip() if plain else raw[5:].strip()
            m = NUMBERED.match(h)
            if m:
                cur = {"number": int(m.group(1)), "path": sorted(path.items()), "lines": []}
                entries.append(cur)
                skip = False
                continue
            if FRAGMENT.match(h):
                if cur is not None and not skip and h.startswith("-["):
                    cur["lines"].append(h.lstrip("-").rstrip("-").strip())
                continue
            if h.startswith("[شرح"):
                skip = True
                continue
            word = h.split()[0] if h.split() else ""
            lv = LEVELS.get(word, 5)
            path = {k: v for k, v in path.items() if k < lv}
            name = HEADING_TAIL.sub("", re.sub(r" ?ms\d+ ?", " ", h)).strip(" ،,")
            if not name:  # yalnızca "وفيه ... باب" satırı: başlık değil
                continue
            path[lv] = name
            cur, skip = None, False
            continue
        if cur is not None and not skip:
            line = clean_line(raw)
            if line:
                cur["lines"].append(line)
    # Kitabın sonundaki ekler (fihrist, isim listeleri) numaralamayı 1'den yeniden başlatır: hadis değil, alınmaz.
    cut, top = len(entries), 0
    for i, e in enumerate(entries):
        if e["number"] < top - 1000:
            cut = i
            break
        top = max(top, e["number"])
    appendix = len(entries) - cut
    entries = entries[:cut]
    for e in entries:
        e["text"] = join(e.pop("lines"))
        m = CODES.search(e["text"][:80])
        e["codes"] = m.group(1).split() if m else None
    parse.appendix_excluded = appendix
    return entries


# Musannifin hadisten sonraki açıklaması (Tirmizî, Ebû Dâvûd, Nesâî): eşleştirmede kullanılmaz
AUTHOR_NOTES = re.compile(r"قال ابو عيسي|قال ابو داود|قال ابو عبد الرحمن")
ISNAD_MAX = 40  # Peygamber anılmıyorsa senet en fazla bu kadar kelime sayılır


def matn_words(words):
    """Senedi kabaca ayıklar: Peygamber'in anıldığı ilk yerden (yoksa ilk ISNAD_MAX kelimeden) önceki
    son nakil kelimesinden sonrası. Musannif açıklaması atılır."""
    text = " ".join(words)
    m = AUTHOR_NOTES.search(text)
    if m and m.start() > len(text) * 0.3:
        words = text[:m.start()].split()
    stop = next((i for i, w in enumerate(words) if w in ("رسول", "النبي", "نبي")), min(len(words), ISNAD_MAX))
    last = -1
    for i, w in enumerate(words[:stop]):
        if w in TRANSMISSION:
            last = i
    return words[last + 1:]


class Index:
    def __init__(self, docs, min_idf):
        self.docs, self.min_idf = docs, min_idf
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
                rare = [w for w in ws if self.idf[w] > min_idf]
                self.weight[(b, k)] = sum(self.idf[w] for w in rare) or 1.0
                for w in rare:
                    self.inv[b][w].append(k)

    def candidates(self, words, book, top=10):
        sc = collections.Counter()
        for w in words:
            if self.idf.get(w, 0) > self.min_idf:
                for k in self.inv[book].get(w, ()):
                    sc[k] += self.idf[w]
        return [(k, v / self.weight[(book, k)]) for k, v in sc.most_common(top)]


def best_match(index, text, book):
    """İki yönlü skor: sqrt(aday kapsaması * ana rivayet kapsaması)."""
    words = set(normalize_arabic(text).split())
    main = [w for w in set(normalize_arabic(VARIANT_SPLIT.split(text)[0]).split())
            if index.idf.get(w, 0) > MIN_IDF]
    mtot = sum(index.idf[w] for w in main) or 1.0
    best = None
    for k, cov in index.candidates(words, book):
        cw = index.docs[book][k][1]
        rev = sum(index.idf[w] for w in main if w in cw) / mtot
        score = math.sqrt(cov * rev)
        if best is None or score > best[1]:
            best = (k, score, cov, rev)
    return best


def load_docs(conn, books):
    out = {}
    for b in books:
        out[b] = {r[0]: (r[1], set(matn_words((r[2] or "").split()))) for r in conn.execute(
            """SELECT n.value, n.hadith_id, t.text_normalized FROM hadith_numbers n
               JOIN collections c ON c.id = n.collection_id
               JOIN hadith_texts t ON t.hadith_id = n.hadith_id AND t.kind = 'original' AND t.language = 'ar'
               WHERE c.slug = ? AND n.scheme = 'fawaz.hadithnumber'""", (b,))}
    return out


def load_titles():
    if TITLES.exists():
        return json.loads(TITLES.read_text(encoding="utf-8"))
    return {}


def run(db_path=None, refresh=False, log=print):
    raw, _ = fetch(REPO, COMMIT, PATH, refresh)
    entries = parse(raw.decode("utf-8"))
    titles = load_titles()
    conn = connect(db_path)
    init_schema(conn)
    index = Index(load_docs(conn, list(CODE_BOOKS.values()) + ["ibnmajah"]), MIN_IDF)
    has_tr = {r[0] for r in conn.execute("SELECT hadith_id FROM hadith_texts WHERE language = 'tr'")}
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
                "note": "mARkdown işaretleri ve garîb açıklamaları alınmadı; madde metni değiştirilmedi. "
                        f"Altı kitap karşılıkları hesaplanmıştır ({METHOD}, eşik {MIN_SCORE})."}
        conn.execute(
            """INSERT INTO editions(source_id, code, collection_id, language, kind, author, version, url,
                                    content_sha256, fetched_at, metadata_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(source_id, code) DO UPDATE SET collection_id=excluded.collection_id, version=excluded.version,
                 url=excluded.url, content_sha256=excluded.content_sha256, fetched_at=excluded.fetched_at,
                 metadata_json=excluded.metadata_json, author=excluded.author""",
            (src, VERSION_URI, coll, "ar", "original", "İbnü'l-Esîr (ö. 606)", COMMIT, raw_url(REPO, COMMIT, PATH),
             hashlib.sha256(raw).hexdigest(), datetime.now(timezone.utc).isoformat(timespec="seconds"),
             json.dumps(meta, ensure_ascii=False)))
        ed = conn.execute("SELECT id FROM editions WHERE source_id=? AND code=?", (src, VERSION_URI)).fetchone()[0]
        conn.execute("DELETE FROM import_issues WHERE edition_id=?", (ed,))
        conn.execute("DELETE FROM hadith_links WHERE relation LIKE 'jamiusul_%' OR relation = 'ibnmajah_in_jamiusul'")
        # bölümleri yeniden kur (hadisler sonra bağlanır)
        conn.execute("UPDATE hadiths SET section_id=NULL WHERE collection_id=?", (coll,))
        conn.execute("DELETE FROM sections WHERE collection_id=?", (coll,))
        existing = {r[0]: r[1] for r in conn.execute(
            "SELECT value, hadith_id FROM hadith_numbers WHERE collection_id=? AND scheme='openiti.jamiusul'", (coll,))}

        def issue(num, kind, detail=None):
            conn.execute("INSERT INTO import_issues(edition_id, number, issue, detail) VALUES (?,?,?,?)",
                         (ed, num, kind, detail))

        section_ids = {}

        def section_for(path):
            parent = None
            for depth in range(1, len(path) + 1):
                key = tuple(path[:depth])
                if key not in section_ids:
                    lv, name = path[depth - 1]
                    num = str(len(section_ids) + 1)
                    name_tr = titles.get(name)
                    sid = conn.execute(
                        """INSERT INTO sections(collection_id, source_id, number, sort_key, name_ar, name_tr,
                                                name_tr_source, parent_id, level) VALUES (?,?,?,?,?,?,?,?,?)""",
                        (coll, src, num, float(num), name, name_tr, "proje çevirisi" if name_tr else None,
                         parent, lv)).lastrowid
                    section_ids[key] = sid
                parent = section_ids[key]
            return parent

        if getattr(parse, "appendix_excluded", 0):
            issue(None, "appendix_excluded", f"kitap sonu ekleri (fihrist, isimler): {parse.appendix_excluded} madde alınmadı")
        seen, stats = set(), collections.Counter()
        for i, e in enumerate(entries):
            value, k = str(e["number"]), 2
            while value in seen:
                value = f"{e['number']}#{k}"
                k += 1
            if value != str(e["number"]):
                issue(value, "duplicate_number", "madde numarası kaynakta tekrar ediyor")
            seen.add(value)
            sid = section_for(e["path"]) if e["path"] else None
            codes = e["codes"]
            books = [CODE_BOOKS[c] for c in (codes or []) if c in CODE_BOOKS]
            attrs = {"codes": codes, "books": books, "razin": not books}
            if codes is None:
                issue(value, "no_codes", "kitap kodu bulunamadı (Rezîn ilavesi olarak işaretlendi)")
            hid = existing.get(value)
            if hid is None:
                hid = conn.execute("INSERT INTO hadiths(collection_id, section_id, sort_key, attributes_json) VALUES (?,?,?,?)",
                                   (coll, sid, float(i + 1), json.dumps(attrs, ensure_ascii=False))).lastrowid
            else:
                conn.execute("UPDATE hadiths SET section_id=?, sort_key=?, attributes_json=? WHERE id=?",
                             (sid, float(i + 1), json.dumps(attrs, ensure_ascii=False), hid))
            conn.execute("DELETE FROM hadith_numbers WHERE hadith_id=?", (hid,))
            conn.execute("INSERT INTO hadith_numbers(hadith_id, scheme, value, source_id, collection_id) VALUES (?,?,?,?,?)",
                         (hid, "openiti.jamiusul", value, src, coll))
            conn.execute("""INSERT INTO hadith_texts(hadith_id, edition_id, language, kind, text, text_normalized)
                            VALUES (?,?,?,?,?,?) ON CONFLICT(hadith_id, edition_id) DO UPDATE SET
                            text=excluded.text, text_normalized=excluded.text_normalized""",
                         (hid, ed, "ar", "original", e["text"], normalize_arabic(e["text"])))
            matched, matched_refs = False, []
            for book in books:
                m = best_match(index, e["text"], book)
                if not m or m[1] < MIN_SCORE:
                    stats[f"unmatched_{book}"] += 1
                    continue
                num, score, cov, rev = m
                note = {"method": METHOD, "computed": True, "ref": num, "score": round(score, 3),
                        "cov": round(cov, 3), "rev": round(rev, 3)}
                conn.execute("""INSERT OR REPLACE INTO hadith_links(hadith_id_a, hadith_id_b, relation, source_id, note)
                                VALUES (?,?,?,?,?)""", (hid, index.docs[book][num][0], f"jamiusul_{book}", src,
                                                        json.dumps(note)))
                stats[f"matched_{book}"] += 1
                matched_refs.append((book, num))
                matched = True
            turkish = any(index.docs[b][n][0] in has_tr for b, n in matched_refs)
            if not turkish:
                # Yedek: kodlu kitaplarda Türkçeli karşılık yoksa diğer kitaplarda (daha yüksek eşikle)
                best = None
                for book in list(CODE_BOOKS.values()) + ["ibnmajah"]:
                    if any(b == book for b, _ in matched_refs):
                        continue
                    m = best_match(index, e["text"], book)
                    if m and m[1] >= FALLBACK_MIN_SCORE and index.docs[book][m[0]][0] in has_tr:
                        if best is None or m[1] > best[1][1]:
                            best = (book, m)
                if best:
                    book, (num, score, cov, rev) = best
                    note = {"method": METHOD, "computed": True, "ref": num, "score": round(score, 3),
                            "cov": round(cov, 3), "rev": round(rev, 3), "outside_codes": book not in books}
                    conn.execute("""INSERT OR REPLACE INTO hadith_links(hadith_id_a, hadith_id_b, relation, source_id, note)
                                    VALUES (?,?,?,?,?)""", (hid, index.docs[book][num][0], f"jamiusul_{book}", src,
                                                            json.dumps(note)))
                    stats["fallback_matched"] += 1
                    matched = True
            if books and not matched:
                issue(value, "no_match", "kodlu kitaplarda eşleşme bulunamadı (Türkçe metin yok)")
            stats["entries_matched" if matched else "entries_unmatched"] += 1
        for value, hid in existing.items():
            if value not in seen:
                conn.execute("DELETE FROM hadiths WHERE id=?", (hid,))

        conn.execute("""INSERT OR IGNORE INTO section_members(section_id, hadith_id)
                        SELECT section_id, id FROM hadiths WHERE collection_id=? AND section_id IS NOT NULL""", (coll,))

        # İbn Mâce ilavesi: hiçbir maddeyle örtüşmeyen İbn Mâce hadisleri
        ent_words = {e_value: set(normalize_arabic(t).split()) for e_value, t in conn.execute(
            """SELECT n.hadith_id, t.text FROM hadith_numbers n JOIN hadith_texts t ON t.hadith_id = n.hadith_id
               WHERE n.scheme = 'openiti.jamiusul'""")}
        jidx = Index({"j": {k: (k, ws) for k, ws in ent_words.items()}}, 2.5)
        ibn = load_docs(conn, ["ibnmajah"])["ibnmajah"]
        zawaid = 0
        for num, (im_hid, ws) in ibn.items():
            rare = [w for w in ws if jidx.idf.get(w, 0) > 2.5]
            tot = sum(jidx.idf[w] for w in rare) or 1.0
            sc = collections.Counter()
            for w in rare:
                for k in jidx.inv["j"].get(w, ()):
                    sc[k] += jidx.idf[w]
            best = sc.most_common(1)[0] if sc else None
            cover = best[1] / tot if best else 0.0
            if best and cover >= IBNMAJAH_MIN_COVER:
                conn.execute("""INSERT OR REPLACE INTO hadith_links(hadith_id_a, hadith_id_b, relation, source_id, note)
                                VALUES (?,?,?,?,?)""",
                             (im_hid, best[0], "ibnmajah_in_jamiusul", src,
                              json.dumps({"method": "idf-cover-v1", "computed": True, "cover": round(cover, 3)})))
            else:
                zawaid += 1
        stats["ibnmajah_zawaid"] = zawaid
        conn.execute("INSERT INTO texts_fts(texts_fts) VALUES ('rebuild')")
    log(f"Câmiu'l-Usûl: {len(entries)} madde, {len(section_ids)} başlık, {dict(stats)}")
    return conn, entries


def report(conn, md_path=None):
    ed = conn.execute("SELECT id FROM editions WHERE code=?", (VERSION_URI,)).fetchone()[0]
    rows = conn.execute("SELECT issue, COUNT(*) FROM import_issues WHERE edition_id=? GROUP BY 1", (ed,)).fetchall()
    links = conn.execute("""SELECT relation, COUNT(*), ROUND(AVG(json_extract(note,'$.score')),2) FROM hadith_links
                            WHERE relation LIKE 'jamiusul_%' GROUP BY 1""").fetchall()
    zaw = conn.execute("""SELECT COUNT(*) FROM hadiths h JOIN collections c ON c.id=h.collection_id WHERE c.slug='ibnmajah'
                          AND NOT EXISTS (SELECT 1 FROM hadith_links l WHERE l.hadith_id_a=h.id
                                          AND l.relation='ibnmajah_in_jamiusul')""").fetchone()[0]
    untranslated = conn.execute("""SELECT s.level, COUNT(*), SUM(s.name_tr IS NOT NULL) FROM sections s
                                   JOIN collections c ON c.id=s.collection_id WHERE c.slug='jamiusul' GROUP BY 1""").fetchall()
    print("Bağlantılar:", [tuple(r) for r in links])
    print("Sorunlar:", dict(rows), "İbn Mâce ilavesi:", zaw)
    print("Başlıklar (seviye, adet, çevrilen):", [tuple(r) for r in untranslated])
    if md_path:
        lines = ["# Câmiu'l-Usûl içe aktarma raporu", "",
                 f"Kaynak: OpenITI `{VERSION_URI}` (commit `{COMMIT}`), lisans {SOURCE['license']}", "",
                 "- Konu ağacı, madde metni ve kitap kodları kaynaktan gelir. Garîb açıklamaları alınmadı.",
                 f"- Altı kitap karşılıkları HESAPLANMIŞTIR ({METHOD}, eşik {MIN_SCORE}).",
                 f"- İbn Mâce ilavesi HESAPLANMIŞTIR: Câmi' maddelerinde kapsama < {IBNMAJAH_MIN_COVER}.",
                 "- Başlıkların Türkçesi proje çevirisidir (hadis/data/jamiusul_basliklar.json).", "",
                 f"- Bağlantılar (ilişki, adet, ortalama skor): {[tuple(r) for r in links]}",
                 f"- İbn Mâce ilavesi: {zaw} hadis",
                 f"- Başlıklar (seviye, adet, çevrilen): {[tuple(r) for r in untranslated]}",
                 f"- Sorunlar: {dict(rows)}", ""]
        for issue, _ in rows:
            items = conn.execute("SELECT number FROM import_issues WHERE edition_id=? AND issue=?", (ed, issue)).fetchall()
            lines.append(f"## {issue} ({len(items)})")
            lines.append(", ".join(str(r[0]) for r in items))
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
