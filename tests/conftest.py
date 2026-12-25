import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("TALENT_SECRET_KEY", "test-only-key-0123456789abcdef0123456789")

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed_all  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    # isolate DB + outbox per test
    db_path = tmp_path / "test.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    outbox = tmp_path / "outbox"
    outbox.mkdir()
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    monkeypatch.setattr("app.config.OUTBOX_DIR", outbox)
    monkeypatch.setattr("app.config.UPLOADS_DIR", uploads)
    monkeypatch.setattr("app.services.email_outbox.OUTBOX_DIR", outbox)

    db = TestingSession()
    seed_all(db, demo_password="password123")
    db.close()

    def _override():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def recruiter_token(client):
    r = client.post(
        "/api/auth/login",
        data={"username": "recruiter@talent.local", "password": "password123"},
    )
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.fixture()
def auth_header(recruiter_token):
    return {"Authorization": f"Bearer {recruiter_token}"}
