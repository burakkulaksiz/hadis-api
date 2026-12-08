"""Web arayüzü: Jinja şablonları + htmx. Tek kullanıcı, şifreyle giriş + oturum çerezi."""
import hashlib
import os
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from hadis import api, userdb
from hadis.normalize import GRADE_CATEGORIES

templates = Jinja2Templates(directory=str(Path(__file__).with_name("templates")))
COLLECTION_NAMES = {
    "bukhari": "Buhârî", "muslim": "Müslim", "abudawud": "Ebû Dâvûd", "tirmidhi": "Tirmizî",
    "nasai": "Nesâî", "ibnmajah": "İbn Mâce", "malik": "Muvatta",
}
GRADE_LABELS = {"sahih": "Sahih", "hasen": "Hasen", "zayif": "Zayıf", "mevzu": "Mevzû", "diger": "Diğer"}
templates.env.globals.update(COLLECTION_NAMES=COLLECTION_NAMES, GRADE_LABELS=GRADE_LABELS)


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
