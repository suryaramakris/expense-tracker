import pytest

import database.db as db


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    """Point the data layer at a throwaway SQLite file and create the schema.

    The real spendly.db is never touched.
    """
    path = tmp_path / "test.db"
    monkeypatch.setattr(db, "DB_PATH", str(path))
    db.init_db()
    return path


@pytest.fixture
def app(tmp_db):
    """Return the Flask app bound to the temporary database.

    app.py runs init_db() and seed_db() at import time, so it must be imported
    here, after tmp_db has patched DB_PATH. Test modules must not import app
    at top level.
    """
    from app import app as flask_app

    flask_app.config["TESTING"] = True
    flask_app.secret_key = "test-secret"
    return flask_app
