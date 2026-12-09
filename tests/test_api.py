from tests.conftest import source_hadith


def test_collections(client):
    r = client.get("/collections")
    assert r.status_code == 200
    by = {c["slug"]: c for c in r.json()}
    assert set(by) == {"bukhari", "abudawud", "nasai", "tajrid-sarih", "jam-sahihayn", "jamiusul", "hadeethenc"}
    assert by["bukhari"]["hadith_count"] == 13
    assert by["bukhari"]["languages"] == ["ar", "tr"]
    assert {e["code"] for e in by["bukhari"]["editions"]} == {"ara-bukhari", "ara-bukhari1", "tur-bukhari"}


def test_sections(client):
    r = client.get("/collections/abudawud/sections")
    assert r.status_code == 200
    assert any(s["hadith_count"] == 12 for s in r.json())
    assert client.get("/collections/yok/sections").status_code == 404


def test_get_hadith(client):
    r = client.get("/collections/abudawud/hadiths/3")
    assert r.status_code == 200
    d = r.json()
    texts = {t["edition"]: t["text"] for t in d["texts"]}
    for code in ("ara-abudawud", "ara-abudawud1", "tur-abudawud"):
        assert texts[code] == source_hadith(code, "3")["text"]
    src_grades = source_hadith("ara-abudawud", "3")["grades"]
    assert [(g["scholar"], g["grade"]) for g in d["grades"]] == [(g["name"], g["grade"]) for g in src_grades]
    assert all(t["source"] == "fawazahmed0" and t["version"] == "1" for t in d["texts"])


def test_decimal_number_and_scheme(client):
    assert client.get("/collections/bukhari/hadiths/402.2").json()["number"] == "402.2"
    ref = client.get("/collections/abudawud/hadiths/3").json()["numbers"]["fawaz.reference"]
    r = client.get("/collections/abudawud/hadiths/" + ref, params={"scheme": "fawaz.reference"})
    assert r.status_code == 200 and r.json()["number"] == "3"
    assert client.get("/collections/bukhari/hadiths/999999").status_code == 404


def test_missing_text_reported(client):
    d = client.get("/collections/bukhari/hadiths/5710").json()
    assert {"edition": "ara-bukhari", "issue": "empty_text"} in d["missing_texts"]


def test_section_pagination(client):
    sec = next(s for s in client.get("/collections/abudawud/sections").json() if s["hadith_count"])
    url = f"/collections/abudawud/sections/{sec['number']}/hadiths"
    p1 = client.get(url, params={"per_page": 5}).json()
    p3 = client.get(url, params={"per_page": 5, "page": 3}).json()
    assert p1["total"] == 12
    assert [h["number"] for h in p1["items"]] == ["1", "2", "3", "4", "5"]
    assert [h["number"] for h in p3["items"]] == ["11", "12"]


def _word(code, number, lang):
    # Kaynak metinden uzunca bir kelime seç (aranacak kelimeyi elle yazmıyoruz).
    from hadis.normalize import normalize
    words = sorted(normalize(source_hadith(code, number)["text"], lang).split(), key=len, reverse=True)
    return words[0].strip(".,:;\"'()")


def test_search_arabic_plain_query(client):
    # Harekesiz baskıdaki kelimeyle arama, harekeli metni bulmalı.
    w = _word("ara-abudawud1", "5", "ar")
    r = client.get("/search", params={"q": w, "lang": "ar"})
    assert r.status_code == 200
    assert ("abudawud", "5") in {(h["collection"]["slug"], h["number"]) for h in r.json()["items"]}


def test_search_turkish_with_filters(client):
    w = _word("tur-abudawud", "2", "tr")
    r = client.get("/search", params={"q": w.upper(), "lang": "tr", "collection": "abudawud"})
    assert r.status_code == 200 and r.json()["total"] >= 1
    assert all(h["collection"]["slug"] == "abudawud" for h in r.json()["items"])
    cat = client.get("/collections/abudawud/hadiths/2").json()["grades"][0]["category"]
    r2 = client.get("/search", params={"q": w, "lang": "tr", "grade": cat})
    assert all(any(g["category"] == cat for g in h["grades"]) for h in r2.json()["items"])
    assert client.get("/search", params={"q": w, "grade": "yanlis"}).status_code == 422


def test_random(client):
    r = client.get("/random", params={"collection": "nasai"})
    assert r.status_code == 200 and r.json()["collection"]["slug"] == "nasai"
    for _ in range(10):
        d = client.get("/random", params={"grade": "sahih"}).json()
        assert any(g["category"] == "sahih" for g in d["grades"]) or d["collection_grade"]["category"] == "sahih"
    assert client.get("/random", params={"collection": "bukhari", "grade": "zayif"}).status_code == 404


def test_sahihayn_collection_grade(client):
    # Buhârî'de kaynakta derece yok; koleksiyon düzeyinde sahih kabul edilir (proje kararı).
    d = client.get("/collections/bukhari/hadiths/1").json()
    assert d["grades"] == []
    assert d["collection_grade"]["category"] == "sahih"
    assert client.get("/collections/abudawud/hadiths/1").json()["collection_grade"] is None
    r = client.get("/random", params={"collection": "bukhari", "grade": "sahih"})
    assert r.status_code == 200 and r.json()["collection"]["slug"] == "bukhari"
    w = _word("tur-bukhari", "1", "tr")
    r = client.get("/search", params={"q": w, "lang": "tr", "collection": "bukhari", "grade": "sahih"})
    assert r.json()["total"] >= 1
    # Âlim filtresi varken koleksiyon düzeyi kabul uygulanmaz
    r = client.get("/random", params={"collection": "bukhari", "grade": "sahih", "scholar": "Al-Albani"})
    assert r.status_code == 404


def test_api_key(client, monkeypatch):
    monkeypatch.setenv("HADIS_API_KEY", "test-anahtar")
    assert client.get("/collections").status_code == 401
    assert client.get("/collections", headers={"X-API-Key": "yanlis"}).status_code == 401
    assert client.get("/collections", headers={"X-API-Key": "test-anahtar"}).status_code == 200
    assert client.get("/health").status_code == 200
