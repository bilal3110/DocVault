from fastapi.testclient import TestClient

from tests.conftest import login_admin, register_and_login


PDF_SAMPLE = b"%PDF-1.4\nSample official certificate\n%%EOF"
PNG_SAMPLE = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
TXT_SAMPLE = b"Assignment 1 submission notes"


def test_upload_validation_rejects_invalid_files(client: TestClient):
    _user, token = register_and_login(
        client,
        name="Uploader",
        username="uploader1",
        email="up1@university.edu",
    )
    headers = {"Authorization": f"Bearer {token}"}

    # Unsupported extension (.exe)
    bad_ext = client.post(
        "/api/documents",
        headers=headers,
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
        data={"visibility": "private"},
    )
    assert bad_ext.status_code == 400

    # Spoofed extension (.pdf with non-PDF bytes)
    spoof_pdf = client.post(
        "/api/documents",
        headers=headers,
        files={"file": ("fake.pdf", b"not actually a pdf", "application/pdf")},
        data={"visibility": "private"},
    )
    assert spoof_pdf.status_code == 400

    # Mismatched MIME type
    bad_mime = client.post(
        "/api/documents",
        headers=headers,
        files={"file": ("real.pdf", PDF_SAMPLE, "image/png")},
        data={"visibility": "private"},
    )
    assert bad_mime.status_code == 400

    # Empty file
    empty_file = client.post(
        "/api/documents",
        headers=headers,
        files={"file": ("empty.txt", b"", "text/plain")},
        data={"visibility": "private"},
    )
    assert empty_file.status_code == 400

    # Oversized file (> 2 MB)
    oversized = client.post(
        "/api/documents",
        headers=headers,
        files={"file": ("huge.txt", b"A" * (2 * 1024 * 1024 + 10), "text/plain")},
        data={"visibility": "private"},
    )
    assert oversized.status_code == 400

    # Script content inside .txt
    script_txt = client.post(
        "/api/documents",
        headers=headers,
        files={"file": ("xss.txt", b"<script>alert(1)</script>", "text/plain")},
        data={"visibility": "private"},
    )
    assert script_txt.status_code == 400

    # Path traversal filename sanitized safely
    traversal = client.post(
        "/api/documents",
        headers=headers,
        files={"file": ("../../etc/notes.txt", TXT_SAMPLE, "text/plain")},
        data={"visibility": "private"},
    )
    assert traversal.status_code == 201
    assert traversal.json()["name"] == "notes.txt"


def test_private_access_control_and_admin_restriction(client: TestClient):
    _student1, token1 = register_and_login(
        client, name="Student One", username="student1", email="s1@uni.edu"
    )
    student2, token2 = register_and_login(
        client, name="Student Two", username="student2", email="s2@uni.edu"
    )
    _admin, admin_token = login_admin(client)

    h1 = {"Authorization": f"Bearer {token1}"}
    h2 = {"Authorization": f"Bearer {token2}"}
    h_admin = {"Authorization": f"Bearer {admin_token}"}

    # Student 1 uploads private PDF
    up = client.post(
        "/api/documents",
        headers=h1,
        files={"file": ("my_transcript.pdf", PDF_SAMPLE, "application/pdf")},
        data={"visibility": "private", "document_type": "transcript"},
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]

    # Unauthenticated download rejected
    assert client.post(f"/api/documents/{doc_id}/download", json={}).status_code == 401

    # Student 2 cannot view metadata or download Student 1's private document
    assert client.get(f"/api/documents/{doc_id}", headers=h2).status_code == 403
    assert client.post(f"/api/documents/{doc_id}/download", headers=h2, json={}).status_code == 403

    # Administrator does NOT automatically get download access to private documents
    assert client.post(f"/api/documents/{doc_id}/download", headers=h_admin, json={}).status_code == 403

    # Owner downloads cleanly
    dl_owner = client.post(f"/api/documents/{doc_id}/download", headers=h1, json={})
    assert dl_owner.status_code == 200
    assert dl_owner.content == PDF_SAMPLE

    # Owner grants viewer permission to Student 2
    grant = client.post(
        f"/api/sharing/documents/{doc_id}/permissions",
        headers=h1,
        json={"user_id": student2["id"], "permission": "viewer"},
    )
    assert grant.status_code == 201

    # Student 2 can now download
    dl_viewer = client.post(f"/api/documents/{doc_id}/download", headers=h2, json={})
    assert dl_viewer.status_code == 200
    assert dl_viewer.content == PDF_SAMPLE

    # Viewer CANNOT update or delete the document
    assert (
        client.patch(
            f"/api/documents/{doc_id}",
            headers=h2,
            json={"visibility": "public"},
        )
    ).status_code == 403
    assert client.delete(f"/api/documents/{doc_id}", headers=h2).status_code == 403

    # Owner revokes permission -> takes effect immediately
    revoke = client.delete(
        f"/api/sharing/documents/{doc_id}/permissions/{student2['id']}",
        headers=h1,
    )
    assert revoke.status_code == 200
    assert client.post(f"/api/documents/{doc_id}/download", headers=h2, json={}).status_code == 403


def test_public_document_password_and_direct_access_workflow(client: TestClient, test_env):
    _owner, owner_token = register_and_login(
        client, name="Owner User", username="owneru", email="owner@uni.edu"
    )
    invited, invited_token = register_and_login(
        client, name="Invited User", username="invitedu", email="invited@uni.edu"
    )
    _other, other_token = register_and_login(
        client, name="Other User", username="otheru", email="other@uni.edu"
    )

    h_owner = {"Authorization": f"Bearer {owner_token}"}
    h_invited = {"Authorization": f"Bearer {invited_token}"}
    h_other = {"Authorization": f"Bearer {other_token}"}

    # Upload public password-protected PNG with password-free access for invited user
    up = client.post(
        "/api/documents",
        headers=h_owner,
        files={"file": ("badge.png", PNG_SAMPLE, "image/png")},
        data={
            "visibility": "public",
            "password": "docpass99",
            "allowed_user_ids": f'["{invited["id"]}"]',
            "document_type": "certificate",
        },
    )
    assert up.status_code == 201, up.text
    doc = up.json()
    assert doc["has_password"] is True
    assert "password" not in doc
    assert "password_hash" not in doc

    # Other user sees document in list, does NOT see allowed_user_ids, cannot bypass password
    list_other = client.get("/api/documents", headers=h_other)
    assert list_other.status_code == 200
    other_doc = list_other.json()[0]
    assert other_doc["allowed_user_ids"] == []
    assert other_doc["can_open_without_password"] is False

    # Other user without password or wrong password rejected
    assert client.post(f"/api/documents/{doc['id']}/download", headers=h_other, json={}).status_code == 403
    assert (
        client.post(
            f"/api/documents/{doc['id']}/download",
            headers=h_other,
            json={"password": "wrong"},
        )
    ).status_code == 403

    # Other user with right password succeeds
    ok_dl = client.post(
        f"/api/documents/{doc['id']}/download",
        headers=h_other,
        json={"password": "docpass99"},
    )
    assert ok_dl.status_code == 200
    assert ok_dl.content == PNG_SAMPLE

    # Invited user opens without password
    invited_dl = client.post(
        f"/api/documents/{doc['id']}/download",
        headers=h_invited,
        json={},
    )
    assert invited_dl.status_code == 200
    assert invited_dl.content == PNG_SAMPLE

    # Filter & search query works
    search_res = client.get(
        "/api/documents?q=badge&document_type=certificate",
        headers=h_other,
    )
    assert len(search_res.json()) == 1

    # Owner deletes document -> encrypted file removed from storage
    del_res = client.delete(f"/api/documents/{doc['id']}", headers=h_owner)
    assert del_res.status_code == 200
    assert list(test_env["storage_dir"].glob("*.enc")) == []


def test_supported_formats_size_boundary_and_magic_bytes(client: TestClient):
    _user, token = register_and_login(
        client, name="Format Tester", username="formattester", email="fmt@uni.edu"
    )
    headers = {"Authorization": f"Bearer {token}"}

    # Valid uploads across multiple allowed types
    valid_samples = [
        ("photo.jpg", b"\xff\xd8\xff\xe0\x00\x10JFIF", "image/jpeg"),
        ("report.docx", b"PK\x03\x04\x14\x00\x00\x00", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        ("legacy.doc", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1\x00\x00", "application/msword"),
        ("grades.csv", b"student,grade\nalice,A\n", "text/csv"),
        ("readme.md", b"# Course Notes\nWelcome\n", "text/markdown"),
    ]
    for fname, body, mime in valid_samples:
        res = client.post(
            "/api/documents",
            headers=headers,
            files={"file": (fname, body, mime)},
            data={"visibility": "private"},
        )
        assert res.status_code == 201, f"{fname} failed: {res.text}"

    # Exact max size (2 MB) succeeds
    exact_max = client.post(
        "/api/documents",
        headers=headers,
        files={"file": ("exact.txt", b"A" * (2 * 1024 * 1024), "text/plain")},
        data={"visibility": "private"},
    )
    assert exact_max.status_code == 201

    # Windows-style traversal and null byte in filename
    win_trav = client.post(
        "/api/documents",
        headers=headers,
        files={"file": ("..\\..\\windows\\win.txt", b"safe content", "text/plain")},
        data={"visibility": "private"},
    )
    assert win_trav.status_code == 201
    assert win_trav.json()["name"] == "win.txt"

    from app.services.document_service import sanitize_filename
    from app.services.exceptions import ValidationAppError
    import pytest

    with pytest.raises(ValidationAppError):
        sanitize_filename("bad\x00.txt")
    with pytest.raises(ValidationAppError):
        sanitize_filename("..")

    # Invalid magic bytes for PNG, JPEG, DOCX, DOC, binary null in TXT, non-UTF8 in TXT, dangerous prefixes
    invalid_samples = [
        ("fake.png", b"not-a-png", "image/png"),
        ("fake.jpg", b"not-a-jpeg", "image/jpeg"),
        ("fake.docx", b"not-a-zip", "application/zip"),
        ("fake.doc", b"not-ole2", "application/msword"),
        ("bin.txt", b"hello\x00world", "text/plain"),
        ("badutf8.txt", b"\xff\xfe\xfd", "text/plain"),
        ("elf.txt", b"\x7fELFbinary", "text/plain"),
        ("svg.md", b"<svg onload=alert(1)>", "text/markdown"),
    ]
    for fname, body, mime in invalid_samples:
        res = client.post(
            "/api/documents",
            headers=headers,
            files={"file": (fname, body, mime)},
            data={"visibility": "private"},
        )
        assert res.status_code == 400, f"Expected 400 for {fname}, got {res.status_code}"


def test_idor_private_sharing_and_filters(client: TestClient):
    import uuid

    _owner, owner_token = register_and_login(
        client, name="Doc Owner", username="docowner", email="docowner@uni.edu"
    )
    shared_user, shared_token = register_and_login(
        client, name="Shared Peer", username="sharedpeer", email="shared@uni.edu"
    )
    stranger, stranger_token = register_and_login(
        client, name="Stranger", username="strangeru", email="stranger@uni.edu"
    )

    h_owner = {"Authorization": f"Bearer {owner_token}"}
    h_shared = {"Authorization": f"Bearer {shared_token}"}
    h_stranger = {"Authorization": f"Bearer {stranger_token}"}

    # Owner uploads private document shared with shared_user
    up = client.post(
        "/api/documents",
        headers=h_owner,
        files={"file": ("private_share.pdf", PDF_SAMPLE, "application/pdf")},
        data={
            "visibility": "private",
            "document_type": "transcript",
            "allowed_user_ids": f'["{shared_user["id"]}"]',
        },
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]

    # Updating document_type on an already-private shared document preserves sharing grants
    patch_res = client.patch(
        f"/api/documents/{doc_id}",
        headers=h_owner,
        json={"visibility": "private", "document_type": "certificate"},
    )
    assert patch_res.status_code == 200
    assert shared_user["id"] in patch_res.json()["allowed_user_ids"]

    # Shared user sees it with shared_only=true and shared_with_me=True, and can download
    shared_list = client.get("/api/documents?shared_only=true", headers=h_shared)
    assert shared_list.status_code == 200
    assert len(shared_list.json()) == 1
    assert shared_list.json()[0]["shared_with_me"] is True

    dl_shared = client.post(f"/api/documents/{doc_id}/download", headers=h_shared, json={})
    assert dl_shared.status_code == 200
    assert dl_shared.headers.get("content-disposition", "").startswith('attachment; filename="private_share.pdf"')
    assert dl_shared.headers.get("x-content-type-options") == "nosniff"

    # Stranger IDOR checks across all endpoints
    assert client.get(f"/api/documents/{doc_id}", headers=h_stranger).status_code == 403
    assert client.post(f"/api/documents/{doc_id}/download", headers=h_stranger, json={}).status_code == 403
    assert client.get(f"/api/documents/{doc_id}/verify", headers=h_stranger).status_code == 403
    assert client.patch(f"/api/documents/{doc_id}", headers=h_stranger, json={"visibility": "public"}).status_code == 403
    assert client.delete(f"/api/documents/{doc_id}", headers=h_stranger).status_code == 403
    assert client.get(f"/api/sharing/documents/{doc_id}/permissions", headers=h_stranger).status_code == 403
    assert (
        client.delete(
            f"/api/sharing/documents/{doc_id}/permissions/{shared_user['id']}",
            headers=h_stranger,
        ).status_code
        == 403
    )

    # Non-existent random UUID returns 404 (not 500 or leak)
    missing_id = str(uuid.uuid4())
    assert client.get(f"/api/documents/{missing_id}", headers=h_stranger).status_code == 404
    assert stranger["id"] != shared_user["id"]
