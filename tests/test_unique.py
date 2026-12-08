import re
import sqlite3

import hadis.importers.openiti_humaydi as humaydi
from tests.conftest import HUMAYDI_FIXTURE, load


def test_humaydi_parse_matches_headings():
    text = HUMAYDI_FIXTURE.read_text(encoding="utf-8")
    entries = humaydi.parse(text)
    heads = re.findall(r"^### \| (\d+)(?: ms\d+)? *- *$", text, flags=re.M)
    assert [e["number"] for e in entries] == [int(h) for h in heads]
    cats = {e["category"] for e in entries}
    assert {"both", "bukhari"} <= cats


def test_humaydi_links_only_to_category_books(db_path):
    c = sqlite3.connect(db_path)
    rows = c.execute("""SELECT l.relation, json_extract(l.note, '$.category'), json_extract(l.note, '$.computed')
                        FROM hadith_links l WHERE l.relation LIKE 'humaydi_%'""").fetchall()
    for rel, cat, computed in rows:
        assert computed == 1
        assert rel.split("_")[1] in humaydi.CATEGORY_BOOKS[cat]


def test_takhrij_links_follow_source(db_path):
    c = sqlite3.connect(db_path)
    src = {}
    for h in load("ara-abudawud")["hadiths"]:
        refs = [n for g in h["grades"] for n in re.findall(r"Sahih Bukhari\s*\((\d+)", g["grade"])]
        src[str(h["hadithnumber"])] = set(refs)
    bukhari_in_db = {r[0] for r in c.execute(
        """SELECT n.value FROM hadith_numbers n JOIN collections k ON k.id=n.collection_id
           WHERE k.slug='bukhari' AND n.scheme='fawaz.hadithnumber'""")}
    got = {}
    for a, b in c.execute(
            """SELECT na.value, nb.value FROM hadith_links l
               JOIN hadith_numbers na ON na.hadith_id=l.hadith_id_a AND na.scheme='fawaz.hadithnumber'
               JOIN hadith_numbers nb ON nb.hadith_id=l.hadith_id_b AND nb.scheme='fawaz.hadithnumber'
               JOIN collections k ON k.id=na.collection_id
               JOIN hadiths hb ON hb.id=l.hadith_id_b JOIN collections kb ON kb.id=hb.collection_id
               WHERE l.relation='takhrij' AND k.slug='abudawud' AND kb.slug='bukhari'"""):
        got.setdefault(a, set()).add(b)
    for num, refs in src.items():
        assert got.get(num, set()) == refs & bukhari_in_db


def test_read_unique_abudawud_excludes_linked(client, db_path):
    c = sqlite3.connect(db_path)
    linked = {r[0] for r in c.execute(
        """SELECT n.value FROM hadith_links l JOIN hadith_numbers n ON n.hadith_id=l.hadith_id_a
           AND n.scheme='fawaz.hadithnumber' WHERE l.relation='takhrij'""")}
    d = client.get("/read/unique", params={"collection": "abudawud", "per_page": 100}).json()
    shown = {i["hadith"]["number"] for i in d["items"]}
    assert shown and not (shown & linked)
    assert d["total"] == 12 - len(linked & {str(i) for i in range(1, 13)})
    assert "Zubair" in d["basis"]


def test_read_unique_summary_and_validation(client):
    s = {x["collection"]: x for x in client.get("/read/unique/summary").json()}
    assert s["bukhari"]["unique"] >= 1 and s["nasai"]["unique"] == s["nasai"]["total"]
    assert client.get("/read/unique", params={"collection": "yok"}).status_code == 422
