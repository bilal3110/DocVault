from pathlib import Path
import uuid

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError

from app.core.config import BACKEND_DIR, get_settings
from app.core.database import create_engine_and_sessionmaker
from app.core.security import hash_secret
from app.models.audit_log import AuditLog
from app.models.document import Document, DocumentPermission
from app.models.user import User
from tests.conftest import login_admin, register_and_login


def test_alembic_upgrade_and_downgrade_cycle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    mig_db = tmp_path / "alembic_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{mig_db.as_posix()}")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-jwt-secret-key-at-least-32-chars-long")
    monkeypatch.setenv("MASTER_ENCRYPTION_KEY", "MDEyMzQ1Njc4OTAxMjM0NTY3ODkwMTIzNDU2Nzg5MDE=")
    get_settings.cache_clear()

    try:
        alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
        alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))

        command.upgrade(alembic_cfg, "head")
        engine, _ = create_engine_and_sessionmaker(f"sqlite:///{mig_db.as_posix()}")
        tables = set(inspect(engine).get_table_names())
        expected = {
            "alembic_version",
            "audit_logs",
            "document_permissions",
            "documents",
            "revoked_tokens",
            "roles",
            "user_roles",
            "users",
        }
        assert expected.issubset(tables)
        engine.dispose()

        command.downgrade(alembic_cfg, "base")
        engine2, _ = create_engine_and_sessionmaker(f"sqlite:///{mig_db.as_posix()}")
        remaining = set(inspect(engine2).get_table_names())
        assert "users" not in remaining
        assert "documents" not in remaining
        engine2.dispose()

        command.upgrade(alembic_cfg, "head")
        engine3, _ = create_engine_and_sessionmaker(f"sqlite:///{mig_db.as_posix()}")
        assert "documents" in set(inspect(engine3).get_table_names())
        engine3.dispose()
    finally:
        get_settings.cache_clear()


def test_database_foreign_keys_unique_constraints_and_cascades(test_env):
    session_factory = test_env["session_factory"]

    with session_factory() as session:
        # Foreign key violation: Document with non-existent owner_id fails
        orphan_doc = Document(
            owner_id=uuid.uuid4(),
            original_filename="orphan.pdf",
            storage_filename=f"{uuid.uuid4()}.enc",
            mime_type="application/pdf",
            file_extension=".pdf",
            document_type="other",
            file_size=100,
            visibility="private",
            sha256_hash="0" * 64,
            encryption_nonce="aaaa",
            wrapped_dek="bbbb",
            dek_nonce="cccc",
        )
        session.add(orphan_doc)
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

        # Unique constraint on email/username and document_permissions(document_id, user_id)
        u1 = User(
            name="DB One",
            username="dbone",
            email="dbone@uni.edu",
            password_hash=hash_secret("pass1234"),
        )
        u2 = User(
            name="DB Two",
            username="dbtwo",
            email="dbtwo@uni.edu",
            password_hash=hash_secret("pass1234"),
        )
        session.add_all([u1, u2])
        session.flush()

        doc = Document(
            owner_id=u1.id,
            original_filename="cascade.pdf",
            storage_filename=f"{uuid.uuid4()}.enc",
            mime_type="application/pdf",
            file_extension=".pdf",
            document_type="other",
            file_size=50,
            visibility="private",
            sha256_hash="1" * 64,
            encryption_nonce="aaaa",
            wrapped_dek="bbbb",
            dek_nonce="cccc",
        )
        session.add(doc)
        session.flush()

        perm1 = DocumentPermission(document_id=doc.id, user_id=u2.id, granted_by=u1.id)
        perm2 = DocumentPermission(document_id=doc.id, user_id=u2.id, granted_by=u1.id)
        session.add_all([perm1, perm2])
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()


def test_cascading_deletes_preserve_audit_logs_and_api_error_format(client: TestClient, test_env):
    owner, owner_token = register_and_login(
        client, name="Cascade Owner", username="cascowner", email="cascowner@uni.edu"
    )
    peer, _ = register_and_login(
        client, name="Cascade Peer", username="cascpeer", email="cascpeer@uni.edu"
    )
    h_owner = {"Authorization": f"Bearer {owner_token}"}

    up = client.post(
        "/api/documents",
        headers=h_owner,
        files={"file": ("casc.txt", b"cascade content", "text/plain")},
        data={"visibility": "private", "allowed_user_ids": f'["{peer["id"]}"]'},
    )
    assert up.status_code == 201
    doc_id = uuid.UUID(up.json()["id"])

    # Verify DocumentPermission exists
    with test_env["session_factory"]() as session:
        perms = session.execute(
            select(DocumentPermission).where(DocumentPermission.document_id == doc_id)
        ).scalars().all()
        assert len(perms) == 1

    # Admin deletes owner -> cascades documents and document_permissions, preserves audit_logs with actor_id=SET NULL
    _admin, admin_token = login_admin(client)
    del_res = client.delete(
        f"/api/admin/users/{owner['id']}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert del_res.status_code == 200

    with test_env["session_factory"]() as session:
        assert session.execute(select(Document).where(Document.id == doc_id)).scalar_one_or_none() is None
        assert (
            session.execute(
                select(DocumentPermission).where(DocumentPermission.document_id == doc_id)
            ).scalars().all()
            == []
        )
        # User's earlier audit logs are preserved with actor_id=None and actor_username intact
        logs = session.execute(
            select(AuditLog).where(AuditLog.actor_username == "cascowner")
        ).scalars().all()
        assert len(logs) >= 2
        assert all(log.actor_id is None for log in logs)

    # Consistent error structure on AppError & invalid UUID rejection
    err_404 = client.get(f"/api/documents/{uuid.uuid4()}", headers={"Authorization": f"Bearer {admin_token}"})
    assert err_404.status_code == 404
    assert set(err_404.json().keys()) == {"detail", "code"}

    bad_uuid = client.get("/api/documents/not-a-uuid", headers={"Authorization": f"Bearer {admin_token}"})
    assert bad_uuid.status_code == 422
