import os
from typing import Generator

import pytest

from app import create_app, db


@pytest.fixture
def app() -> Generator:
    """
    Create a Flask application configured for testing.

    Uses the TestingConfig from config.py and ensures the
    database schema is created and dropped around each test.
    """
    os.environ.setdefault("APP_ENV", "testing")
    flask_app = create_app("testing")

    with flask_app.app_context():
        db.create_all()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    """Flask test client bound to the testing app."""
    return app.test_client()
