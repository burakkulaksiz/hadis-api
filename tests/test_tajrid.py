import re
import sqlite3

import hadis.importers.openiti_tajrid as tajrid
from tests.conftest import TAJRID_FIXTURE


def source_entries():
    return tajrid.parse(TAJRID_FIXTURE.read_text(encoding="utf-8"))


def test_parse_matches_source_headings():
    text = TAJRID_FIXTURE.read_text(encoding="utf-8")
    headings = re.findall(r"^### \| (\d+)(?: ms\d+)? *- *$", text, flags=re.M)
    entries = source_entries()
    assert [e["number"] for e in entries] == [int(h) for h in headings]
    assert sum(len(e["zawaid"]) for e in entries) == text.count("زوائد الضياء")


def test_links_use_source_reference(db_path):
    c = sqlite3.connect(db_path)
    for e in source_entries():
        nums = tajrid.ref_numbers(e["refs"])
        got = [r[0] for r in c.execute(
            """SELECT b.value FROM hadith_numbers a JOIN hadith_links l ON l.hadith_id_a = a.hadith_id
               JOIN hadith_numbers b ON b.hadith_id = l.hadith_id_b AND b.scheme = 'fawaz.hadithnumber'
               WHERE a.scheme = 'openiti.tajrid' AND a.value = ? AND l.relation = 'abridgement_of'""",
            (str(e["number"]),))]
        # fixture'da yalnızca kesitteki Buhârî numaraları var; bulunanlar kaynakla aynı olmalı
        assert set(got) <= set(nums)


def test_idempotent(db_path):
    c = sqlite3.connect(db_path)
    q = "SELECT (SELECT COUNT(*) FROM hadiths), (SELECT COUNT(*) FROM hadith_links), (SELECT MAX(id) FROM hadiths)"
    before = c.execute(q).fetchone()
    tajrid.run(db_path, log=lambda *a: None)[0].close()
    assert c.execute(q).fetchone() == before


def test_read_unique(client):
    entries = source_entries()
    r = client.get("/read/unique", params={"per_page": 100})
    assert r.status_code == 200
    d = r.json()
    assert d["total"] == len(entries)
    first = d["items"][0]
    assert first["tajrid"]["number"] == str(entries[0]["number"])
    assert first["tajrid"]["text"] == entries[0]["text"]
    assert first["tajrid"]["source"] == "openiti" and first["tajrid"]["version"] == tajrid.COMMIT
    assert first["hadith"]["collection"]["slug"] == "bukhari"
    assert first["hadith"]["number"] == tajrid.ref_numbers(entries[0]["refs"])[0]
    z = client.get("/read/unique", params={"per_page": 100, "include_zawaid": True}).json()
    assert z["total"] == len(entries) + sum(len(e["zawaid"]) for e in entries)
    assert any(i["tajrid"]["zawaid"] for i in z["items"])
