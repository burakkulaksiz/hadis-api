import json
import re
import sqlite3

import hadis.importers.openiti_jamiusul as jamiusul
from tests.conftest import JAMIUSUL_FIXTURE


def entries():
    return jamiusul.parse(JAMIUSUL_FIXTURE.read_text(encoding="utf-8"))


def test_parse_entries_and_codes():
    text = JAMIUSUL_FIXTURE.read_text(encoding="utf-8")
    es = entries()
    heads = re.findall(r"^### \| (\d+)(?: ms\d+)? *-", text, flags=re.M)
    assert [e["number"] for e in es] == [int(h) for h in heads]
    # kitap kodları kaynaktaki ilk parantezden
    for e in es:
        m = re.search(r"\(([خمدتسط ]*)\)", e["text"][:80])
        assert e["codes"] == (m.group(1).split() if m else None)
    # konu yolu: harf > kitap > ...
    assert es[0]["path"][0][0] == 1 and es[0]["path"][1][0] == 2


def test_gharib_excluded():
    text = JAMIUSUL_FIXTURE.read_text(encoding="utf-8")
    assert "[شرح الغريب]" in text
    # garîb bölümünün ilk satırı hiçbir madde metninde geçmemeli
    block = text.split("### | [شرح الغريب]", 1)[1]
    first = next(l for l in block.splitlines() if l.startswith("# ") and len(l) > 20)
    snippet = jamiusul.clean_line(first)[:30]
    assert all(snippet not in e["text"] for e in entries())


def test_db_tree_links_and_titles(db_path):
    c = sqlite3.connect(db_path)
    es = entries()
    n = c.execute("""SELECT COUNT(*) FROM hadiths h JOIN collections k ON k.id=h.collection_id
                     WHERE k.slug='jamiusul'""").fetchone()[0]
    assert n == len(es)
    # madde metni kaynakla birebir
    got = dict(c.execute("""SELECT n.value, t.text FROM hadith_numbers n JOIN hadith_texts t ON t.hadith_id=n.hadith_id
                            WHERE n.scheme='openiti.jamiusul'"""))
    assert all(got[str(e["number"])] == e["text"] for e in es)
    # bağlantılar yalnızca kodlu kitaplara ve hesaplanmış
    for a, rel, note in c.execute("""SELECT n.value, l.relation, l.note FROM hadith_links l
                                     JOIN hadith_numbers n ON n.hadith_id=l.hadith_id_a AND n.scheme='openiti.jamiusul'"""):
        e = next(x for x in es if str(x["number"]) == a)
        book = rel.split("_", 1)[1]
        n = json.loads(note)
        assert n["computed"] is True
        assert n.get("outside_codes") or book in [jamiusul.CODE_BOOKS[x] for x in e["codes"]]
    # başlık çevirisi işaretli
    rows = c.execute("""SELECT s.name_tr, s.name_tr_source FROM sections s JOIN collections k ON k.id=s.collection_id
                        WHERE k.slug='jamiusul' AND s.level=2""").fetchall()
    assert rows and all(tr and src == "proje çevirisi" for tr, src in rows)


def test_idempotent(db_path, monkeypatch):
    from tests.conftest import fake_openiti_fetch
    monkeypatch.setattr(jamiusul, "fetch", fake_openiti_fetch)
    c = sqlite3.connect(db_path)
    q = "SELECT (SELECT COUNT(*) FROM hadiths), (SELECT COUNT(*) FROM hadith_links), (SELECT COUNT(*) FROM sections)"
    before = c.execute(q).fetchone()
    jamiusul.run(db_path, log=lambda *a: None)[0].close()
    assert c.execute(q).fetchone() == before


def test_topic_pages(db_path, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    monkeypatch.setenv("HADIS_DB", str(db_path))
    monkeypatch.setenv("HADIS_USER_DB", str(tmp_path / "u.db"))
    monkeypatch.delenv("HADIS_WEB_PASSWORD", raising=False)
    monkeypatch.delenv("HADIS_API_KEY", raising=False)
    from hadis.api import app
    web = TestClient(app)
    r = web.get("/konular")
    assert r.status_code == 200 and "İman ve İslam" in r.text
    kid = re.search(r'href="/konu/(\d+)"', r.text).group(1)
    assert web.get(f"/konu/{kid}").status_code == 200
    r = web.get(f"/konu/{kid}/oku?i=2")
    assert r.status_code == 200
    from markupsafe import escape
    assert str(escape(entries()[1]["text"])) in r.text
    assert "2 / " in web.get("/konular").text


def test_topic_search(db_path, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    monkeypatch.setenv("HADIS_DB", str(db_path))
    monkeypatch.setenv("HADIS_USER_DB", str(tmp_path / "u.db"))
    monkeypatch.delenv("HADIS_WEB_PASSWORD", raising=False)
    monkeypatch.delenv("HADIS_API_KEY", raising=False)
    from hadis import topics
    from hadis.api import app
    from hadis.normalize import normalize
    # başlıkta arama (Türkçe proje çevirisi)
    r = topics.search("İman", "tr")
    assert any("İman" in (t["name_tr"] or "") for t in r["titles"])
    # Arapça madde metninde arama: kaynaktaki bir kelimeyle
    e = entries()[0]
    word = max(normalize(e["text"], "ar").split(), key=len)
    r = topics.search(word, "ar")
    assert r["total"] >= 1 and any(x["number"] == str(e["number"]) for x in r["entries"])
    web = TestClient(app)
    page = web.get("/konular", params={"q": word, "lang": "ar"})
    assert page.status_code == 200 and "Maddeler (" in page.text
