"""Web arayüzü: Jinja şablonları + htmx. Tek kullanıcı, şifreyle giriş + oturum çerezi."""
import hashlib
import os
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from hadis import api, glossary, risale, sunnah, topics, userdb
from hadis.normalize import GRADE_CATEGORIES

templates = Jinja2Templates(directory=str(Path(__file__).with_name("templates")))
COLLECTION_NAMES = {
    "bukhari": "Buhârî", "muslim": "Müslim", "abudawud": "Ebû Dâvûd", "tirmidhi": "Tirmizî",
    "nasai": "Nesâî", "ibnmajah": "İbn Mâce", "malik": "Muvatta", "nawawi": "Nevevî'nin 40 Hadisi",
}
GRADE_LABELS = {"sahih": "Sahih", "hasen": "Hasen", "zayif": "Zayıf", "mevzu": "Mevzû", "diger": "Diğer"}
GRADE_CLASS = {"sahih": "badge-success", "hasen": "badge-info", "zayif": "badge-warning", "mevzu": "badge-error",
               "diger": "badge-neutral"}
templates.env.globals.update(COLLECTION_NAMES=COLLECTION_NAMES, GRADE_LABELS=GRADE_LABELS, GRADE_CLASS=GRADE_CLASS)


def web_password():
    """HADIS_WEB_PASSWORD yoksa HADIS_API_KEY kullanılır. İkisi de yoksa giriş kapalı (yerel geliştirme)."""
    return os.environ.get("HADIS_WEB_PASSWORD") or os.environ.get("HADIS_API_KEY")


def session_secret():
    base = os.environ.get("HADIS_SESSION_SECRET") or os.environ.get("HADIS_API_KEY") or "yerel-gelistirme"
    return hashlib.sha256(("session:" + base).encode()).hexdigest()


class LoginRequired(Exception):
    pass


def require_login(request: Request):
    if web_password() and not request.session.get("auth"):
        raise LoginRequired()


router = APIRouter(include_in_schema=False)
pages = APIRouter(include_in_schema=False, dependencies=[Depends(require_login)])


def render(request, template, **ctx):
    partial = request.headers.get("HX-Request") == "true" and not request.headers.get("HX-Boosted")
    return templates.TemplateResponse(request, template, {"partial": partial, **ctx})


@router.get("/giris", response_class=HTMLResponse)
def login_form(request: Request, hata: int = 0):
    return templates.TemplateResponse(request, "login.html", {"error": bool(hata)})


@router.post("/giris")
def login(request: Request, sifre: str = Form(...)):
    expected = web_password()
    if expected and secrets.compare_digest(sifre.encode(), expected.encode()):
        request.session["auth"] = True
        return RedirectResponse("/", status_code=303)
    return RedirectResponse("/giris?hata=1", status_code=303)


@router.post("/cikis")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/giris", status_code=303)


@pages.get("/", response_class=HTMLResponse)
def home(request: Request):
    summary = {s["collection"]: s for s in api.read_unique_summary()}
    progress = userdb.get_progress()
    rows = []
    for c in api.READ_ORDER:
        if c not in summary:
            continue
        pos = progress.get(c, {}).get("position", 0)
        total = summary[c]["unique"]
        rows.append({"slug": c, "name": COLLECTION_NAMES[c], "total": total, "position": pos,
                     "percent": round(100 * pos / total) if total else 0, "basis": summary[c]["basis"]})
    return render(request, "home.html", rows=rows)


@pages.get("/oku/{collection}", response_class=HTMLResponse)
def read(request: Request, collection: str, i: int | None = None):
    if collection not in api.READ_ORDER:
        raise HTTPException(404)
    if i is None:
        i = max(1, userdb.get_progress().get(collection, {}).get("position", 1))
    data = api.read_unique(collection=collection, page=i, per_page=1, include_zawaid=False)
    total = data["total"]
    if total and i > total:
        return RedirectResponse(f"/oku/{collection}?i={total}", status_code=303)
    item = data["items"][0] if data["items"] else None
    if item:
        userdb.set_progress(collection, i)
    return render(request, "read.html", collection=collection, name=COLLECTION_NAMES[collection], i=i,
                  total=total, item=item, hadith=item["hadith"] if item else None, basis=data["basis"])


@pages.get("/hadis/{collection}/{number}", response_class=HTMLResponse)
def hadith_page(request: Request, collection: str, number: str):
    h = api.get_hadith(collection, number, scheme=api.DEFAULT_SCHEME)
    return render(request, "hadith.html", hadith=h)


@pages.get("/ara", response_class=HTMLResponse)
def search_page(request: Request, q: str = "", lang: str = "tr", collection: str = "", grade: str = "",
                page: int = 1):
    results, error = None, None
    if q.strip():
        try:
            results = api.search(q=q, lang=lang if lang in ("ar", "tr") else "tr", collection=collection or None,
                                 grade=grade or None, scholar=None, page=max(1, page), per_page=20)
        except HTTPException as e:
            error = e.detail
    return render(request, "search.html", q=q, lang=lang, collection=collection, grade=grade,
                  results=results, error=error, page=page, grades=GRADE_CATEGORIES)


def _label(sec):
    return sec.get("name_tr") or sec.get("name_ar")


templates.env.globals.update(label=_label)


@pages.get("/konular", response_class=HTMLResponse)
def topic_index(request: Request, q: str = "", lang: str = "tr", page: int = 1, tasnif: str = "jamiusul"):
    if tasnif not in topics.TAXONOMIES:
        tasnif = "jamiusul"
    if q.strip():
        res = topics.search(q, lang if lang in ("tr", "ar") else "tr", page=max(1, page), collection=tasnif)
        return render(request, "topics_search.html", q=q, lang=lang, page=max(1, page), res=res, tasnif=tasnif,
                      taxonomies=topics.TAXONOMIES)
    progress = userdb.get_progress()
    groups = topics.kitabs(tasnif)
    for g in groups:
        for k in g["kitabs"]:
            k["position"] = progress.get(topics.progress_key(k["number"], tasnif), {}).get("position", 0)
    with api.db() as conn:
        zawaid_total = len(topics.ibnmajah_zawaid_ids(conn)) if conn.execute(
            "SELECT 1 FROM hadith_links WHERE relation='ibnmajah_in_jamiusul' LIMIT 1").fetchone() else 0
    return render(request, "topics.html", groups=groups, zawaid_total=zawaid_total if tasnif == "jamiusul" else 0,
                  zawaid_pos=progress.get("jamiusul:ibnmajah", {}).get("position", 0), tasnif=tasnif,
                  taxonomies=topics.TAXONOMIES)


@pages.get("/konu/{section_id}", response_class=HTMLResponse)
def topic_page(request: Request, section_id: int):
    data = topics.section(section_id)
    if data is None:
        raise HTTPException(404)
    pos = userdb.get_progress().get(topics.progress_key(data["section"]["number"], data["slug"]), {}).get("position", 0)
    return render(request, "topic.html", **data, position=pos)


@pages.get("/konu/{section_id}/oku", response_class=HTMLResponse)
def topic_read(request: Request, section_id: int, i: int | None = None):
    number = topics.section_number(section_id)
    if number is None:
        raise HTTPException(404)
    with api.db() as conn:
        slug = topics.section_slug(conn, section_id)
    key = topics.progress_key(number, slug)
    if i is None:
        i = max(1, userdb.get_progress().get(key, {}).get("position", 1))
    total, item = topics.read(section_id, i)
    if not total:
        raise HTTPException(404)
    i = min(max(1, i), total)
    userdb.set_progress(key, i)
    with api.db() as conn:
        kitab = topics.path(conn, section_id)
    return render(request, "topic_read.html", section_id=section_id, kitab=kitab, i=i, total=total, item=item, slug=slug)


@pages.get("/konular/ibn-mace", response_class=HTMLResponse)
def zawaid_read(request: Request, i: int | None = None):
    key = "jamiusul:ibnmajah"
    if i is None:
        i = max(1, userdb.get_progress().get(key, {}).get("position", 1))
    total, hadith = topics.read_zawaid(i)
    if not total:
        raise HTTPException(404)
    i = min(max(1, i), total)
    userdb.set_progress(key, i)
    return render(request, "zawaid_read.html", i=i, total=total, hadith=hadith)


BOOKMARK_COLLECTIONS = set(COLLECTION_NAMES) | {"jamiusul", "hadeethenc"}
templates.env.globals.update(bookmark=userdb.get_bookmark)


def _check_ref(collection):
    if collection not in BOOKMARK_COLLECTIONS:
        raise HTTPException(404)


@pages.post("/isaret/{collection}/{number}", response_class=HTMLResponse)
def bookmark_toggle(request: Request, collection: str, number: str):
    _check_ref(collection)
    bm = userdb.toggle_bookmark(collection, number)
    return templates.TemplateResponse(request, "_bookmark_button.html",
                                      {"collection": collection, "number": number, "bm": bm})


@pages.post("/not/{collection}/{number}", response_class=HTMLResponse)
def note_save(request: Request, collection: str, number: str, note: str = Form("")):
    _check_ref(collection)
    bm = userdb.save_note(collection, number, note)
    return templates.TemplateResponse(request, "_note_form.html",
                                      {"collection": collection, "number": number, "bm": bm, "saved": True})


@pages.get("/isaretler", response_class=HTMLResponse)
def bookmarks_page(request: Request):
    items = []
    for b in userdb.list_bookmarks():
        if b["collection"] in topics.TAXONOMIES:
            items.append({"bm": b, "entry": topics.entry_by_number(b["number"], b["collection"])})
        else:
            try:
                items.append({"bm": b, "hadith": api.get_hadith(b["collection"], b["number"], scheme=api.DEFAULT_SCHEME)})
            except HTTPException:
                items.append({"bm": b})
    return render(request, "bookmarks.html", items=items)


@pages.get("/yedek")
def backup_download(request: Request):
    from fastapi.responses import JSONResponse
    return JSONResponse(userdb.export_all(), headers={"Content-Disposition": 'attachment; filename="hadis-kullanici-verisi.json"'})


@pages.get("/hadeethenc/{number}", response_class=HTMLResponse)
def hadeethenc_page(request: Request, number: str):
    item = topics.entry_by_number(number, "hadeethenc")
    if item is None:
        raise HTTPException(404)
    return render(request, "he_page.html", item=item)


templates.env.globals.update(term=glossary.get)


@pages.get("/terim", response_class=HTMLResponse)
def term_sheet(request: Request, q: str = "", id: str = ""):
    terms = [glossary.get(id)] if id and glossary.get(id) else glossary.find(q)
    return templates.TemplateResponse(request, "_term_sheet.html", {"terms": terms})


@pages.get("/terimler", response_class=HTMLResponse)
def terms_page(request: Request):
    return render(request, "terms.html", terms=glossary.all_terms(), categories=glossary.categories())


@pages.get("/terimler/{term_id}", response_class=HTMLResponse)
def term_page(request: Request, term_id: str):
    t = glossary.get(term_id)
    if t is None:
        raise HTTPException(404)
    from hadis.importers.openiti_bayquniyya import poem
    with api.db() as conn:
        beyits = [b["number"] for b in poem(conn) if term_id in b["terms"]]
    return render(request, "term.html", t=t, see=[glossary.get(s) for s in t["see"] if glossary.get(s)],
                  categories=glossary.categories(), beyits=beyits)


@pages.get("/usul", response_class=HTMLResponse)
def usul_page(request: Request):
    from hadis.importers.openiti_bayquniyya import VERSION_URI, poem
    with api.db() as conn:
        p = poem(conn)
    return render(request, "usul.html", poem=p, term_count=len(glossary.all_terms()), source_uri=VERSION_URI)


@pages.get("/sunnet", response_class=HTMLResponse)
def sunnah_home(request: Request):
    done = userdb.practiced()
    cats = [{**c, "done": sum(1 for it in sunnah.items(c["id"]) if it["id"] in done)} for c in sunnah.categories()]
    today = sunnah.with_hadiths(sunnah.daily())
    return render(request, "sunnah.html", cats=cats, today=today, done=done,
                  total=len(sunnah.all_items()), done_count=len(done & {i["id"] for i in sunnah.all_items()}))


@pages.get("/sunnet/k/{cat_id}", response_class=HTMLResponse)
def sunnah_category(request: Request, cat_id: str):
    cat = sunnah.category(cat_id)
    if cat is None:
        raise HTTPException(404)
    return render(request, "sunnah_cat.html", cat=cat, items=[sunnah.with_hadiths(i) for i in sunnah.items(cat_id)],
                  done=userdb.practiced(), cats=sunnah.categories())


@pages.post("/sunnet/{item_id}/uygula", response_class=HTMLResponse)
def sunnah_toggle(request: Request, item_id: str):
    if sunnah.get(item_id) is None:
        raise HTTPException(404)
    on = userdb.toggle_practice(item_id)
    return templates.TemplateResponse(request, "_practice_button.html", {"id": item_id, "on": on})


templates.env.globals.update(risale_count=risale.count)


@pages.get("/risale", response_class=HTMLResponse)
def risale_home(request: Request):
    bs = risale.books()
    return render(request, "risale.html", books=bs, total=sum(b["count"] for b in bs),
                  matched=sum(b["matched"] for b in bs))


@pages.get("/risale/k/{book}", response_class=HTMLResponse)
def risale_book(request: Request, book: str):
    name, quotes = risale.book_quotes(book)
    if name is None:
        raise HTTPException(404)
    return render(request, "risale_book.html", name=name, quotes=quotes)


@pages.get("/risale/bagli/{collection}/{number}", response_class=HTMLResponse)
def risale_linked(request: Request, collection: str, number: str):
    return templates.TemplateResponse(request, "_risale_list.html",
                                      {"quotes": risale.quotes_for(collection, number), "compact": True})


@pages.get("/camiul-usul/{number}", response_class=HTMLResponse)
def jamiusul_page(request: Request, number: str):
    item = topics.entry_by_number(number, "jamiusul")
    if item is None:
        raise HTTPException(404)
    return render(request, "jamiusul_page.html", item=item)
