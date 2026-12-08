import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import hadis.importers.fawaz as fawaz

FIXTURES = Path(__file__).parent / "fixtures" / "fawazahmed0" / "1"
BOOKS = ["bukhari", "abudawud", "nasai"]


def load(code):
    """Gerçek kaynaktan kesilmiş fixture dosyası."""
    return json.loads((FIXTURES / "editions" / f"{code}.json").read_text(encoding="utf-8"))


def source_hadith(code, number):
    return next(h for h in load(code)["hadiths"] if fawaz.num_str(h["hadithnumber"]) == number)


@pytest.fixture(scope="session")
def db_path(tmp_path_factory):
    mp = pytest.MonkeyPatch()
    mp.setattr(fawaz, "RAW_DIR", FIXTURES)
    path = tmp_path_factory.mktemp("db") / "test.db"
    conn = fawaz.run(path, books=BOOKS, log=lambda *a: None)
    conn.close()
    yield path
    mp.undo()


@pytest.fixture(scope="session")
def client(db_path):
    mp = pytest.MonkeyPatch()
    mp.setenv("HADIS_DB", str(db_path))
    from hadis.api import app
    yield TestClient(app)
    mp.undo()
