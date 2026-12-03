import base64
import os
import uuid

from fastapi.testclient import TestClient
import pytest

from app.core.encryption import EncryptionService, IntegrityVerificationError
from tests.conftest import login_admin, register_and_login


def test_envelope_encryption_and_tamper_detection():
    master_key = base64.b64encode(os.urandom(32)).decode("ascii")
    service = EncryptionService(master_key)
    doc_id = uuid.uuid4()
    plaintext = b"%PDF-1.4\nConfidential academic transcript content\n"

    env1 = service.encrypt_document(plaintext, doc_id)
    env2 = service.encrypt_document(plaintext, doc_id)

    assert env1.ciphertext != plaintext
    assert env1.file_nonce_b64 != env2.file_nonce_b64
    assert env1.wrapped_dek_b64 != env2.wrapped_dek_b64
    assert env1.sha256_hash == env2.sha256_hash

    decrypted = service.decrypt_and_verify(
        ciphertext=env1.ciphertext,
        document_id=doc_id,
        file_nonce_b64=env1.file_nonce_b64,
        wrapped_dek_b64=env1.wrapped_dek_b64,
        dek_nonce_b64=env1.dek_nonce_b64,
        expected_sha256=env1.sha256_hash,
    )
    assert decrypted == plaintext

    # Tampered ciphertext fails AES-GCM verification
    tampered = bytearray(env1.ciphertext)
    tampered[0] ^= 0xFF
    with pytest.raises(IntegrityVerificationError):
        service.decrypt_and_verify(
            ciphertext=bytes(tampered),
            document_id=doc_id,
            file_nonce_b64=env1.file_nonce_b64,
            wrapped_dek_b64=env1.wrapped_dek_b64,
            dek_nonce_b64=env1.dek_nonce_b64,
            expected_sha256=env1.sha256_hash,
        )

    # Wrong document_id (AAD mismatch) fails
    with pytest.raises(IntegrityVerificationError):
        service.decrypt_and_verify(
            ciphertext=env1.ciphertext,
            document_id=uuid.uuid4(),
            file_nonce_b64=env1.file_nonce_b64,
            wrapped_dek_b64=env1.wrapped_dek_b64,
            dek_nonce_b64=env1.dek_nonce_b64,
            expected_sha256=env1.sha256_hash,
        )

    # Mismatched expected SHA-256 fails
    with pytest.raises(IntegrityVerificationError):
        service.decrypt_and_verify(
            ciphertext=env1.ciphertext,
            document_id=doc_id,
            file_nonce_b64=env1.file_nonce_b64,
            wrapped_dek_b64=env1.wrapped_dek_b64,
            dek_nonce_b64=env1.dek_nonce_b64,
            expected_sha256="0" * 64,
        )


def test_modified_encrypted_file_detected_and_logged(client: TestClient, test_env):
    _user, token = register_and_login(
        client,
        name="Integrity Tester",
        username="inttester",
        email="int@university.edu",
    )
    headers = {"Authorization": f"Bearer {token}"}
    pdf_bytes = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF"

    upload_res = client.post(
        "/api/documents",
        headers=headers,
        files={"file": ("transcript.pdf", pdf_bytes, "application/pdf")},
        data={"visibility": "private", "document_type": "transcript"},
    )
    assert upload_res.status_code == 201, upload_res.text
    doc = upload_res.json()

    # Verify stored file is encrypted (not plaintext) and uses UUID filename
    stored_files = list(test_env["storage_dir"].glob("*.enc"))
    assert len(stored_files) == 1
    assert stored_files[0].name != "transcript.pdf"
    assert stored_files[0].read_bytes() != pdf_bytes

    # Integrity verify passes initially
    verify_ok = client.get(f"/api/documents/{doc['id']}/verify", headers=headers)
    assert verify_ok.status_code == 200
    assert verify_ok.json()["integrity_valid"] is True

    # Tamper with stored ciphertext on disk
    tampered = bytearray(stored_files[0].read_bytes())
    tampered[-1] ^= 0xFF
    stored_files[0].write_bytes(bytes(tampered))

    # Integrity check detects tampering
    verify_fail = client.get(f"/api/documents/{doc['id']}/verify", headers=headers)
    assert verify_fail.status_code == 200
    assert verify_fail.json()["integrity_valid"] is False

    # Download refuses to serve corrupted/tampered document
    dl_fail = client.post(f"/api/documents/{doc['id']}/download", headers=headers, json={})
    assert dl_fail.status_code == 422

    # Admin audit logs contain DOCUMENT_INTEGRITY_FAILED events
    _admin, admin_token = login_admin(client)
    logs_res = client.get(
        "/api/admin/audit-logs?action=DOCUMENT_INTEGRITY_FAILED",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert logs_res.status_code == 200
    assert logs_res.json()["total"] >= 2


def test_tampered_metadata_and_missing_encrypted_file(client: TestClient, test_env):
    from sqlalchemy import select
    from app.models.document import Document

    _user, token = register_and_login(
        client,
        name="Key Tamper Tester",
        username="keytamper",
        email="keytamper@university.edu",
    )
    headers = {"Authorization": f"Bearer {token}"}
    pdf_bytes = b"%PDF-1.4\nTamper test\n%%EOF"

    up = client.post(
        "/api/documents",
        headers=headers,
        files={"file": ("keytest.pdf", pdf_bytes, "application/pdf")},
        data={"visibility": "private"},
    )
    assert up.status_code == 201
    doc_id = uuid.UUID(up.json()["id"])

    # Corrupt wrapped_dek in DB -> decrypt & verify must fail cleanly
    with test_env["session_factory"]() as session:
        doc = session.execute(select(Document).where(Document.id == doc_id)).scalar_one()
        orig_dek = doc.wrapped_dek
        doc.wrapped_dek = base64.b64encode(b"corrupted" * 6).decode("ascii")
        session.commit()

    verify_bad_dek = client.get(f"/api/documents/{doc_id}/verify", headers=headers)
    assert verify_bad_dek.status_code == 200
    assert verify_bad_dek.json()["integrity_valid"] is False
    assert client.post(f"/api/documents/{doc_id}/download", headers=headers, json={}).status_code == 422

    # Restore wrapped_dek, then delete encrypted file from disk -> 422 on download, valid=False on verify
    with test_env["session_factory"]() as session:
        doc = session.execute(select(Document).where(Document.id == doc_id)).scalar_one()
        doc.wrapped_dek = orig_dek
        storage_file = test_env["storage_dir"] / doc.storage_filename
        session.commit()

    storage_file.unlink()
    verify_missing = client.get(f"/api/documents/{doc_id}/verify", headers=headers)
    assert verify_missing.status_code == 200
    assert verify_missing.json()["integrity_valid"] is False
    assert client.post(f"/api/documents/{doc_id}/download", headers=headers, json={}).status_code == 422
