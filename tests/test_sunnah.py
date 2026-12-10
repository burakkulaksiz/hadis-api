import json
import sqlite3
from pathlib import Path

import pytest

from hadis import sunnah


@pytest.fixture
def small_list(tmp_path, monkeypatch):
    """Gerçek derlemenin biçiminde, test fixture'ındaki gerçek HadeethEnc hadislerine bağlı küçük liste."""
    real = json.loads(sunnah.DATA.read_text(encoding="utf-8"))
    fx = Path(__file__).parent / "fixtures" / "hadeethenc" / "1.71.0" / "hadeethenc-tr.sqlite"
    ids = [str(r[0]) for r in sqlite3.connect(fx).execute("SELECT id FROM hadeeths ORDER BY id LIMIT 2")]
    data = {**real, "items": [
        {"id": "s001", "cat": real["categories"][0]["id"], "title": "Test maddesi 1", "refs": [{"c": "hadeethenc", "n": ids[0]}]},
        {"id": "s002", "cat": real["categories"][1]["id"], "title": "Test maddesi 2", "refs": [{"c": "hadeethenc", "n": ids[1]}]},
    ]}
    p = tmp_path / "s.json"
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(sunnah, "DATA", p)
    sunnah._load.cache_clear()
    yield data
    sunnah._load.cache_clear()


def test_real_compilation_is_well_formed():
    d = json.loads(sunnah.DATA.read_text(encoding="utf-8"))
    cats = {c["id"] for c in d["categories"]}
    ids = [it["id"] for it in d["items"]]
    assert len(ids) == len(set(ids)) >= 300
    refs = [r["n"] for it in d["items"] for r in it["refs"]]
    assert len(refs) == len(set(refs))
    for it in d["items"]:
        assert it["cat"] in cats and it["title"] and it["refs"]


def test_pages_and_toggle(client, small_list, tmp_path, monkeypatch):
    monkeypatch.setenv("HADIS_USER_DB", str(tmp_path / "u.db"))
    r = client.get("/sunnet")
    assert r.status_code == 200 and "Günün sünneti" in r.text and "0 <span" in r.text
    r = client.get(f"/sunnet/k/{small_list['items'][0]['cat']}")
    assert r.status_code == 200 and "Test maddesi 1" in r.text and "Arapça ve şerh" in r.text
    r = client.post("/sunnet/s001/uygula")
    assert "✓ Uyguluyorum" in r.text
    assert "1 <span" in client.get("/sunnet").text
    assert client.get("/export/userdata").json()["sunnah_practice"][0]["item_id"] == "s001"
    assert "✓" not in client.post("/sunnet/s001/uygula").text
    assert client.post("/sunnet/s999/uygula").status_code == 404
    assert client.get("/sunnet/k/yok").status_code == 404
