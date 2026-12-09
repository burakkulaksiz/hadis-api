import io
import re
import sqlite3
import zipfile
from pathlib import Path

FIX = next((Path(__file__).parent / "fixtures" / "hadeethenc").glob("*/hadeethenc-tr.zip"))


def source():
    with zipfile.ZipFile(FIX) as zf:
        data = zf.read("tr.sqlite")
    p = FIX.parent / "_t.sqlite"
    p.write_bytes(data)
    c = sqlite3.connect(p)
    c.row_factory = sqlite3.Row
    return c


def test_import_verbatim_with_version(db_path):
    src = source()
    db = sqlite3.connect(db_path)
    version = FIX.parent.name
    hads = src.execute("SELECT * FROM hadeeths").fetchall()
    assert hads
    got = dict(db.execute("""SELECT n.value, t.text FROM hadith_numbers n JOIN hadith_texts t ON t.hadith_id=n.hadith_id
                             JOIN editions e ON e.id=t.edition_id WHERE n.scheme='hadeethenc.id' AND e.code='hadeethenc-tr'"""))
    assert all(got[str(h["id"])] == h["hadeeth"] for h in hads)
    vers = {r[0] for r in db.execute("SELECT version FROM editions WHERE code LIKE 'hadeethenc-%'")}
    assert vers == {version}
    # konu üyelikleri kaynakla aynı
    n_src = src.execute("SELECT COUNT(*) FROM category_hadeeth").fetchone()[0]
    n_db = db.execute("""SELECT COUNT(*) FROM section_members m JOIN sections s ON s.id=m.section_id
                         JOIN collections c ON c.id=s.collection_id WHERE c.slug='hadeethenc'""").fetchone()[0]
    assert n_src == n_db
    # kategori başlıkları kaynaktan (Türkçe), işaretli
    rows = db.execute("""SELECT s.name_tr, s.name_tr_source FROM sections s JOIN collections c ON c.id=s.collection_id
                         WHERE c.slug='hadeethenc'""").fetchall()
    assert rows and all(src_ == "kaynak" for _, src_ in rows)


def test_hadeethenc_pages(db_path, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    monkeypatch.setenv("HADIS_DB", str(db_path))
    monkeypatch.setenv("HADIS_USER_DB", str(tmp_path / "u.db"))
    monkeypatch.delenv("HADIS_WEB_PASSWORD", raising=False)
    monkeypatch.delenv("HADIS_API_KEY", raising=False)
    from hadis.api import app
    web = TestClient(app)
    r = web.get("/konular", params={"tasnif": "hadeethenc"})
    assert r.status_code == 200
    kid = re.search(r'href="/konu/(\d+)"', r.text).group(1)
    r = web.get(f"/konu/{kid}/oku?i=1")
    assert r.status_code == 200 and "HadeethEnc.com" in r.text and "Şerh ve faydalar" in r.text
    num = re.search(r'/isaret/hadeethenc/(\d+)', r.text).group(1)
    assert web.post(f"/isaret/hadeethenc/{num}").status_code == 200
    assert "HadeethEnc" in web.get("/isaretler").text


def test_link_attribution_parsing():
    from hadis.importers.link_hadeethenc import attribution_books
    assert attribution_books("Muttefekun Aleyh") == {"bukhari", "muslim"}
    assert attribution_books("Ebû Dâvûd ve Tirmizî rivayet etmiştir") == {"abudawud", "tirmidhi"}
    assert attribution_books("Ahmed rivayet etmiştir") == set()


def test_links_are_computed_and_unique_per_hadith(db_path):
    import json as _json
    db = sqlite3.connect(db_path)
    rows = db.execute("SELECT hadith_id_a, note FROM hadith_links WHERE relation='hadeethenc_jamiusul'").fetchall()
    assert len({a for a, _ in rows}) == len(rows)  # her HadeethEnc hadisi en fazla bir maddeye
    assert all(_json.loads(n)["computed"] for _, n in rows)


def test_hadeethenc_single_page(db_path, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    monkeypatch.setenv("HADIS_DB", str(db_path))
    monkeypatch.setenv("HADIS_USER_DB", str(tmp_path / "u.db"))
    monkeypatch.delenv("HADIS_WEB_PASSWORD", raising=False)
    monkeypatch.delenv("HADIS_API_KEY", raising=False)
    from hadis.api import app
    web = TestClient(app)
    num = source().execute("SELECT id FROM hadeeths LIMIT 1").fetchone()[0]
    assert web.get(f"/hadeethenc/{num}").status_code == 200
    assert web.get("/hadeethenc/999999999").status_code == 404
