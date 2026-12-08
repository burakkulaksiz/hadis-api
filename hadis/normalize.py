"""Arama için türetilmiş alanlar. Kaynak metni asla değiştirmez; yeni string döner."""
import re
import unicodedata

# Harekeler, Kur'an işaretleri, üstün elif, tatvil
_AR_MARKS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")
_AR_MAP = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ى": "ي", "ئ": "ي", "ؤ": "و", "ة": "ه",
})
_TR_MAP = str.maketrans({
    "ı": "i", "ş": "s", "ğ": "g", "ü": "u", "ö": "o", "ç": "c",
    "â": "a", "î": "i", "û": "u", "’": "'", "‘": "'",
})
_SPACES = re.compile(r"\s+")


def normalize_arabic(text: str) -> str:
    t = _AR_MARKS.sub("", text or "")
    t = t.translate(_AR_MAP)
    return _SPACES.sub(" ", t).strip()


def turkish_lower(text: str) -> str:
    return (text or "").replace("I", "ı").replace("İ", "i").lower()


def normalize_turkish(text: str) -> str:
    t = turkish_lower(text).translate(_TR_MAP)
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    return _SPACES.sub(" ", t).strip()


def normalize(text: str, language: str) -> str:
    if language == "ar":
        return normalize_arabic(text)
    if language == "tr":
        return normalize_turkish(text)
    return _SPACES.sub(" ", (text or "").lower()).strip()


GRADE_CATEGORIES = ("sahih", "hasen", "zayif", "mevzu", "diger")


def grade_category(grade: str) -> str:
    """Serbest metin dereceyi kaba kategoriye çevirir (türetilmiş alan).

    Kurallar (sıra önemli):
    - mawdu/fabricated/batil -> mevzu
    - da'if/weak/munkar/shadh/matruk/malool/munqati -> zayif
    - sahih geçiyorsa (Hasan Sahih, Sahih Lighairihi dahil) -> sahih
    - hasan geçiyorsa (Isnaad Hasan, Hasan Lighairihi dahil) -> hasen
    - diğerleri -> diger
    """
    g = unicodedata.normalize("NFKD", (grade or "").lower())
    g = "".join(c for c in g if not unicodedata.combining(c))
    g = re.sub(r"[`'’‘ʿʾ]", "", g)
    if re.search(r"mawdu|maudu|mawdoo|fabricat|\bbatil|\bbaatil|موضوع|باطل", g):
        return "mevzu"
    if re.search(r"\bda(i|e|ee|ii|ei|eei)f|dhaif|weak|munkar|shadh|shaadh|matruk|matrook|malool|maalool|maloul|munqati|ضعيف|منكر", g):
        return "zayif"
    if re.search(r"sahih|saheeh|sahee|صحيح", g):
        return "sahih"
    if re.search(r"hasan|حسن", g):
        return "hasen"
    return "diger"
