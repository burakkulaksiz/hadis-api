"""Hadis API (FastAPI). Çalıştırma: uv run uvicorn hadis.api:app"""
import logging
import os
import re
import secrets
from contextlib import contextmanager

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Security
from fastapi.security import APIKeyHeader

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
        for c in conn.execute("SELECT * FROM collections ORDER BY id"):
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


@router.get("/read/unique")
def read_unique(page: int = Query(1, ge=1), per_page: int = Query(20, ge=1, le=100),
                include_zawaid: bool = Query(False, description="Editörün (ed-Dağıstânî) eklediği zevâid hadisler")):
    """Tekrarsız okuma: Buhârî, Zebîdî'nin et-Tecrîdü's-Sarîh sırasıyla (OpenITI).

    Her madde Tecrîd metnini ve kaynağın verdiği Buhârî numarasındaki hadisi (Arapça + Türkçe) içerir.
    """
    schemes = ("openiti.tajrid", "openiti.tajrid.zawaid") if include_zawaid else ("openiti.tajrid",)
    with db() as conn:
        coll = conn.execute("SELECT id FROM collections WHERE slug='tajrid-sarih'").fetchone()
        if coll is None:
            raise HTTPException(404, "Tecrîd verisi yüklenmemiş")
        ph = ",".join("?" * len(schemes))
        base = f"""FROM hadiths h JOIN hadith_numbers n ON n.hadith_id = h.id
                   WHERE h.collection_id = ? AND n.scheme IN ({ph})"""
        total = conn.execute(f"SELECT COUNT(*) {base}", (coll[0], *schemes)).fetchone()[0]
        rows = conn.execute(
            f"""SELECT h.id, n.value, n.scheme, s.name_ar AS section {base.replace('WHERE', 'LEFT JOIN sections s ON s.id = h.section_id WHERE')}
                ORDER BY h.sort_key LIMIT ? OFFSET ?""",
            (coll[0], *schemes, per_page, (page - 1) * per_page)).fetchall()
        items = []
        for r in rows:
            t = conn.execute(
                """SELECT t.text, e.code AS edition, e.version, src.code AS source, src.license
                   FROM hadith_texts t JOIN editions e ON e.id = t.edition_id JOIN sources src ON src.id = e.source_id
                   WHERE t.hadith_id = ?""", (r["id"],)).fetchone()
            links = conn.execute(
                """SELECT l.hadith_id_b, json_extract(l.note, '$.ref') AS ref, json_extract(l.note, '$.primary') AS prim,
                          json_extract(l.note, '$.overlap') AS overlap
                   FROM hadith_links l WHERE l.hadith_id_a = ? ORDER BY prim DESC, ref""", (r["id"],)).fetchall()
            primary = links[0] if links else None
            items.append({
                "tajrid": {"number": r["value"], "zawaid": r["scheme"].endswith("zawaid"), "section_ar": r["section"],
                           **(dict(t) if t else {})},
                "bukhari_refs": [l["ref"] for l in links],
                "text_overlap": primary["overlap"] if primary else None,
                "hadith": hadith_detail(conn, primary["hadith_id_b"]) if primary else None,
            })
        return paginate(page, per_page, total, items)


@app.get("/health")
def health():
    with db() as conn:
        return {"status": "ok", "hadiths": conn.execute("SELECT COUNT(*) FROM hadiths").fetchone()[0]}


app.include_router(router)
if not os.environ.get("HADIS_API_KEY"):
    log.warning("HADIS_API_KEY tanımlı değil: API anahtarsız açık.")
