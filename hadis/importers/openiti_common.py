"""OpenITI mARkdown dosyaları için ortak yardımcılar."""
import re
import urllib.request

from hadis.db import ROOT


def raw_url(repo, commit, path):
    return f"https://raw.githubusercontent.com/OpenITI/{repo}/{commit}/{path}"


def fetch(repo, commit, path, refresh=False):
    name = path.rsplit("/", 1)[-1]
    cache = ROOT / "data" / "raw" / "openiti" / commit / f"{name}.txt"
    if cache.exists() and not refresh:
        return cache.read_bytes(), cache
    req = urllib.request.Request(raw_url(repo, commit, path), headers={"User-Agent": "hadis-api-importer"})
    with urllib.request.urlopen(req, timeout=180) as r:
        data = r.read()
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(data)
    return data, cache


def clean_line(line):
    """mARkdown işaretlerini kaldırır (sayfa/ms kilometre taşları, satır devamı). Metin değişmez."""
    if line.startswith("# PageV") or line.startswith("# <div"):
        return None
    line = re.sub(r"^(# |~~)", "", line)
    line = re.sub(r" ?\bPageV\d+P\d+\b ?", " ", line)
    line = re.sub(r" ?ms\d+ ?", " ", line)
    return line.strip()


def join(lines):
    return re.sub(r"\s+", " ", " ".join(x for x in lines if x)).strip()


def body(text):
    return text.split("#META#Header#End#", 1)[1]
