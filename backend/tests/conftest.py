import base64
from collections.abc import Generator
import os
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.core.config import get_settings
from app.core.database import create_engine_and_sessionmaker, get_db
from app.main import app
from app.models import Base
from app.services.auth_service import ensure_roles_and_admin_seeded


@pytest.fixture()
def test_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_docvault.db"
    storage_dir = tmp_path / "private_storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    master_key = base64.b64encode(os.urandom(32)).decode("ascii")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-jwt-secret-key-at-least-32-chars-long")
    monkeypatch.setenv("MASTER_ENCRYPTION_KEY", master_key)
    monkeypatch.setenv("PRIVATE_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("MAX_UPLOAD_SIZE_BYTES", str(2 * 1024 * 1024))
    monkeypatch.setenv("INITIAL_ADMIN_USERNAME", "admin")
    monkeypatch.setenv("INITIAL_ADMIN_PASSWORD", "admin")
    monkeypatch.setenv("INITIAL_ADMIN_EMAIL", "admin@docvault.local")

    get_settings.cache_clear()
    engine, session_factory = create_engine_and_sessionmaker(f"sqlite:///{db_file.as_posix()}")

    Base.metadata.create_all(bind=engine)
    with session_factory() as session:
        ensure_roles_and_admin_seeded(session)

    def override_get_db() -> Generator:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield {
            "engine": engine,
            "session_factory": session_factory,
            "storage_dir": storage_dir,
            "db_file": db_file,
        }
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        get_settings.cache_clear()


@pytest.fixture()
def client(test_env) -> Generator[TestClient, None, None]:
    tc = TestClient(app)
    yield tc
    tc.close()


def register_and_login(
    client: TestClient,
    *,
    name: str,
    username: str,
    email: str,
    password: str = "Password123!",
) -> tuple[dict, str]:
    signup_res = client.post(
        "/api/auth/signup",
        json={
            "name": name,
            "username": username,
            "email": email,
            "password": password,
        },
    )
    assert signup_res.status_code == 201, signup_res.text

    login_res = client.post(
        "/api/auth/login",
        json={"username": username, "password": password},
    )
    assert login_res.status_code == 200, login_res.text
    data = login_res.json()
    return data["user"], data["access_token"]


def login_admin(client: TestClient) -> tuple[dict, str]:
    login_res = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "admin"},
    )
    assert login_res.status_code == 200, login_res.text
    data = login_res.json()
    return data["user"], data["access_token"]
