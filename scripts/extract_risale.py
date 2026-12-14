"""erisale.com taramasından Risale-i Nur'daki hadis alıntılarını çıkarır → hadis/data/risale_hadisler.json

Girdi: tarayıcının kaydettiği blok JSON'ları (sitenin herkese açık sayfalarındaki SSR `initialBlocks`) ve
herkese açık içindekiler (toc-tr.json). Tam metin saklanmaz: yalnızca sitenin "hadis" olarak işaretlediği
Arapça alıntılar, sitenin meali ve kaynak notu ile alıntının geçtiği paragraf + bir önceki ve bir sonraki paragraf.
Kullanım: python scripts/extract_risale.py BLOK_DIZINI toc-tr.json
"""
import glob
import json
import sys
from datetime import date
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "hadis" / "data" / "risale_hadisler.json"
TEXT_TYPES = {"Paragraph", "CenteredParagraph", "Blockquote"}


def segments(node, out=None):
    """Blok içeriğini [["t", metin] | ["a", arapça, tür, meal, kaynak]] parçalarına çevirir."""
    out = [] if out is None else out
    if isinstance(node, dict):
        if node.get("type") == "Text":
            v = node.get("value", "")
            if "rtl" in node:
                r = node["rtl"]
                out.append(["a", v, r.get("type"), r.get("txn") or "", r.get("ref") or ""])
            elif out and out[-1][0] == "t":
                out[-1][1] += v
            else:
                out.append(["t", v])
        else:
            for c in node.get("children", []):
                segments(c, out)
    return out


def main(block_dir, toc_path):
    toc = json.loads(Path(toc_path).read_text(encoding="utf-8"))
    books = {t["bookId"]: t["title"] for t in toc if t["level"] == 0}
    heads = {}
    for t in toc:
        if t["level"] >= 1:
            heads.setdefault(t["bookId"], []).append((t["blockIndex"], t["level"], t["title"], t.get("urlSegment") or ""))
    blocks = {}
    for f in glob.glob(str(Path(block_dir) / "*.json")):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        for b in d["blocks"] or []:
            blocks[(b["bookId"], b["blockIndex"])] = b["content"]
    order = list(books)
    keys = sorted(blocks, key=lambda k: (order.index(k[0]) if k[0] in order else 99, k[1]))
    page, quotes, seen_pages = {}, [], {}
    for i, (book, bi) in enumerate(keys):
        c = blocks[(book, bi)]
        if c["type"] == "PageNumber":
            page[book] = "".join(s[1] for s in segments(c))
            continue
        segs = segments(c)
        had = [s for s in segs if s[0] == "a" and s[2] == "hadis"]
        if not had:
            continue
        # bağlam: aynı kitapta önceki ve sonraki metin bloğu (başlık/sayfa no değil)
        def neighbour(step):
            j = i + step
            while 0 <= j < len(keys) and keys[j][0] == book:
                cc = blocks[keys[j]]
                if cc["type"] in TEXT_TYPES and (keys[j][1] - bi) * step <= 6:
                    return segments(cc)
                if cc["type"] not in TEXT_TYPES | {"PageNumber"}:
                    return None
                j += step
            return None
        path = [h for h in heads.get(book, []) if h[0] <= bi]
        trail = {}
        for h in path:
            trail = {k: v for k, v in trail.items() if k < h[1]}
            trail[h[1]] = h
        sec = [trail[k] for k in sorted(trail)]
        for n, s in enumerate(had):
            quotes.append({
                "id": f"{book}:{bi}:{n}",
                "book": book,
                "page": page.get(book),
                "section": [h[2] for h in sec],
                "url": f"https://www.erisale.com/tr/{book}/{sec[-1][3]}" if sec and sec[-1][3] else f"https://www.erisale.com/tr/{book}",
                "ar": s[1].strip(),
                "meal": s[3].strip(),
                "ref": "" if s[4] == "REF-YOK" else s[4].strip(),
                "context": [x for x in (neighbour(-1), segs, neighbour(1)) if x],
            })
    data = {
        "_note": ("Risale-i Nur'daki hadis alıntıları. Metin, meal ve kaynak notu erisale.com'dan (sitenin 'hadis' işareti); "
                  "yalnızca alıntı ve çevresindeki paragraflar saklanır, tam metin saklanmaz. Kişisel kullanım."),
        "source": "https://www.erisale.com",
        "fetched": date.today().isoformat(),
        "books": books,
        "blocks_seen": len(blocks),
        "quotes": quotes,
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"{len(blocks)} blok, {len(quotes)} hadis alıntısı")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
