"""Test fixture'larını gerçek kaynak dosyalardan kesit alarak üretir (veri elle yazılmaz).

Önce import çalışmış olmalı (data/raw önbelleği). Kullanım: uv run python scripts/make_fixtures.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from hadis.importers.fawaz import RAW_DIR, edition_specs, fetch, num_str  # noqa: E402

OUT = ROOT / "tests" / "fixtures" / "fawazahmed0" / "1"

# kitap -> alınacak hadis numaraları (bölüm sınırları ve kenar durumlar)
PICK = {
    "bukhari": lambda n: n <= 10 or n in (402.2, 403, 5710),     # ondalıklı no, boş Arapça metin
    "abudawud": lambda n: n <= 12,                                # çok âlimli dereceler
    "nasai": lambda n: n <= 6,                                    # boş Türkçe metinler
}


def main():
    editions = json.loads(fetch("editions")[0])
    subset = {}
    for book, pick in PICK.items():
        subset[book] = editions[book]
        keep_sections = set()
        for code, _, _ in edition_specs(book):
            src = json.loads(fetch(f"editions/{code}")[0])
            hs = [h for h in src["hadiths"] if pick(float(h["hadithnumber"]))]
            md = src["metadata"]
            for num, det in md["section_details"].items():
                if any(det["hadithnumber_first"] <= float(h["hadithnumber"]) <= det["hadithnumber_last"] for h in hs):
                    keep_sections.add(num)
            meta = {"name": md["name"],
                    "sections": {k: v for k, v in md["sections"].items() if k in keep_sections},
                    "section_details": {k: v for k, v in md["section_details"].items() if k in keep_sections}}
            p = OUT / "editions" / f"{code}.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"metadata": meta, "hadiths": hs}, ensure_ascii=False, indent=1), encoding="utf-8")
            print(code, [num_str(h["hadithnumber"]) for h in hs])
    (OUT / "editions.json").write_text(json.dumps(subset, ensure_ascii=False, indent=1), encoding="utf-8")
    tajrid_fixture()
    humaydi_fixture()
    jamiusul_fixture()


def jamiusul_fixture():
    """Câmiu'l-Usûl'ün başı (başlık hiyerarşisi, ilk maddeler, garîb bölümleri): gerçek dosyadan kesit."""
    from hadis.importers import openiti_jamiusul as j
    from hadis.importers.openiti_common import fetch as ofetch
    raw, cache = ofetch(j.REPO, j.COMMIT, j.PATH)
    lines = raw.decode("utf-8").splitlines(keepends=True)
    end = next(i for i, l in enumerate(lines) if l.startswith("### | 9 -"))
    out = ROOT / "tests" / "fixtures" / "openiti" / cache.name
    out.write_text("".join(lines[:end]), encoding="utf-8")
    print("jamiusul fixture:", out.name, end, "satır")


def humaydi_fixture():
    """Humeydî dosyasının başı (ilk maddeler, iki kategori): gerçek dosyadan kesit."""
    from hadis.importers import openiti_humaydi as h
    from hadis.importers.openiti_common import fetch as ofetch
    raw, cache = ofetch(h.REPO, h.COMMIT, h.PATH)
    lines = raw.decode("utf-8").splitlines(keepends=True)
    end = next(i for i, l in enumerate(lines) if l.startswith("### | 13 -"))
    out = ROOT / "tests" / "fixtures" / "openiti" / cache.name
    out.write_text("".join(lines[:end]), encoding="utf-8")
    print("humaydi fixture:", out.name, end, "satır")


def tajrid_fixture():
    """Tecrîd dosyasının başı (başlık + ilk maddeler, bir zevâid dahil): gerçek dosyadan kesit."""
    from hadis.importers import openiti_tajrid as t
    lines = t.fetch().decode("utf-8").splitlines(keepends=True)
    end = next(i for i, l in enumerate(lines) if l.startswith("### | 8 -"))
    out = ROOT / "tests" / "fixtures" / "openiti" / t.RAW.name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(lines[:end]), encoding="utf-8")
    print("tajrid fixture:", out.name, end, "satır")


if __name__ == "__main__":
    main()
