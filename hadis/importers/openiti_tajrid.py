"""OpenITI: Zebîdî, et-Tecrîdü's-Sarîh (Buhârî'nin tekrarsız muhtasarı) içe aktarıcı.

Her madde kaynakta "(بخاري: N)" ile Buhârî numarasını verir; bağlantı bu numarayla kurulur.
Kaynak numarası değiştirilmez; metin örtüşmesi düşük olanlar raporlanır.
Tekrar çalıştırılabilir (idempotent). fawaz importu önce çalışmış olmalı.

Kullanım: python -m hadis.importers.openiti_tajrid [--db yol] [--refresh]
"""
import argparse
import hashlib
import json
import re
import urllib.request
from datetime import datetime, timezone

from hadis.db import ROOT, connect, init_schema
from hadis.normalize import normalize_arabic

SOURCE = {
    "code": "openiti",
    "name": "OpenITI: a Machine-Readable Corpus of Islamicate Texts",
    "url": "https://github.com/OpenITI",
    "license": "CC BY-NC-SA 4.0",
}
REPO = "0900AH"
COMMIT = "b8f9730ab8e2d06d3c99997088f4bad2a3cbb48f"   # sabitlenmiş sürüm
VERSION_URI = "0893IbnAhmadZaynDinSharji.TajridSarih.Shamela0096283-ara1"
PATH = f"data/0893IbnAhmadZaynDinSharji/0893IbnAhmadZaynDinSharji.TajridSarih/{VERSION_URI}"
URL = f"https://raw.githubusercontent.com/OpenITI/{REPO}/{COMMIT}/{PATH}"
RAW = ROOT / "data" / "raw" / "openiti" / COMMIT / f"{VERSION_URI}.txt"

COLLECTION = ("tajrid-sarih", "et-Tecrîdü's-Sarîh (Zebîdî)", "al-Tajrid al-Sarih (al-Zabidi)",
              "التجريد الصريح لأحاديث الجامع الصحيح")
TARGET = "bukhari"
LOW_OVERLAP = 0.3

HEAD = re.compile(r"^### \| (.*)$")
NUMBERED = re.compile(r"^(\d+)(?: ms\d+)? *- *$")
PAGE = re.compile(r"^\[ص: (?:ms\d+ )?\d+\]$")
ZAWAID_NOTE = "زوائد الضياء"
REF = re.compile(r"\(\s*بخاري\s*:\s*([^)]*)\)")
BARE_REF = re.compile(r"\((\d+(?:\s*[،,-]\s*\d+)*)\)")


def fetch(refresh=False):
    if RAW.exists() and not refresh:
        return RAW.read_bytes()
    req = urllib.request.Request(URL, headers={"User-Agent": "hadis-api-importer"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(data)
    return data


def clean_line(line):
    """mARkdown işaretlerini kaldırır (sayfa/ms kilometre taşları, satır devamı). Metin değişmez."""
    if line.startswith("# PageV") or line.startswith("# <div"):
        return None
    line = re.sub(r"^(# |~~)", "", line)
    line = re.sub(r" ?ms\d+ ?", " ", line)
    return line.strip()


def join(lines):
    return re.sub(r"\s+", " ", " ".join(x for x in lines if x)).strip()


def parse(text):
    """Maddeler: dict(number, section, text, refs, zawaid=[...], tail)"""
    body = text.split("#META#Header#End#", 1)[1]
    section, entries, cur = None, [], None
    for raw in body.splitlines():
        m = HEAD.match(raw)
        if m:
            h = m.group(1).strip()
            n = NUMBERED.match(h)
            if n:
                cur = {"number": int(n.group(1)), "section": section, "lines": []}
                entries.append(cur)
            elif h.startswith("كتاب") or (not PAGE.match(h) and ZAWAID_NOTE not in h and cur is None):
                section = re.sub(r" ?ms\d+ ?", " ", h).strip()
            elif not PAGE.match(h) and ZAWAID_NOTE not in h:
                # ara başlık (bab grubu): kitap değiştirmez, maddeye ait değil
                pass
            continue
        if cur is not None:
            line = clean_line(raw)
            if line is not None:
                cur["lines"].append((raw.startswith("# •"), raw.startswith("# "), line))
    out = []
    for e in entries:
        main, zaw, block = [], [], None
        for is_zaw_start, new_para, line in e["lines"]:
            if is_zaw_start:
                block = [line.lstrip("• ").strip()]
                zaw.append(block)
            elif block is not None and not new_para:
                block.append(line)
            else:
                block = None
                main.append(line)
        main_text = join(main)
        refs = REF.findall(main_text)
        tail = ""
        if refs:
            last = list(REF.finditer(main_text))[-1]
            tail = main_text[last.end():].strip()
            main_text = main_text[:last.end()].strip()
        zawaid = []
        for b in zaw:
            t = join(b)
            r = BARE_REF.search(t)
            zawaid.append({"text": t, "refs": [r.group(1)] if r else []})
        out.append({"number": e["number"], "section": e["section"], "text": main_text,
                    "refs": refs, "tail": tail, "zawaid": zawaid})
    return out


def ref_numbers(refs):
    nums = []
    for r in refs:
        nums += re.findall(r"\d+", re.sub(r"ms\d+", "", r))
    return nums


def run(db_path=None, refresh=False, log=print):
    raw = fetch(refresh)
    text = raw.decode("utf-8")
    entries = parse(text)
    conn = connect(db_path)
    init_schema(conn)
    with conn:
        conn.execute(
            """INSERT INTO sources(code, name, url, license) VALUES (:code,:name,:url,:license)
               ON CONFLICT(code) DO UPDATE SET name=excluded.name, url=excluded.url, license=excluded.license""",
            SOURCE)
        src = conn.execute("SELECT id FROM sources WHERE code='openiti'").fetchone()[0]
        slug, tr, en, ar = COLLECTION
        conn.execute(
            """INSERT INTO collections(slug, name_tr, name_en, name_ar, kind) VALUES (?,?,?,?, 'abridgement')
               ON CONFLICT(slug) DO UPDATE SET name_tr=excluded.name_tr, name_en=excluded.name_en,
                 name_ar=excluded.name_ar, kind=excluded.kind""", (slug, tr, en, ar))
        coll = conn.execute("SELECT id FROM collections WHERE slug=?", (slug,)).fetchone()[0]
        meta = {"repo": f"OpenITI/{REPO}", "commit": COMMIT, "path": PATH,
                "note": "mARkdown işaretleri (sayfa, ms, satır devamı) kaldırıldı; metin değiştirilmedi.",
                "edition": "Mu'assasat al-Risala, Dımaşk 1430/2009 (Shamela 96283)"}
        conn.execute(
            """INSERT INTO editions(source_id, code, collection_id, language, kind, author, version, url,
                                    content_sha256, fetched_at, metadata_json)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(source_id, code) DO UPDATE SET collection_id=excluded.collection_id,
                 version=excluded.version, url=excluded.url, content_sha256=excluded.content_sha256,
                 fetched_at=excluded.fetched_at, metadata_json=excluded.metadata_json, author=excluded.author""",
            (src, VERSION_URI, coll, "ar", "original", "Zeynüddîn ez-Zebîdî (ö. 893)", COMMIT, URL,
             hashlib.sha256(raw).hexdigest(), datetime.now(timezone.utc).isoformat(timespec="seconds"),
             json.dumps(meta, ensure_ascii=False)))
        ed = conn.execute("SELECT id FROM editions WHERE source_id=? AND code=?", (src, VERSION_URI)).fetchone()[0]
        conn.execute("DELETE FROM import_issues WHERE edition_id=?", (ed,))
        conn.execute("DELETE FROM hadith_links WHERE source_id=?", (src,))

        target = conn.execute("SELECT id FROM collections WHERE slug=?", (TARGET,)).fetchone()
        if target is None:
            raise RuntimeError("Önce fawaz importunu çalıştır (bukhari yok)")
        bukhari = {r[0]: (r[1], r[2]) for r in conn.execute(
            """SELECT n.value, n.hadith_id, t.text_normalized FROM hadith_numbers n
               LEFT JOIN hadith_texts t ON t.hadith_id = n.hadith_id AND t.kind = 'original' AND t.language = 'ar'
               WHERE n.collection_id = ? AND n.scheme = 'fawaz.hadithnumber'""", (target[0],))}
        existing = {r[0]: r[1] for r in conn.execute(
            "SELECT value, hadith_id FROM hadith_numbers WHERE collection_id=? AND scheme IN ('openiti.tajrid','openiti.tajrid.zawaid')",
            (coll,))}

        sections, seen = {}, set()

        def section_id(name, order):
            if name is None:
                return None
            if name not in sections:
                key = str(len(sections) + 1)
                conn.execute(
                    """INSERT INTO sections(collection_id, source_id, number, sort_key, name_ar) VALUES (?,?,?,?,?)
                       ON CONFLICT(collection_id, source_id, number) DO UPDATE SET name_ar=excluded.name_ar,
                         sort_key=excluded.sort_key""", (coll, src, key, float(key), name))
                sections[name] = conn.execute(
                    "SELECT id FROM sections WHERE collection_id=? AND source_id=? AND number=?",
                    (coll, src, key)).fetchone()[0]
            return sections[name]

        def upsert(value, scheme, sort_key, sec, text):
            hid = existing.get(value)
            if hid is None:
                hid = conn.execute("INSERT INTO hadiths(collection_id, section_id, sort_key) VALUES (?,?,?)",
                                   (coll, sec, sort_key)).lastrowid
            else:
                conn.execute("UPDATE hadiths SET section_id=?, sort_key=? WHERE id=?", (sec, sort_key, hid))
            conn.execute("DELETE FROM hadith_numbers WHERE hadith_id=?", (hid,))
            conn.execute("INSERT INTO hadith_numbers(hadith_id, scheme, value, source_id, collection_id) VALUES (?,?,?,?,?)",
                         (hid, scheme, value, src, coll))
            conn.execute(
                """INSERT INTO hadith_texts(hadith_id, edition_id, language, kind, text, text_normalized)
                   VALUES (?,?,?,?,?,?) ON CONFLICT(hadith_id, edition_id) DO UPDATE SET
                   text=excluded.text, text_normalized=excluded.text_normalized""",
                (hid, ed, "ar", "original", text, normalize_arabic(text)))
            seen.add(value)
            return hid

        def link(hid, value, text, refs, relation):
            nums = ref_numbers(refs)
            if not nums:
                conn.execute("INSERT INTO import_issues(edition_id, number, issue, detail) VALUES (?,?,?,?)",
                             (ed, value, "no_reference", "Buhârî numarası yok"))
                return
            words = set(normalize_arabic(REF.sub("", text)).split())
            for i, n in enumerate(nums):
                tgt = bukhari.get(n)
                if tgt is None:
                    conn.execute("INSERT INTO import_issues(edition_id, number, issue, detail) VALUES (?,?,?,?)",
                                 (ed, value, "reference_not_found", f"bukhari {n}"))
                    continue
                overlap = len(words & set((tgt[1] or "").split())) / max(1, len(words))
                note = {"ref": n, "primary": i == 0, "overlap": round(overlap, 3), "raw": refs}
                conn.execute(
                    """INSERT OR REPLACE INTO hadith_links(hadith_id_a, hadith_id_b, relation, source_id, note)
                       VALUES (?,?,?,?,?)""", (hid, tgt[0], relation, src, json.dumps(note, ensure_ascii=False)))
                if i == 0 and overlap < LOW_OVERLAP:
                    conn.execute("INSERT INTO import_issues(edition_id, number, issue, detail) VALUES (?,?,?,?)",
                                 (ed, value, "low_overlap", f"bukhari {n}, örtüşme {overlap:.2f}"))

        tails = 0
        for e in entries:
            sec = section_id(e["section"], e["number"])
            v = str(e["number"])
            hid = upsert(v, "openiti.tajrid", float(e["number"]), sec, e["text"])
            link(hid, v, e["text"], e["refs"], "abridgement_of")
            tails += bool(e["tail"])
            for k, z in enumerate(e["zawaid"], 1):
                zv = f"{e['number']}.z{k}"
                zid = upsert(zv, "openiti.tajrid.zawaid", e["number"] + k / 100, sec, z["text"])
                link(zid, zv, z["text"], z["refs"], "zawaid_of")
        numbers = sorted(e["number"] for e in entries)
        for n in sorted(set(range(1, numbers[-1] + 1)) - set(numbers)):
            conn.execute("INSERT INTO import_issues(edition_id, number, issue, detail) VALUES (?,?,?,?)",
                         (ed, str(n), "missing_number", "madde numarası kaynakta yok"))
        for value, hid in existing.items():
            if value not in seen:
                conn.execute("DELETE FROM hadiths WHERE id=?", (hid,))
        conn.execute("INSERT INTO texts_fts(texts_fts) VALUES ('rebuild')")
    zaw = sum(len(e["zawaid"]) for e in entries)
    log(f"Tecrîd: {len(entries)} madde, {zaw} zevâid, {len(sections)} kitap, bab başlığı ayrılan {tails}")
    return conn, entries


def report(conn, md_path=None):
    ed = conn.execute("SELECT id FROM editions WHERE code=?", (VERSION_URI,)).fetchone()[0]
    rows = conn.execute("SELECT issue, COUNT(*) FROM import_issues WHERE edition_id=? GROUP BY 1", (ed,)).fetchall()
    links = conn.execute("SELECT relation, COUNT(*) FROM hadith_links WHERE source_id=(SELECT id FROM sources WHERE code='openiti') GROUP BY 1").fetchall()
    print("Bağlantılar:", dict(links))
    print("Sorunlar:", dict(rows))
    if md_path:
        lines = ["# Tecrîd-i Sarîh içe aktarma raporu", "",
                 f"Kaynak: OpenITI `{VERSION_URI}` (commit `{COMMIT}`), lisans {SOURCE['license']}", "",
                 f"- Bağlantılar: {dict(links)}", f"- Sorunlar: {dict(rows)}", "",
                 "Açıklamalar:",
                 "- `no_reference`: maddede kaynakta Buhârî numarası yok, bağlantı kurulmadı.",
                 f"- `low_overlap`: kaynaktaki Buhârî numarasındaki metinle kelime örtüşmesi < {LOW_OVERLAP}. "
                 "Numara değiştirilmedi; elle kontrol gerekebilir.",
                 "- `missing_number`: madde numarası kaynakta atlanmış.", ""]
        for issue, _ in rows:
            items = conn.execute(
                "SELECT number, detail FROM import_issues WHERE edition_id=? AND issue=? ORDER BY CAST(number AS REAL)",
                (ed, issue)).fetchall()
            lines.append(f"## {issue} ({len(items)})")
            lines += [f"- {n}" + (f": {d}" if d and issue != 'no_reference' else "") for n, d in items]
            lines.append("")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db")
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--md", help="Markdown rapor dosyası")
    a = p.parse_args(argv)
    conn, _ = run(a.db, a.refresh)
    report(conn, a.md)


if __name__ == "__main__":
    main()
