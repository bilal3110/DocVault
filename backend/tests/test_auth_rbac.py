from datetime import UTC, datetime, timedelta
import uuid

from fastapi.testclient import TestClient
import jwt

from app.core.config import get_settings
from app.core.security import create_access_token
from tests.conftest import login_admin, register_and_login


def test_health_endpoints(client: TestClient):
    res_root = client.get("/")
    assert res_root.status_code == 200
    assert res_root.json()["status"] == "running"

    res_health = client.get("/health")
    assert res_health.status_code == 200
    assert res_health.json() == {"status": "healthy"}


def test_signup_validation_and_uniqueness(client: TestClient):
    res = client.post(
        "/api/auth/signup",
        json={
            "name": "Alice Student",
            "username": "Alice.S",
            "email": "Alice@University.edu",
            "password": "secret123",
        },
    )
    assert res.status_code == 201
    user = res.json()
    assert user["username"] == "alice.s"
    assert user["email"] == "alice@university.edu"
    assert user["role"] == "student"
    assert user["can_upload"] is True

    # Duplicate username
    dup_user = client.post(
        "/api/auth/signup",
        json={
            "name": "Alice Two",
            "username": "alice.s",
            "email": "alice2@university.edu",
            "password": "secret123",
        },
    )
    assert dup_user.status_code == 409

    # Duplicate email
    dup_email = client.post(
        "/api/auth/signup",
        json={
            "name": "Alice Two",
            "username": "alice2",
            "email": "alice@university.edu",
            "password": "secret123",
        },
    )
    assert dup_email.status_code == 409

    # Reserved username 'admin'
    reserved = client.post(
        "/api/auth/signup",
        json={
            "name": "Fake Admin",
            "username": "admin",
            "email": "fakeadmin@university.edu",
            "password": "secret123",
        },
    )
    assert reserved.status_code == 422

    # Short password
    short_pw = client.post(
        "/api/auth/signup",
        json={
            "name": "Bob",
            "username": "bob12",
            "email": "bob@university.edu",
            "password": "123",
        },
    )
    assert short_pw.status_code == 422


def test_login_logout_and_expired_jwt_rejected(client: TestClient):
    user, token = register_and_login(
        client,
        name="Bob Student",
        username="bobstu",
        email="bob@university.edu",
    )

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"username": "bobstu", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    # Valid /me succeeds
    me_ok = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_ok.status_code == 200
    assert me_ok.json()["id"] == user["id"]

    # Missing / malformed token rejected
    assert client.get("/api/auth/me").status_code == 401
    assert (
        client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    ).status_code == 401

    # Expired JWT rejected
    settings = get_settings()
    expired_payload = {
        "sub": user["id"],
        "role": "student",
        "jti": str(uuid.uuid4()),
        "iat": int((datetime.now(UTC) - timedelta(hours=2)).timestamp()),
        "exp": int((datetime.now(UTC) - timedelta(hours=1)).timestamp()),
        "type": "access",
    }
    expired_token = jwt.encode(
        expired_payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    expired_res = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired_res.status_code == 401

    # Logout revokes current token immediately
    logout_res = client.post(
        "/api/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert logout_res.status_code == 200

    after_logout = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert after_logout.status_code == 401


def test_ordinary_user_cannot_access_admin_or_modify_audit_logs(client: TestClient):
    user, student_token = register_and_login(
        client,
        name="Carol Student",
        username="carol",
        email="carol@university.edu",
    )
    _admin, admin_token = login_admin(client)

    headers = {"Authorization": f"Bearer {student_token}"}
    assert client.get("/api/admin/users", headers=headers).status_code == 403
    assert client.get("/api/admin/audit-logs", headers=headers).status_code == 403
    assert client.delete("/api/admin/audit-logs", headers=headers).status_code == 405
    assert client.patch("/api/admin/audit-logs", headers=headers, json={}).status_code == 405

    # Admin can read audit logs, but cannot mutate/delete them either
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    assert client.get("/api/admin/audit-logs", headers=admin_headers).status_code == 200
    assert client.delete("/api/admin/audit-logs", headers=admin_headers).status_code == 405

    # Token with forged admin role claim still resolves DB role and rejects
    forged_token, _, _ = create_access_token(uuid.UUID(user["id"]), role="admin")
    assert (
        client.get(
            "/api/admin/users",
            headers={"Authorization": f"Bearer {forged_token}"},
        )
    ).status_code == 403


def test_argon2id_hashing_token_tampering_and_disabled_user(client: TestClient, test_env):
    from sqlalchemy import select
    from app.models.user import User

    user, token = register_and_login(
        client,
        name="Security Check",
        username="seccheck",
        email="seccheck@university.edu",
        password="StrongPassword99!",
    )

    # Stored password hash must use Argon2id, never plaintext
    with test_env["session_factory"]() as session:
        db_user = session.execute(select(User).where(User.username == "seccheck")).scalar_one()
        assert db_user.password_hash.startswith("$argon2id$")
        assert "StrongPassword99!" not in db_user.password_hash

    # Signup ignores client-supplied role (always student)
    role_attempt = client.post(
        "/api/auth/signup",
        json={
            "name": "Role Spoof",
            "username": "rolespoof",
            "email": "spoof@university.edu",
            "password": "StrongPassword99!",
            "role": "admin",
        },
    )
    assert role_attempt.status_code == 201
    assert role_attempt.json()["role"] == "student"

    # Token signed with wrong secret is rejected
    bad_sig_token = jwt.encode(
        {
            "sub": user["id"],
            "role": "student",
            "jti": str(uuid.uuid4()),
            "iat": int(datetime.now(UTC).timestamp()),
            "exp": int((datetime.now(UTC) + timedelta(minutes=30)).timestamp()),
            "type": "access",
        },
        "completely-wrong-secret-key-at-least-32-chars",
        algorithm="HS256",
    )
    assert (
        client.get("/api/auth/me", headers={"Authorization": f"Bearer {bad_sig_token}"}).status_code
        == 401
    )

    # Token with wrong type claim is rejected
    settings = get_settings()
    wrong_type_token = jwt.encode(
        {
            "sub": user["id"],
            "role": "student",
            "jti": str(uuid.uuid4()),
            "iat": int(datetime.now(UTC).timestamp()),
            "exp": int((datetime.now(UTC) + timedelta(minutes=30)).timestamp()),
            "type": "refresh",
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    assert (
        client.get("/api/auth/me", headers={"Authorization": f"Bearer {wrong_type_token}"}).status_code
        == 401
    )

    # Token missing required jti claim is rejected
    missing_jti_token = jwt.encode(
        {
            "sub": user["id"],
            "role": "student",
            "iat": int(datetime.now(UTC).timestamp()),
            "exp": int((datetime.now(UTC) + timedelta(minutes=30)).timestamp()),
            "type": "access",
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    assert (
        client.get("/api/auth/me", headers={"Authorization": f"Bearer {missing_jti_token}"}).status_code
        == 401
    )

    # Disabled user cannot use existing token or log in
    _admin, admin_token = login_admin(client)
    disable_res = client.patch(
        f"/api/admin/users/{user['id']}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"is_active": False},
    )
    assert disable_res.status_code == 200
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 403
    assert (
        client.post(
            "/api/auth/login",
            json={"username": "seccheck", "password": "StrongPassword99!"},
        ).status_code
        == 403
    )


def test_faculty_role_permissions_and_restrictions(client: TestClient):
    _admin, admin_token = login_admin(client)
    h_admin = {"Authorization": f"Bearer {admin_token}"}

    # Admin creates a faculty user
    faculty_res = client.post(
        "/api/admin/users",
        headers=h_admin,
        json={
            "name": "Dr. Faculty",
            "username": "drfaculty",
            "email": "faculty@university.edu",
            "password": "FacultyPass123!",
            "role": "faculty",
            "can_upload": True,
        },
    )
    assert faculty_res.status_code == 201
    faculty = faculty_res.json()
    assert faculty["role"] == "faculty"

    faculty_login = client.post(
        "/api/auth/login",
        json={"username": "drfaculty", "password": "FacultyPass123!"},
    )
    assert faculty_login.status_code == 200
    h_faculty = {"Authorization": f"Bearer {faculty_login.json()['access_token']}"}

    # Faculty can upload, view own, and delete own document
    up = client.post(
        "/api/documents",
        headers=h_faculty,
        files={"file": ("lecture.txt", b"Lecture 1 notes", "text/plain")},
        data={"visibility": "private"},
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]
    assert client.get(f"/api/documents/{doc_id}", headers=h_faculty).status_code == 200

    # Faculty CANNOT access admin endpoints, assign roles, or view audit logs
    assert client.get("/api/admin/users", headers=h_faculty).status_code == 403
    assert client.get("/api/admin/audit-logs", headers=h_faculty).status_code == 403
    assert (
        client.put(
            f"/api/admin/users/{faculty['id']}/role",
            headers=h_faculty,
            json={"role": "admin"},
        ).status_code
        == 403
    )

    # Faculty can delete own document
    assert client.delete(f"/api/documents/{doc_id}", headers=h_faculty).status_code == 200
