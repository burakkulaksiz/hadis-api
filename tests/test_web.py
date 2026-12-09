import pytest
from fastapi.testclient import TestClient

from tests.conftest import source_hadith


@pytest.fixture()
def web(db_path, tmp_path, monkeypatch):
    monkeypatch.setenv("HADIS_DB", str(db_path))
    monkeypatch.setenv("HADIS_USER_DB", str(tmp_path / "user.db"))
    monkeypatch.setenv("HADIS_WEB_PASSWORD", "gizli")
    from hadis.api import app
    return TestClient(app)


def login(web):
    r = web.post("/giris", data={"sifre": "gizli"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/"


def test_login_required(web):
    r = web.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/giris"
    r = web.post("/giris", data={"sifre": "yanlis"}, follow_redirects=False)
    assert r.headers["location"] == "/giris?hata=1"


def test_read_shows_source_text_and_saves_progress(web):
    login(web)
    r = web.get("/oku/abudawud?i=2")
    assert r.status_code == 200
    # Ebû Dâvûd listesinin 2. maddesi: API ile aynı hadis, metin kaynaktan birebir
    item = web.get("/read/unique", params={"collection": "abudawud", "page": 2, "per_page": 1}).json()["items"][0]
    num = item["hadith"]["number"]
    from markupsafe import escape
    assert str(escape(source_hadith("tur-abudawud", num)["text"])) in r.text
    # ilerleme kaydedildi: parametresiz açılış aynı yerden devam eder
    r2 = web.get("/oku/abudawud")
    assert f"{num}" in r2.text and "2 / " in r2.text
    assert "2 / " in web.get("/").text


def test_hadith_and_search_pages(web):
    login(web)
    r = web.get("/hadis/abudawud/3")
    assert r.status_code == 200 and "Zubair Ali Zai" in r.text
    assert web.get("/ara").status_code == 200
    from hadis.normalize import normalize
    word = max(normalize(source_hadith("tur-abudawud", "2")["text"], "tr").split(), key=len).strip(".,:;\"'()")
    r = web.get("/ara", params={"q": word, "lang": "tr"})
    assert r.status_code == 200 and "sonuç" in r.text


def test_logout(web):
    login(web)
    web.post("/cikis")
    assert web.get("/", follow_redirects=False).status_code == 303


def test_bookmarks_and_notes(web, monkeypatch):
    login(web)
    r = web.post("/isaret/abudawud/3")
    assert r.status_code == 200 and "Kaydedildi" in r.text
    r = web.post("/not/abudawud/3", data={"note": "tekrar oku"})
    assert "tekrar oku" in r.text
    page = web.get("/isaretler")
    assert page.status_code == 200 and "tekrar oku" in page.text
    data = web.get("/yedek").json()
    assert data["bookmarks"][0]["collection"] == "abudawud" and data["bookmarks"][0]["note"] == "tekrar oku"
    # API yedeği anahtar ister
    monkeypatch.setenv("HADIS_API_KEY", "k")
    assert web.get("/export/userdata").status_code == 401
    assert web.get("/export/userdata", headers={"X-API-Key": "k"}).json()["bookmarks"]
    monkeypatch.delenv("HADIS_API_KEY")
    # not varken yıldıza basmak kaydı siler (toggle)
    r = web.post("/isaret/abudawud/3")
    assert "☆ Kaydet" in r.text
    assert web.get("/yedek").json()["bookmarks"] == []


def test_bookmark_unknown_collection(web):
    login(web)
    assert web.post("/isaret/yok/1").status_code == 404
