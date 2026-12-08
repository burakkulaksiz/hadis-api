from hadis.normalize import grade_category, normalize_arabic, normalize_turkish
from tests.conftest import load, source_hadith


def test_arabic_normalized_matches_plain_edition_words():
    # Harekeli metnin normalize hali, kaynağın harekesiz baskısındaki kelimeleri içermeli.
    vocal = source_hadith("ara-bukhari", "1")["text"]
    plain = source_hadith("ara-bukhari1", "1")["text"]
    norm_words = set(normalize_arabic(vocal).split())
    plain_words = set(normalize_arabic(plain).split())
    assert len(norm_words & plain_words) / len(plain_words) > 0.9


def test_turkish_folding():
    assert normalize_turkish("İSTANBUL Işık Âlim") == "istanbul isik alim"


def test_grade_categories_from_source():
    grades = {g["grade"] for h in load("ara-abudawud")["hadiths"] for g in h["grades"]}
    cats = {grade_category(g) for g in grades}
    assert cats <= {"sahih", "hasen", "zayif", "mevzu", "diger"}
    assert "sahih" in cats
