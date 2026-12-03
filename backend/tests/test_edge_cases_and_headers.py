import uuid

from fastapi.testclient import TestClient

from tests.conftest import login_admin, register_and_login


PDF_SAMPLE = b"%PDF-1.4\nEdge case sample\n%%EOF"


def test_document_update_transitions_and_revocation(client: TestClient):
    _owner, owner_token = register_and_login(
        client, name="Owner", username="edgeowner", email="edgeowner@uni.edu"
    )
    user_a, token_a = register_and_login(
        client, name="User A", username="edgea", email="edgea@uni.edu"
    )
    user_b, token_b = register_and_login(
        client, name="User B", username="edgeb", email="edgeb@uni.edu"
    )

    h_owner = {"Authorization": f"Bearer {owner_token}"}
    h_a = {"Authorization": f"Bearer {token_a}"}
    h_b = {"Authorization": f"Bearer {token_b}"}

    # Share targets directory returns minimal safe fields only
    targets_res = client.get("/api/users/share-targets", headers=h_owner)
    assert targets_res.status_code == 200
    targets = targets_res.json()
    assert all(set(t.keys()) == {"id", "name", "username"} for t in targets)

    # Upload public doc with password and User A allowed
    up = client.post(
        "/api/documents",
        headers=h_owner,
        files={"file": ("course.pdf", PDF_SAMPLE, "application/pdf")},
        data={
            "visibility": "public",
            "password": "secret12",
            "allowed_user_ids": f'["{user_a["id"]}"]',
        },
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]

    # Owner switches allowed_user_ids from User A to User B and clears password
    upd = client.patch(
        f"/api/documents/{doc_id}",
        headers=h_owner,
        json={
            "visibility": "public",
            "password": "",
            "allowed_user_ids": [user_b["id"]],
        },
    )
    assert upd.status_code == 200
    assert upd.json()["has_password"] is False
    assert upd.json()["allowed_user_ids"] == [user_b["id"]]

    # User A can still open because password was removed, now switch to private
    priv = client.patch(
        f"/api/documents/{doc_id}",
        headers=h_owner,
        json={"visibility": "private"},
    )
    assert priv.status_code == 200
    assert priv.json()["visibility"] == "private"
    assert priv.json()["allowed_user_ids"] == []

    # Neither User A nor User B can access private doc anymore
    assert client.post(f"/api/documents/{doc_id}/download", headers=h_a, json={}).status_code == 403
    assert client.post(f"/api/documents/{doc_id}/download", headers=h_b, json={}).status_code == 403


def test_sharing_edge_cases_and_security_headers(client: TestClient):
    owner, owner_token = register_and_login(
        client, name="Share Owner", username="shareowner", email="shareowner@uni.edu"
    )
    other, other_token = register_and_login(
        client, name="Share Other", username="shareother", email="shareother@uni.edu"
    )
    h_owner = {"Authorization": f"Bearer {owner_token}"}
    h_other = {"Authorization": f"Bearer {other_token}"}

    up = client.post(
        "/api/documents",
        headers=h_owner,
        files={"file": ("notes.txt", b"hello notes", "text/plain")},
        data={"visibility": "private"},
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]

    # Security headers present on API responses
    assert up.headers.get("x-content-type-options") == "nosniff"
    assert up.headers.get("x-frame-options") == "DENY"
    assert up.headers.get("cache-control") == "no-store"

    # Cannot grant to self or unknown user
    assert (
        client.post(
            f"/api/sharing/documents/{doc_id}/permissions",
            headers=h_owner,
            json={"user_id": owner["id"]},
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/sharing/documents/{doc_id}/permissions",
            headers=h_owner,
            json={"user_id": str(uuid.uuid4())},
        ).status_code
        == 404
    )

    # Non-owner cannot list or grant permissions
    assert (
        client.get(f"/api/sharing/documents/{doc_id}/permissions", headers=h_other).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/sharing/documents/{doc_id}/permissions",
            headers=h_other,
            json={"user_id": other["id"]},
        ).status_code
        == 403
    )


def test_admin_self_protection_and_private_doc_password_guard(client: TestClient, test_env):
    admin, admin_token = login_admin(client)
    h_admin = {"Authorization": f"Bearer {admin_token}"}

    # Admin cannot delete, disable, or demote self
    assert client.delete(f"/api/admin/users/{admin['id']}", headers=h_admin).status_code == 400
    assert (
        client.patch(
            f"/api/admin/users/{admin['id']}",
            headers=h_admin,
            json={"is_active": False},
        ).status_code
        == 400
    )
    assert (
        client.put(
            f"/api/admin/users/{admin['id']}/role",
            headers=h_admin,
            json={"role": "student"},
        ).status_code
        == 400
    )

    # Admin cannot set password on another user's private document
    _user, user_token = register_and_login(
        client, name="Priv Owner", username="privowner", email="priv@uni.edu"
    )
    up = client.post(
        "/api/documents",
        headers={"Authorization": f"Bearer {user_token}"},
        files={"file": ("secret.txt", b"private text", "text/plain")},
        data={"visibility": "private"},
    )
    doc_id = up.json()["id"]
    assert (
        client.patch(
            f"/api/admin/documents/{doc_id}/password",
            headers=h_admin,
            json={"password": "hacked123"},
        ).status_code
        == 400
    )

    # Admin can delete individual document; encrypted file removed and audit log kept
    assert len(list(test_env["storage_dir"].glob("*.enc"))) == 1
    assert client.delete(f"/api/admin/documents/{doc_id}", headers=h_admin).status_code == 200
    assert len(list(test_env["storage_dir"].glob("*.enc"))) == 0
    logs = client.get("/api/admin/audit-logs?action=ADMIN_DOCUMENT_DELETE", headers=h_admin).json()
    assert logs["total"] == 1
