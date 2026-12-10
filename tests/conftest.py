import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))


@pytest.fixture()
def client(tmp_path):
    os.environ["MON_DB_TYPE"] = "sqlite"
    import config
    config.DB_TYPE = "sqlite"
    config.SQLITE_PAD = str(tmp_path / "test.db")
    import app as server
    import db
    db.maak_tabellen()
    server.app.config["TESTING"] = True
    return server.app.test_client()
