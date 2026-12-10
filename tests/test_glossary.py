from hadis import glossary


def ids(text):
    return [t["id"] for t in glossary.find(text)]


def test_find_grade_badges():
    assert ids("Al-Albani: Hasan Sahih") == ["albani", "hasen-sahih"]
    assert ids("Zubair Ali Zai: Isnaad Hasan") == ["zubair", "isnadi-sahih"]
    assert ids("Very Daif Isnaad") == ["zayif-ceddan"]
    assert ids("Mauquf Sahih") == ["mevkuf", "sahih"]


def test_all_see_refs_exist():
    for t in glossary.all_terms():
        assert t["category"] in glossary.categories()
        for s in t["see"]:
            assert glossary.get(s), (t["id"], s)


def test_term_sheet(client):
    r = client.get("/terim", params={"q": "Al-Albani: Sahih"})
    assert r.status_code == 200 and "Elbânî" in r.text and "Sahih" in r.text
    r = client.get("/terim", params={"id": "muttefekun-aleyh"})
    assert r.status_code == 200 and "proje açıklaması" in r.text
    assert "açıklama yok" in client.get("/terim", params={"q": "zzz"}).text


def test_terms_pages(client):
    assert client.get("/terimler").status_code == 200
    r = client.get("/terimler/mursel")
    assert r.status_code == 200 and "Beykûniyye'de" in r.text
    assert client.get("/terimler/yok-boyle").status_code == 404


def test_usul_page(client, db_path):
    r = client.get("/usul")
    assert r.status_code == 200
    assert r.text.count('class="card bg-base-100 shadow-sm mb-3') == 34
    assert "Yapay zekâ tercümesi" in r.text or "yapay zekâ tercümesidir" in r.text
