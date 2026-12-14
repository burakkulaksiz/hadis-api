import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import hadis.importers.fawaz as fawaz
import hadis.importers.hadeethenc as hadeethenc
import hadis.importers.openiti_common as ocommon
import hadis.importers.openiti_humaydi as humaydi
import hadis.importers.openiti_jamiusul as jamiusul
import hadis.importers.openiti_tajrid as tajrid
import hadis.importers.takhrij_links as takhrij

FIXTURES = Path(__file__).parent / "fixtures" / "fawazahmed0" / "1"
TAJRID_FIXTURE = Path(__file__).parent / "fixtures" / "openiti" / tajrid.RAW.name
HUMAYDI_FIXTURE = Path(__file__).parent / "fixtures" / "openiti" / (humaydi.VERSION_URI + ".txt")
RISALE_FIXTURE = Path(__file__).parent / "fixtures" / "risale" / "risale_hadisler.json"
JAMIUSUL_FIXTURE = Path(__file__).parent / "fixtures" / "openiti" / (jamiusul.VERSION_URI + ".txt")


def fake_openiti_fetch(repo, commit, path, refresh=False):
    f = Path(__file__).parent / "fixtures" / "openiti" / (path.rsplit("/", 1)[-1] + ".txt")
    return f.read_bytes(), f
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
    mp.setattr(tajrid, "RAW", TAJRID_FIXTURE)
    conn = fawaz.run(path, books=BOOKS, log=lambda *a: None)
    conn.close()
    tajrid.run(path, log=lambda *a: None)[0].close()
    mp.setattr(humaydi, "fetch", fake_openiti_fetch)
    humaydi.run(path, log=lambda *a: None)[0].close()
    takhrij.run(path, log=lambda *a: None).close()
    mp.setattr(jamiusul, "fetch", fake_openiti_fetch)
    jamiusul.run(path, log=lambda *a: None)[0].close()
    mp.setattr(hadeethenc, "RAW", Path(__file__).parent / "fixtures" / "hadeethenc")
    hadeethenc.run(path, log=lambda *a: None)[0].close()
    import hadis.importers.link_hadeethenc as link_he
    link_he.run(path, log=lambda *a: None).close()
    import hadis.importers.openiti_bayquniyya as bayq
    mp.setattr(bayq, "fetch", fake_openiti_fetch)
    bayq.run(path, log=lambda *a: None)[0].close()
    import hadis.importers.risale as risale_imp
    mp.setattr(risale_imp, "DATA", RISALE_FIXTURE)
    risale_imp.run(path, log=lambda *a: None)[0].close()
    yield path
    mp.undo()


@pytest.fixture(scope="session")
def client(db_path):
    mp = pytest.MonkeyPatch()
    mp.setenv("HADIS_DB", str(db_path))
    from hadis.api import app
    yield TestClient(app)
    mp.undo()
