"""Hadis API (FastAPI). Çalıştırma: uv run uvicorn hadis.api:app"""
import logging
import os
import re
import secrets
from contextlib import contextmanager

from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request, Security
from fastapi.responses import RedirectResponse
from fastapi.security import APIKeyHeader
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from hadis.db import DEFAULT_DB, connect
from hadis.normalize import GRADE_CATEGORIES, normalize

app = FastAPI(
    title="Hadis API",
    version="0.1.0",
    description="Kişisel hadis API'si. Veri: fawazahmed0/hadith-api (Unlicense).",
)

log = logging.getLogger("hadis.api")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(key: str | None = Security(api_key_header)):
    """HADIS_API_KEY tanımlıysa X-API-Key başlığı zorunludur; tanımlı değilse API açıktır (yerel geliştirme)."""
    expected = os.environ.get("HADIS_API_KEY")
    if not expected:
        return
    if not key or not secrets.compare_digest(key, expected):
        raise HTTPException(401, "Geçersiz veya eksik API anahtarı (X-API-Key)")


router = APIRouter(dependencies=[Depends(require_api_key)])

DEFAULT_SCHEME = "fawaz.hadithnumber"
GradeParam = Query(None, description="Derece kategorisi: " + ", ".join(GRADE_CATEGORIES))
ScholarParam = Query(None, description="Dereceyi veren âlim (tam ad, ör. Al-Albani)")


def db_path():
    return os.environ.get("HADIS_DB", str(DEFAULT_DB))


@contextmanager
def db():
    conn = connect(db_path(), readonly=True)
    try:
        yield conn
    finally:
        conn.close()


def num_key(value: str) -> str:
    try:
        f = float(value)
    except ValueError:
        return value
    return str(int(f)) if f.is_integer() else repr(f)


def get_collection(conn, slug):
    row = conn.execute("SELECT * FROM collections WHERE slug=?", (slug,)).fetchone()
    if row is None:
        raise HTTPException(404, f"Koleksiyon bulunamadı: {slug}")
    return row


def check_grade(grade):
    if grade is not None and grade not in GRADE_CATEGORIES:
        raise HTTPException(422, f"Geçersiz derece. Seçenekler: {', '.join(GRADE_CATEGORIES)}")


def filter_sql(collection_id=None, grade=None, scholar=None):
    """hadiths h için WHERE parçaları."""
    where, params = [], []
    if collection_id is not None:
        where.append("h.collection_id = ?")
        params.append(collection_id)
    else:  # usul metinleri ve Risale alıntıları genel arama/rastgeleye karışmaz
        where.append("h.collection_id NOT IN (SELECT id FROM collections WHERE kind IN ('usul', 'risale'))")
    if grade or scholar:
        sub = "SELECT 1 FROM grades g JOIN scholars s ON s.id = g.scholar_id WHERE g.hadith_id = h.id"
        if grade:
            sub += " AND g.grade_category = ?"
            params.append(grade)
        if scholar:
            sub += " AND s.name = ?"
            params.append(scholar)
        cond = f"EXISTS ({sub})"
        if grade and not scholar:
            # Koleksiyon düzeyinde kabul (Sahîhayn). Âlim filtresi varsa uygulanmaz.
            cond = f"({cond} OR (SELECT collection_grade FROM collections WHERE id = h.collection_id) = ?)"
            params.append(grade)
        where.append(cond)
    return where, params


def hadith_detail(conn, hadith_id):
    h = conn.execute(
        """SELECT h.id, c.slug, c.name_tr, c.name_en, c.collection_grade, c.collection_grade_basis,
                  s.number AS section_number, s.name_en AS section_name_en,
                  s.name_tr AS section_name_tr
           FROM hadiths h JOIN collections c ON c.id = h.collection_id
           LEFT JOIN sections s ON s.id = h.section_id WHERE h.id = ?""",
        (hadith_id,),
    ).fetchone()
    numbers = {r["scheme"]: r["value"] for r in conn.execute(
        "SELECT scheme, value FROM hadith_numbers WHERE hadith_id=? ORDER BY scheme", (hadith_id,))}
    texts = [dict(r) for r in conn.execute(
        """SELECT t.language, t.kind, t.text, e.code AS edition, e.version, src.code AS source
           FROM hadith_texts t JOIN editions e ON e.id = t.edition_id JOIN sources src ON src.id = e.source_id
           WHERE t.hadith_id = ? ORDER BY t.language, t.kind""",
        (hadith_id,),
    )]
    grades = [dict(r) for r in conn.execute(
        """SELECT s.name AS scholar, g.grade, g.grade_category AS category, e.code AS edition,
                  e.version, src.code AS source
           FROM grades g JOIN scholars s ON s.id = g.scholar_id JOIN editions e ON e.id = g.edition_id
           JOIN sources src ON src.id = e.source_id WHERE g.hadith_id = ? ORDER BY g.edition_id, g.position""",
        (hadith_id,),
    )]
    missing = [dict(r) for r in conn.execute(
        """SELECT e.code AS edition, i.issue FROM import_issues i JOIN editions e ON e.id = i.edition_id
           WHERE e.collection_id = (SELECT collection_id FROM hadiths WHERE id = ?)
             AND i.number = ? AND i.issue IN ('empty_text', 'missing_in_edition')""",
        (hadith_id, numbers.get(DEFAULT_SCHEME)),
    )]
    return {
        "collection": {"slug": h["slug"], "name_tr": h["name_tr"], "name_en": h["name_en"]},
        "number": numbers.get(DEFAULT_SCHEME),
        "numbers": numbers,
        "section": None if h["section_number"] is None else {
            "number": h["section_number"], "name_en": h["section_name_en"], "name_tr": h["section_name_tr"]},
        "texts": texts,
        "grades": grades,
        "collection_grade": None if h["collection_grade"] is None else {
            "category": h["collection_grade"], "basis": h["collection_grade_basis"]},
        "missing_texts": missing,
    }


def paginate(page, per_page, total, items):
    return {"page": page, "per_page": per_page, "total": total, "items": items}


@router.get("/collections")
def list_collections():
    with db() as conn:
        out = []
        for c in conn.execute("SELECT * FROM collections WHERE kind NOT IN ('usul', 'risale') ORDER BY id"):
            count = conn.execute("SELECT COUNT(*) FROM hadiths WHERE collection_id=?", (c["id"],)).fetchone()[0]
            editions = [dict(r) for r in conn.execute(
                """SELECT e.code, e.language, e.kind, e.version, src.code AS source, src.license,
                          (SELECT COUNT(*) FROM hadith_texts t WHERE t.edition_id = e.id) AS text_count
                   FROM editions e JOIN sources src ON src.id = e.source_id
                   WHERE e.collection_id = ? ORDER BY e.id""", (c["id"],))]
            out.append({
                "slug": c["slug"], "name_tr": c["name_tr"], "name_en": c["name_en"],
                "hadith_count": count,
                "collection_grade": None if c["collection_grade"] is None else {
                    "category": c["collection_grade"], "basis": c["collection_grade_basis"]},
                "languages": sorted({e["language"] for e in editions}),
                "editions": editions,
            })
        return out


@router.get("/collections/{slug}/sections")
def list_sections(slug: str):
    with db() as conn:
        c = get_collection(conn, slug)
        return [dict(r) for r in conn.execute(
            """SELECT s.number, s.name_en, s.name_tr, s.first_number, s.last_number,
                      (SELECT COUNT(*) FROM hadiths h WHERE h.section_id = s.id) AS hadith_count
               FROM sections s WHERE s.collection_id = ? ORDER BY s.sort_key""", (c["id"],))]


@router.get("/collections/{slug}/hadiths/{number}")
def get_hadith(slug: str, number: str,
               scheme: str = Query(DEFAULT_SCHEME, description="Numara sistemi")):
    with db() as conn:
        c = get_collection(conn, slug)
        value = num_key(number) if scheme != "fawaz.reference" else number
        row = conn.execute(
            "SELECT hadith_id FROM hadith_numbers WHERE collection_id=? AND scheme=? AND value=?",
            (c["id"], scheme, value),
        ).fetchone()
        if row is None:
            raise HTTPException(404, f"Hadis bulunamadı: {slug} {scheme}={number}")
        return hadith_detail(conn, row[0])


@router.get("/collections/{slug}/sections/{section}/hadiths")
def section_hadiths(slug: str, section: str,
                    page: int = Query(1, ge=1), per_page: int = Query(20, ge=1, le=100)):
    with db() as conn:
        c = get_collection(conn, slug)
        s = conn.execute("SELECT id FROM sections WHERE collection_id=? AND number=?", (c["id"], section)).fetchone()
        if s is None:
            raise HTTPException(404, f"Bölüm bulunamadı: {slug} {section}")
        total = conn.execute("SELECT COUNT(*) FROM hadiths WHERE section_id=?", (s[0],)).fetchone()[0]
        ids = [r[0] for r in conn.execute(
            "SELECT id FROM hadiths WHERE section_id=? ORDER BY sort_key LIMIT ? OFFSET ?",
            (s[0], per_page, (page - 1) * per_page))]
        return paginate(page, per_page, total, [hadith_detail(conn, i) for i in ids])


def fts_query(q: str, lang: str) -> str:
    tokens = re.findall(r"\w+", normalize(q, lang))
    if not tokens:
        raise HTTPException(422, "Arama metni boş")
    return " ".join(f'"{t}"*' for t in tokens)


@router.get("/search")
def search(q: str = Query(..., min_length=1, description="Arama metni"),
           lang: str = Query("tr", pattern="^(ar|tr)$", description="ar: Arapça (harekesiz/normalize), tr: Türkçe"),
           collection: str | None = None, grade: str | None = GradeParam, scholar: str | None = ScholarParam,
           page: int = Query(1, ge=1), per_page: int = Query(20, ge=1, le=100)):
    check_grade(grade)
    # Arapçada yalnızca harekeli baskının normalize alanında aranır (harekesiz baskı aynı metin).
    kind = "original" if lang == "ar" else "translation"
    with db() as conn:
        coll_id = get_collection(conn, collection)["id"] if collection else None
        where, params = filter_sql(coll_id, grade, scholar)
        base = f"""FROM texts_fts JOIN hadith_texts t ON t.id = texts_fts.rowid JOIN hadiths h ON h.id = t.hadith_id
                   WHERE texts_fts MATCH ? AND t.language = ? AND t.kind = ?
                   {''.join(' AND ' + w for w in where)}"""
        args = [fts_query(q, lang), lang, kind, *params]
        total = conn.execute(f"SELECT COUNT(*) {base}", args).fetchone()[0]
        rows = conn.execute(
            f"SELECT h.id {base} ORDER BY bm25(texts_fts), h.collection_id, h.sort_key LIMIT ? OFFSET ?",
            [*args, per_page, (page - 1) * per_page]).fetchall()
        return paginate(page, per_page, total, [hadith_detail(conn, r[0]) for r in rows])


@router.get("/random")
def random_hadith(collection: str | None = None, grade: str | None = GradeParam,
                  scholar: str | None = ScholarParam):
    check_grade(grade)
    with db() as conn:
        coll_id = get_collection(conn, collection)["id"] if collection else None
        where, params = filter_sql(coll_id, grade, scholar)
        sql = "SELECT h.id FROM hadiths h" + (" WHERE " + " AND ".join(where) if where else "")
        row = conn.execute(sql + " ORDER BY random() LIMIT 1", params).fetchone()
        if row is None:
            raise HTTPException(404, "Filtreye uyan hadis yok")
        return hadith_detail(conn, row[0])


READ_ORDER = ("bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah", "malik", "nawawi")
READ_BASIS = {
    "bukhari": "Zebîdî, et-Tecrîdü's-Sarîh (OpenITI): kaynaktaki Buhârî numarasıyla.",
    "muslim": "Humeydî, el-Cem' beyne's-Sahîhayn (OpenITI): yalnızca Müslim'in ferdi olan hadisler. "
              "Kategori kaynaktan, Müslim numarası hesaplanmış eşleşmeden (skor >= 0.5).",
    "abudawud": "Zubair Ali Zai'nin Buhârî/Müslim atıfı olan hadisler çıkarıldı (kaynak: fawazahmed0 dereceleri). "
                "Kitap içi tekrarlar ayıklanmadı.",
}
READ_MIN_SCORE = 0.5   # Humeydî -> Müslim hesaplanmış eşleşmede okuma listesi için alt sınır
OTHER_BASIS = "Kaynağa dayalı tekrar verisi yok: tüm hadisler gösterilir."
READ_BASIS["nawawi"] = "Nevevî'nin seçtiği 42 hadis: kendi içinde tekrarsız."


def _unique_ids(conn, collection, include_zawaid=False):
    """(toplam, sorgu, parametreler): sıralı (hadith_id, extra) listesi veren SQL."""
    if collection == "bukhari":
        schemes = ("openiti.tajrid", "openiti.tajrid.zawaid") if include_zawaid else ("openiti.tajrid",)
        ph = ",".join("?" * len(schemes))
        return (f"""SELECT h.id FROM hadiths h JOIN collections c ON c.id = h.collection_id
                    JOIN hadith_numbers n ON n.hadith_id = h.id
                    WHERE c.slug = 'tajrid-sarih' AND n.scheme IN ({ph}) ORDER BY h.sort_key""", schemes)
    if collection == "muslim":
        return ("""SELECT l.hadith_id_b FROM hadith_links l JOIN hadiths m ON m.id = l.hadith_id_b
                   WHERE l.relation = 'humaydi_muslim' AND json_extract(l.note, '$.category') = 'muslim'
                     AND json_extract(l.note, '$.score') >= ?
                   GROUP BY l.hadith_id_b ORDER BY MIN(m.sort_key)""", (READ_MIN_SCORE,))
    return ("""SELECT h.id FROM hadiths h JOIN collections c ON c.id = h.collection_id
               WHERE c.slug = ? AND NOT EXISTS (
                 SELECT 1 FROM hadith_links l JOIN hadiths t ON t.id = l.hadith_id_b
                 JOIN collections tc ON tc.id = t.collection_id
                 WHERE l.hadith_id_a = h.id AND l.relation = 'takhrij' AND tc.slug IN ('bukhari', 'muslim'))
               ORDER BY h.sort_key""", (collection,))


def _tajrid_item(conn, tid):
    r = conn.execute("""SELECT n.value, n.scheme, s.name_ar FROM hadiths h JOIN hadith_numbers n ON n.hadith_id = h.id
                        LEFT JOIN sections s ON s.id = h.section_id WHERE h.id = ?""", (tid,)).fetchone()
    t = conn.execute(
        """SELECT t.text, e.code AS edition, e.version, src.code AS source, src.license
           FROM hadith_texts t JOIN editions e ON e.id = t.edition_id JOIN sources src ON src.id = e.source_id
           WHERE t.hadith_id = ?""", (tid,)).fetchone()
    links = conn.execute(
        """SELECT l.hadith_id_b, json_extract(l.note, '$.ref') AS ref, json_extract(l.note, '$.primary') AS prim,
                  json_extract(l.note, '$.overlap') AS overlap
           FROM hadith_links l WHERE l.hadith_id_a = ? ORDER BY prim DESC, ref""", (tid,)).fetchall()
    primary = links[0] if links else None
    return {
        "tajrid": {"number": r["value"], "zawaid": r["scheme"].endswith("zawaid"), "section_ar": r["name_ar"],
                   **(dict(t) if t else {})},
        "bukhari_refs": [l["ref"] for l in links],
        "text_overlap": primary["overlap"] if primary else None,
        "hadith": hadith_detail(conn, primary["hadith_id_b"]) if primary else None,
    }


def _muslim_item(conn, hid):
    rows = conn.execute(
        """SELECT n.value AS humaydi_number, json_extract(l.note, '$.score') AS score
           FROM hadith_links l JOIN hadith_numbers n ON n.hadith_id = l.hadith_id_a AND n.scheme = 'openiti.humaydi'
           WHERE l.hadith_id_b = ? AND l.relation = 'humaydi_muslim'""", (hid,)).fetchall()
    return {"humaydi": [dict(r) for r in rows], "hadith": hadith_detail(conn, hid)}


@router.get("/read/unique")
def read_unique(collection: str = Query("bukhari", description="Kitap: " + ", ".join(READ_ORDER)),
                page: int = Query(1, ge=1), per_page: int = Query(20, ge=1, le=100),
                include_zawaid: bool = Query(False, description="Buhârî: editörün (ed-Dağıstânî) eklediği zevâid")):
    """Tekrarsız okuma (Kütüb-i Sitte geneli). Önerilen sıra: Buhârî → Müslim → Ebû Dâvûd → diğerleri.

    - Buhârî: Tecrîd-i Sarîh sırasıyla.
    - Müslim: Humeydî'ye göre Buhârî'de olmayan (Müslim'in ferdi) hadisler.
    - Ebû Dâvûd: Buhârî/Müslim'e atfı olanlar (Zubair Ali Zai) çıkarılmış.
    - Diğerleri: kaynağa dayalı tekrar verisi yok, hepsi gelir.
    """
    if collection not in READ_ORDER:
        raise HTTPException(422, f"Geçersiz kitap. Seçenekler: {', '.join(READ_ORDER)}")
    with db() as conn:
        get_collection(conn, collection)
        sql, params = _unique_ids(conn, collection, include_zawaid)
        total = conn.execute(f"SELECT COUNT(*) FROM ({sql})", params).fetchone()[0]
        ids = [r[0] for r in conn.execute(f"{sql} LIMIT ? OFFSET ?", (*params, per_page, (page - 1) * per_page))]
        if collection == "bukhari":
            items = [_tajrid_item(conn, i) for i in ids]
        elif collection == "muslim":
            items = [_muslim_item(conn, i) for i in ids]
        else:
            items = [{"hadith": hadith_detail(conn, i)} for i in ids]
        out = paginate(page, per_page, total, items)
        out["collection"] = collection
        out["basis"] = READ_BASIS.get(collection, OTHER_BASIS)
        return out


@router.get("/read/unique/summary")
def read_unique_summary():
    """Her kitap için tekrarsız okuma listesindeki hadis sayısı."""
    with db() as conn:
        out = []
        for c in READ_ORDER:
            if conn.execute("SELECT 1 FROM collections WHERE slug=?", (c,)).fetchone() is None:
                continue
            sql, params = _unique_ids(conn, c)
            unique = conn.execute(f"SELECT COUNT(*) FROM ({sql})", params).fetchone()[0]
            total = conn.execute("SELECT COUNT(*) FROM hadiths h JOIN collections k ON k.id=h.collection_id WHERE k.slug=?",
                                 (c,)).fetchone()[0]
            out.append({"collection": c, "unique": unique, "total": total, "basis": READ_BASIS.get(c, OTHER_BASIS)})
        return out


@router.get("/export/userdata", include_in_schema=False)
def export_userdata():
    """Kullanıcı verisi yedeği (okuma ilerlemesi, yer imleri, notlar). API anahtarı gerekir."""
    from hadis import userdb
    return userdb.export_all()


@app.get("/health")
def health():
    with db() as conn:
        return {"status": "ok", "hadiths": conn.execute("SELECT COUNT(*) FROM hadiths").fetchone()[0]}


app.include_router(router)

from hadis import web  # noqa: E402  (web, api'deki fonksiyonları kullanır)

app.add_middleware(SessionMiddleware, secret_key=web.session_secret(), session_cookie="hadis_oturum",
                   max_age=60 * 60 * 24 * 365, same_site="lax", https_only=bool(os.environ.get("FLY_APP_NAME")))
app.mount("/static", StaticFiles(directory=str(Path(__file__).with_name("static"))), name="static")
app.include_router(web.router)
app.include_router(web.pages)


@app.exception_handler(web.LoginRequired)
def _login_redirect(request: Request, exc):
    if request.headers.get("HX-Request"):
        return RedirectResponse("/giris", status_code=303, headers={"HX-Redirect": "/giris"})
    return RedirectResponse("/giris", status_code=303)
if not os.environ.get("HADIS_API_KEY"):
    log.warning("HADIS_API_KEY tanımlı değil: API anahtarsız açık.")
