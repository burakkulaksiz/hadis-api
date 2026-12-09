"""fawazahmed0/hadith-api içe aktarıcı. Tekrar çalıştırılabilir (idempotent).

Kullanım: python -m hadis.importers.fawaz [--db yol] [--refresh] [--books bukhari,muslim]
"""
import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from hadis.db import ROOT, connect, init_schema
from hadis.normalize import grade_category, normalize

SOURCE = {
    "code": "fawazahmed0",
    "name": "fawazahmed0/hadith-api",
    "url": "https://github.com/fawazahmed0/hadith-api",
    "license": "Unlicense",
}
API_VERSION = "1"
BASE = f"https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@{API_VERSION}"
RAW_DIR = ROOT / "data" / "raw" / "fawazahmed0" / API_VERSION

# Faz 1 kitapları. Türkçe adlar proje tanımından (CLAUDE.md).
BOOKS = {
    "bukhari": "Sahîh-i Buhârî",
    "muslim": "Sahîh-i Müslim",
    "abudawud": "Sünen-i Ebû Dâvûd",
    "tirmidhi": "Sünen-i Tirmizî",
    "nasai": "Sünen-i Nesâî",
    "ibnmajah": "Sünen-i İbn Mâce",
    "malik": "Muvatta (İmam Mâlik)",
    "nawawi": "Nevevî'nin Kırk Hadisi",
}


# Koleksiyon düzeyinde kabul. Kaynak veri değil, proje kararıdır (kullanıcı, 2026-12-08):
# "Buhârî ve Müslim içindeki tüm hadisler sahih kabul edilmeli."
COLLECTION_GRADES = {
    "bukhari": ("sahih", "Proje kararı: Sahîhayn'daki tüm hadisler sahih kabul edilir (kaynakta derece yok)."),
    "muslim": ("sahih", "Proje kararı: Sahîhayn'daki tüm hadisler sahih kabul edilir (kaynakta derece yok)."),
}


def edition_specs(book):
    """(baskı kodu, dil, tür). İlk baskı dereceler ve bölümler için esas alınır."""
    return [
        (f"ara-{book}", "ar", "original"),
        (f"ara-{book}1", "ar", "original_plain"),
        (f"tur-{book}", "tr", "translation"),
    ]


# ---------- indirme ----------

def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "hadis-api-importer"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def fetch(endpoint, refresh=False):
    """endpoint: 'editions' veya 'editions/tur-bukhari'. (bytes, url) döner.

    README'deki öneri: .min.json başarısız olursa .json dene (ya da tersi).
    """
    cache = RAW_DIR / f"{endpoint}.json"
    if cache.exists() and not refresh:
        return cache.read_bytes(), f"{BASE}/{endpoint}.min.json"
    errors = []
    for suffix in (".min.json", ".json"):
        url = f"{BASE}/{endpoint}{suffix}"
        try:
            data = _get(url)
            json.loads(data)  # geçerli JSON mu
        except (urllib.error.URLError, ValueError, TimeoutError) as e:
            errors.append(f"{url}: {e}")
            continue
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(data)
        return data, url
    raise RuntimeError("İndirilemedi:\n  " + "\n  ".join(errors))


def num_str(n):
    f = float(n)
    return str(int(f)) if f.is_integer() else repr(f)


# ---------- yardımcılar ----------

def upsert_source(conn):
    conn.execute(
        """INSERT INTO sources(code, name, url, license) VALUES (:code, :name, :url, :license)
           ON CONFLICT(code) DO UPDATE SET name=excluded.name, url=excluded.url, license=excluded.license""",
        SOURCE,
    )
    return conn.execute("SELECT id FROM sources WHERE code=?", (SOURCE["code"],)).fetchone()[0]


def upsert_collection(conn, slug, name_tr, name_en):
    cg, basis = COLLECTION_GRADES.get(slug, (None, None))
    conn.execute(
        """INSERT INTO collections(slug, name_tr, name_en, collection_grade, collection_grade_basis)
           VALUES (?,?,?,?,?)
           ON CONFLICT(slug) DO UPDATE SET name_tr=excluded.name_tr, name_en=excluded.name_en,
             collection_grade=excluded.collection_grade, collection_grade_basis=excluded.collection_grade_basis""",
        (slug, name_tr, name_en, cg, basis),
    )
    return conn.execute("SELECT id FROM collections WHERE slug=?", (slug,)).fetchone()[0]


def upsert_edition(conn, source_id, coll_id, code, lang, kind, meta, url, sha):
    conn.execute(
        """INSERT INTO editions(source_id, code, collection_id, language, kind, author, version,
                                url, content_sha256, fetched_at, metadata_json)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(source_id, code) DO UPDATE SET
             collection_id=excluded.collection_id, language=excluded.language, kind=excluded.kind,
             author=excluded.author, version=excluded.version, url=excluded.url,
             content_sha256=excluded.content_sha256, fetched_at=excluded.fetched_at,
             metadata_json=excluded.metadata_json""",
        (source_id, code, coll_id, lang, kind, meta.get("author"), API_VERSION, url, sha,
         datetime.now(timezone.utc).isoformat(timespec="seconds"),
         json.dumps(meta, ensure_ascii=False)),
    )
    return conn.execute("SELECT id FROM editions WHERE source_id=? AND code=?", (source_id, code)).fetchone()[0]


def issue(conn, edition_id, number, kind, detail=None):
    conn.execute(
        "INSERT INTO import_issues(edition_id, number, issue, detail) VALUES (?,?,?,?)",
        (edition_id, number, kind, detail),
    )


def scholar_id(conn, name, cache):
    if name not in cache:
        conn.execute("INSERT OR IGNORE INTO scholars(name) VALUES (?)", (name,))
        cache[name] = conn.execute("SELECT id FROM scholars WHERE name=?", (name,)).fetchone()[0]
    return cache[name]


# ---------- kitap içe aktarma ----------

def import_book(conn, source_id, book, ed_meta, refresh=False, log=print):
    specs = edition_specs(book)
    coll_id = upsert_collection(conn, book, BOOKS[book], ed_meta["name"])
    meta_by_code = {c["name"]: c for c in ed_meta["collection"]}

    files, ed_ids = {}, {}
    for code, lang, kind in specs:
        if code not in meta_by_code:
            raise RuntimeError(f"{code} editions.json'da yok")
        raw, url = fetch(f"editions/{code}", refresh)
        files[code] = json.loads(raw)
        ed_ids[code] = upsert_edition(conn, source_id, coll_id, code, lang, kind,
                                      meta_by_code[code], url, hashlib.sha256(raw).hexdigest())
        conn.execute("DELETE FROM import_issues WHERE edition_id=?", (ed_ids[code],))

    primary = specs[0][0]
    pmeta = files[primary]["metadata"]

    # Bölümler
    for code, _, _ in specs[1:]:
        if files[code]["metadata"].get("sections") != pmeta.get("sections"):
            issue(conn, ed_ids[code], None, "section_mismatch", f"bölümler {primary} ile farklı")
    section_ranges = []
    for number, name in pmeta.get("sections", {}).items():
        det = pmeta.get("section_details", {}).get(number, {})
        first, last = det.get("hadithnumber_first"), det.get("hadithnumber_last")
        conn.execute(
            """INSERT INTO sections(collection_id, source_id, number, sort_key, name_en,
                                    first_number, last_number, details_json)
               VALUES (?,?,?,?,?,?,?,?)
               ON CONFLICT(collection_id, source_id, number) DO UPDATE SET
                 sort_key=excluded.sort_key, name_en=excluded.name_en, first_number=excluded.first_number,
                 last_number=excluded.last_number, details_json=excluded.details_json""",
            (coll_id, source_id, number, float(number), name or None, first, last,
             json.dumps(det, ensure_ascii=False)),
        )
        sid = conn.execute(
            "SELECT id FROM sections WHERE collection_id=? AND source_id=? AND number=?",
            (coll_id, source_id, number),
        ).fetchone()[0]
        if first is not None and last is not None and not (first == 0 and last == 0):
            section_ranges.append((float(first), float(last), sid))

    def find_section(n):
        for first, last, sid in section_ranges:
            if first <= n <= last:
                return sid
        return None

    # Hadisler (numara anahtarı: fawaz.hadithnumber)
    existing = {
        r["value"]: r["hadith_id"]
        for r in conn.execute(
            "SELECT value, hadith_id FROM hadith_numbers WHERE collection_id=? AND scheme='fawaz.hadithnumber'",
            (coll_id,),
        )
    }
    by_code = {code: {num_str(h["hadithnumber"]): h for h in files[code]["hadiths"]} for code, _, _ in specs}
    all_numbers = sorted(set().union(*[set(d) for d in by_code.values()]), key=float)

    hadith_ids = {}
    for n in all_numbers:
        h = next(by_code[c][n] for c, _, _ in specs if n in by_code[c])
        sk = float(n)
        sid = find_section(sk)
        if sid is None:
            issue(conn, ed_ids[primary], n, "no_section", "hiçbir bölüm aralığına düşmüyor")
        hid = existing.get(n)
        if hid is None:
            hid = conn.execute(
                "INSERT INTO hadiths(collection_id, section_id, sort_key) VALUES (?,?,?)", (coll_id, sid, sk)
            ).lastrowid
        else:
            conn.execute("UPDATE hadiths SET section_id=?, sort_key=? WHERE id=?", (sid, sk, hid))
        hadith_ids[n] = hid
        nums = {"fawaz.hadithnumber": n}
        if h.get("arabicnumber") is not None:
            nums["fawaz.arabicnumber"] = num_str(h["arabicnumber"])
        ref = h.get("reference")
        if isinstance(ref, dict) and ref:
            nums["fawaz.reference"] = f"{ref.get('book')}:{ref.get('hadith')}"
        conn.execute(
            "DELETE FROM hadith_numbers WHERE hadith_id=? AND source_id=? AND scheme NOT IN (%s)"
            % ",".join("?" * len(nums)), (hid, source_id, *nums),
        )
        for scheme, value in nums.items():
            conn.execute(
                """INSERT INTO hadith_numbers(hadith_id, scheme, value, source_id, collection_id) VALUES (?,?,?,?,?)
                   ON CONFLICT(hadith_id, scheme) DO UPDATE SET value=excluded.value""",
                (hid, scheme, value, source_id, coll_id),
            )

    # Kaynaktan kalkmış hadisler (upstream değişirse)
    stale = [hid for n, hid in existing.items() if n not in hadith_ids]
    for hid in stale:
        conn.execute("DELETE FROM hadiths WHERE id=?", (hid,))

    # Metinler
    for code, lang, kind in specs:
        eid = ed_ids[code]
        keep = set()
        for n in all_numbers:
            h = by_code[code].get(n)
            if h is None:
                issue(conn, eid, n, "missing_in_edition", "bu numara baskıda yok")
                continue
            text = h.get("text") or ""
            if not text.strip():
                issue(conn, eid, n, "empty_text", None)
                continue
            hid = hadith_ids[n]
            keep.add(hid)
            conn.execute(
                """INSERT INTO hadith_texts(hadith_id, edition_id, language, kind, text, text_normalized)
                   VALUES (?,?,?,?,?,?)
                   ON CONFLICT(hadith_id, edition_id) DO UPDATE SET language=excluded.language,
                     kind=excluded.kind, text=excluded.text, text_normalized=excluded.text_normalized""",
                (hid, eid, lang, kind, text, normalize(text, lang)),
            )
        for (tid, hid) in conn.execute("SELECT id, hadith_id FROM hadith_texts WHERE edition_id=?", (eid,)).fetchall():
            if hid not in keep:
                conn.execute("DELETE FROM hadith_texts WHERE id=?", (tid,))

    # Dereceler (esas baskıdan; diğer baskılarla tutarlılık kontrolü)
    peid = ed_ids[primary]
    conn.execute("DELETE FROM grades WHERE edition_id=?", (peid,))
    cache = {}
    for n in all_numbers:
        h = by_code[primary].get(n)
        if h is None:
            continue
        for pos, g in enumerate(h.get("grades") or []):
            name, grade = g.get("name"), g.get("grade")
            if not name or grade is None:
                issue(conn, peid, n, "bad_grade", json.dumps(g, ensure_ascii=False))
                continue
            conn.execute(
                """INSERT INTO grades(hadith_id, edition_id, scholar_id, grade, grade_category, position)
                   VALUES (?,?,?,?,?,?)""",
                (hadith_ids[n], peid, scholar_id(conn, name, cache), grade, grade_category(grade), pos),
            )
        for code, _, _ in specs[1:]:
            other = by_code[code].get(n)
            if other is not None and (other.get("grades") or []) != (h.get("grades") or []):
                issue(conn, ed_ids[code], n, "grade_mismatch", f"dereceler {primary} ile farklı")

    counts = {code: len(files[code]["hadiths"]) for code, _, _ in specs}
    log(f"  {book}: {len(all_numbers)} hadis, kaynak sayıları {counts}, silinen eski kayıt {len(stale)}")


def run(db_path=None, refresh=False, books=None, log=print):
    conn = connect(db_path)
    init_schema(conn)
    raw, _ = fetch("editions", refresh)
    editions = json.loads(raw)
    with conn:
        source_id = upsert_source(conn)
    for book in books or BOOKS:
        if book not in editions:
            raise RuntimeError(f"{book} editions.json'da yok")
        log(f"İçe aktarılıyor: {book}")
        with conn:  # kitap başına tek transaction
            import_book(conn, source_id, book, editions[book], refresh, log)
    with conn:
        conn.execute("INSERT INTO texts_fts(texts_fts) VALUES ('rebuild')")
    conn.execute("PRAGMA optimize")
    return conn


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db")
    p.add_argument("--refresh", action="store_true", help="önbelleği yok say, yeniden indir")
    p.add_argument("--books", help="virgülle ayrılmış kitap listesi")
    a = p.parse_args(argv)
    books = a.books.split(",") if a.books else None
    conn = run(a.db, a.refresh, books)
    from hadis.verify import report
    ok = report(conn, books)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
