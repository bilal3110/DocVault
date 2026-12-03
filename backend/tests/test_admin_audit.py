from fastapi.testclient import TestClient

from tests.conftest import login_admin, register_and_login


TXT_SAMPLE = b"Course syllabus 2026"


def test_admin_user_role_document_and_audit_management(client: TestClient, test_env):
    _admin, admin_token = login_admin(client)
    h_admin = {"Authorization": f"Bearer {admin_token}"}

    # Admin creates a faculty user
    create_res = client.post(
        "/api/admin/users",
        headers=h_admin,
        json={
            "name": "Prof. Ada",
            "username": "profada",
            "email": "ada@university.edu",
            "password": "FacultyPass1!",
            "role": "faculty",
            "can_upload": True,
        },
    )
    assert create_res.status_code == 201, create_res.text
    prof = create_res.json()
    assert prof["role"] == "faculty"

    # Re-assign role and block uploads
    role_res = client.put(
        f"/api/admin/users/{prof['id']}/role",
        headers=h_admin,
        json={"role": "student"},
    )
    assert role_res.status_code == 200
    assert role_res.json()["role"] == "student"

    block_res = client.patch(
        f"/api/admin/users/{prof['id']}",
        headers=h_admin,
        json={"can_upload": False},
    )
    assert block_res.status_code == 200
    assert block_res.json()["can_upload"] is False

    # Blocked user login succeeds, upload is rejected
    prof_login = client.post(
        "/api/auth/login",
        json={"username": "profada", "password": "FacultyPass1!"},
    )
    assert prof_login.status_code == 200
    h_prof = {"Authorization": f"Bearer {prof_login.json()['access_token']}"}
    blocked_up = client.post(
        "/api/documents",
        headers=h_prof,
        files={"file": ("syllabus.txt", TXT_SAMPLE, "text/plain")},
        data={"visibility": "private"},
    )
    assert blocked_up.status_code == 403

    # Re-enable uploads and upload a public document
    client.patch(
        f"/api/admin/users/{prof['id']}",
        headers=h_admin,
        json={"can_upload": True},
    )
    up_ok = client.post(
        "/api/documents",
        headers=h_prof,
        files={"file": ("syllabus.txt", TXT_SAMPLE, "text/plain")},
        data={"visibility": "public", "password": "pass1234"},
    )
    assert up_ok.status_code == 201
    doc = up_ok.json()

    # Another user created for sharing test
    student, _ = register_and_login(
        client, name="Dan Student", username="danstu", email="dan@uni.edu"
    )

    # Admin lists prof's documents and updates public password + access list
    docs_res = client.get(f"/api/admin/users/{prof['id']}/documents", headers=h_admin)
    assert docs_res.status_code == 200
    assert len(docs_res.json()) == 1

    pw_res = client.patch(
        f"/api/admin/documents/{doc['id']}/password",
        headers=h_admin,
        json={"password": "newpass5678"},
    )
    assert pw_res.status_code == 200

    acc_res = client.put(
        f"/api/admin/documents/{doc['id']}/access",
        headers=h_admin,
        json={"allowed_user_ids": [student["id"]]},
    )
    assert acc_res.status_code == 200
    assert student["id"] in acc_res.json()["allowed_user_ids"]

    # Deleting user cascades owned documents + deletes encrypted files, keeps audit logs
    assert len(list(test_env["storage_dir"].glob("*.enc"))) == 1
    del_user = client.delete(f"/api/admin/users/{prof['id']}", headers=h_admin)
    assert del_user.status_code == 200
    assert len(list(test_env["storage_dir"].glob("*.enc"))) == 0

    audit_res = client.get("/api/admin/audit-logs?action=ADMIN_USER_DELETE", headers=h_admin)
    assert audit_res.status_code == 200
    assert audit_res.json()["total"] == 1
