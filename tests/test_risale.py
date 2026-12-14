import json
import sqlite3

import hadis.importers.risale as risale_imp
from tests.conftest import RISALE_FIXTURE
from tests.test_web import login, web  # noqa: F401

DATA = json.loads(RISALE_FIXTURE.read_text(encoding="utf-8"))
Q = {q["id"]: q for q in DATA["quotes"]}
NIYYAT = "barla-lahikasi:505:0"   # "innema'l-a'mâlü bi'n-niyyât" -> Buhârî 1
SALAT = "sozler:135:0"            # bizim kitaplarda bu lafızla yok
KAYNAK = next(q["id"] for q in DATA["quotes"] if q["basis"] == "kaynak")


def test_import_keeps_texts_and_provenance(db_path):
    c = sqlite3.connect(db_path)
    rows = c.execute("""SELECT n.value, e.code, t.text FROM hadith_numbers n JOIN hadith_texts t ON t.hadith_id = n.hadith_id
                        JOIN editions e ON e.id = t.edition_id WHERE n.scheme = 'risale.id'""").fetchall()
    got = {(v, code): text for v, code, text in rows}
    assert {v for v, _ in got} == set(Q)
    for qid, q in Q.items():
        assert got[(qid, "erisale-ar")] == q["ar"]          # kaynak metin değiştirilmez
        assert got[(qid, "erisale-meal")] == q["meal"]
        assert json.loads(got[(qid, "erisale-baglam")]) == q["context"]
    src = c.execute("""SELECT s.code, e.version FROM editions e JOIN sources s ON s.id = e.source_id
                       WHERE e.code = 'erisale-ar'""").fetchone()
    assert src == ("erisale", DATA["fetched"])


def test_match_is_computed_and_recorded(db_path):
    c = sqlite3.connect(db_path)
    links = c.execute("""SELECT n.value, c2.slug, n2.value, l.note FROM hadith_links l
                         JOIN hadith_numbers n ON n.hadith_id = l.hadith_id_a AND n.scheme = 'risale.id'
                         JOIN hadiths h ON h.id = l.hadith_id_b JOIN collections c2 ON c2.id = h.collection_id
                         JOIN hadith_numbers n2 ON n2.hadith_id = h.id AND n2.scheme = 'fawaz.hadithnumber'
                         WHERE l.relation = 'risale_quote'""").fetchall()
    assert [(a, b, n) for a, b, n, _ in links] == [(NIYYAT, "bukhari", "1")]
    note = json.loads(links[0][3])
    assert note["computed"] and note["method"] == risale_imp.METHOD and note["ref_agrees"]


def test_import_idempotent(db_path):
    c = sqlite3.connect(db_path)
    q = "SELECT (SELECT COUNT(*) FROM hadith_texts), (SELECT COUNT(*) FROM hadith_links), (SELECT COUNT(*) FROM hadiths)"
    before = c.execute(q).fetchone()
    mp = __import__("pytest").MonkeyPatch()
    mp.setattr(risale_imp, "DATA", RISALE_FIXTURE)
    risale_imp.run(db_path, log=lambda *a: None)[0].close()
    mp.undo()
    assert c.execute(q).fetchone() == before


def test_not_in_search_random_or_collections(client, db_path):
    c = sqlite3.connect(db_path)  # metin FTS'te var, ama hadis aramasında çıkmamalı
    assert c.execute("""SELECT COUNT(*) FROM texts_fts f JOIN hadith_texts t ON t.id = f.rowid
                        JOIN hadith_numbers n ON n.hadith_id = t.hadith_id AND n.value = ?
                        WHERE texts_fts MATCH 'عماد'""", (SALAT,)).fetchone()[0] == 1
    slugs = [x["slug"] for x in client.get("/collections").json()]
    assert "risale" not in slugs
    r = client.get("/search", params={"q": "عماد", "lang": "ar"}).json()
    assert all(h["collection"]["slug"] != "risale" for h in r["items"])
    for _ in range(10):
        assert client.get("/random").json()["collection"]["slug"] != "risale"


def test_pages(web):  # noqa: F811
    login(web)
    r = web.get("/risale")
    assert r.status_code == 200 and "Barla Lahikası" in r.text
    r = web.get("/risale/k/sozler")
    assert r.status_code == 200
    assert Q[SALAT]["meal"] in r.text and "kaynaklarımızda eşleşmedi" in r.text
    assert Q[KAYNAK]["meal"] in r.text and "\"hadis\" diye işaretlememiş" in r.text
    assert web.get("/risale/k/yok").status_code == 404
    r = web.get("/risale/k/barla-lahikasi")
    assert "/hadis/bukhari/1" in r.text and Q[NIYYAT]["url"] in r.text
    r = web.get("/risale/bagli/bukhari/1")
    assert r.status_code == 200 and Q[NIYYAT]["meal"] in r.text
    assert Q[NIYYAT]["meal"] not in web.get("/risale/bagli/bukhari/2").text
    r = web.get("/hadis/bukhari/1")
    assert r.status_code == 200 and "/risale/bagli/bukhari/1" in r.text
