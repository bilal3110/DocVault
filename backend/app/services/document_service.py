from datetime import datetime
from pathlib import Path
import re
import uuid

from sqlalchemy import and_, exists, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.encryption import EncryptionService, IntegrityVerificationError
from app.core.security import hash_secret, verify_secret
from app.models.document import Document, DocumentPermission
from app.models.user import User
from app.schemas.document import DocumentOut, DocumentUpdateRequest, DocumentVerifyOut
from app.services.audit_service import record_audit_event
from app.services.exceptions import (
    ForbiddenError,
    IntegrityAppError,
    NotFoundError,
    ValidationAppError,
)

ALLOWED_FILE_TYPES: dict[str, set[str]] = {
    ".pdf": {"application/pdf"},
    ".png": {"image/png"},
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
    },
    ".xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/zip",
    },
    ".pptx": {
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/zip",
    },
    ".doc": {"application/msword", "application/x-cfb"},
    ".xls": {"application/vnd.ms-excel", "application/x-cfb"},
    ".ppt": {"application/vnd.ms-powerpoint", "application/x-cfb"},
    ".txt": {"text/plain"},
    ".csv": {"text/csv", "application/csv", "text/plain", "application/vnd.ms-excel"},
    ".md": {"text/markdown", "text/x-markdown", "text/plain", "application/octet-stream"},
}

ZIP_MAGIC = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
DANGEROUS_TEXT_PREFIXES = (b"MZ", b"\x7fELF", b"#!", b"<script", b"<!DOCTYPE html", b"<html", b"<svg")


def sanitize_filename(raw_filename: str | None) -> str:
    if not raw_filename:
        raise ValidationAppError("Filename is required.")
    if "\x00" in raw_filename:
        raise ValidationAppError("Invalid filename.")
    base_name = Path(raw_filename.replace("\\", "/")).name.strip()
    base_name = re.sub(r"[\x00-\x1f\x7f]", "", base_name)
    if not base_name or base_name in {".", ".."}:
        raise ValidationAppError("Invalid filename.")
    if len(base_name) > 255:
        stem = Path(base_name).stem[:200]
        suffix = Path(base_name).suffix[:20]
        base_name = f"{stem}{suffix}"
    return base_name


def _validate_magic_bytes(ext: str, content: bytes) -> None:
    if ext == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise ValidationAppError("File content does not match PDF signature.")
    elif ext == ".png":
        if not content.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValidationAppError("File content does not match PNG signature.")
    elif ext in {".jpg", ".jpeg"}:
        if not content.startswith(b"\xff\xd8\xff"):
            raise ValidationAppError("File content does not match JPEG signature.")
    elif ext in {".docx", ".xlsx", ".pptx"}:
        if not any(content.startswith(sig) for sig in ZIP_MAGIC):
            raise ValidationAppError(f"File content does not match {ext} archive signature.")
    elif ext in {".doc", ".xls", ".ppt"}:
        if not content.startswith(OLE2_MAGIC):
            raise ValidationAppError(f"File content does not match {ext} document signature.")
    elif ext in {".txt", ".csv", ".md"}:
        if b"\x00" in content:
            raise ValidationAppError("Text files must not contain binary null bytes.")
        stripped = content.lstrip()
        lowered = stripped[:32].lower()
        if any(stripped.startswith(sig) or lowered.startswith(sig.lower()) for sig in DANGEROUS_TEXT_PREFIXES):
            raise ValidationAppError("Executable or active script content is not allowed.")
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValidationAppError("Text document must be valid UTF-8 encoded text.") from exc


def validate_uploaded_file(
    raw_filename: str | None,
    content_type: str | None,
    content: bytes,
    max_size_bytes: int,
) -> tuple[str, str, str]:
    filename = sanitize_filename(raw_filename)
    ext = Path(filename).suffix.lower()

    if ext not in ALLOWED_FILE_TYPES:
        allowed_list = ", ".join(sorted(ALLOWED_FILE_TYPES))
        raise ValidationAppError(
            f"Unsupported file format '{ext or 'none'}'. Allowed formats: {allowed_list}."
        )

    if len(content) == 0:
        raise ValidationAppError("Uploaded file is empty.")
    if len(content) > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        raise ValidationAppError(f"File exceeds the maximum allowed size of {max_mb:.1f} MB.")

    normalized_mime = (content_type or "").split(";")[0].strip().lower()
    if normalized_mime not in ALLOWED_FILE_TYPES[ext]:
        raise ValidationAppError(
            f"MIME type '{normalized_mime or 'unknown'}' is not valid for {ext} files."
        )

    _validate_magic_bytes(ext, content)
    return filename, ext, normalized_mime


def resolve_private_storage_file(storage_filename: str) -> Path:
    settings = get_settings()
    storage_root = settings.storage_path
    storage_root.mkdir(parents=True, exist_ok=True)
    candidate = (storage_root / storage_filename).resolve()
    if not candidate.is_relative_to(storage_root):
        raise ValidationAppError("Invalid storage reference.")
    return candidate


def remove_storage_file_quietly(storage_filename: str) -> None:
    try:
        path = resolve_private_storage_file(storage_filename)
        path.unlink(missing_ok=True)
    except OSError:
        pass


def document_to_out(doc: Document, actor: User) -> DocumentOut:
    is_owner = doc.owner_id == actor.id
    is_admin = actor.primary_role == "admin"
    has_grant = any(perm.user_id == actor.id for perm in doc.permissions)
    has_password = bool(doc.password_hash)

    if doc.visibility == "private":
        can_open_without_password = is_owner or has_grant
    else:
        can_open_without_password = is_owner or has_grant or not has_password

    allowed_ids = (
        [perm.user_id for perm in doc.permissions]
        if (is_owner or is_admin)
        else []
    )

    return DocumentOut(
        id=doc.id,
        name=doc.original_filename,
        mime_type=doc.mime_type,
        file_extension=doc.file_extension,
        document_type=doc.document_type,
        size=doc.file_size,
        visibility=doc.visibility,
        has_password=has_password,
        can_open_without_password=can_open_without_password,
        owner_id=doc.owner_id,
        owner_name=doc.owner.name if doc.owner else "Unknown",
        allowed_user_ids=allowed_ids,
        shared_with_me=(not is_owner and has_grant),
        sha256_hash=doc.sha256_hash,
        encryption_version=doc.encryption_version,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


def _load_document(db: Session, doc_id: uuid.UUID) -> Document:
    doc = db.execute(
        select(Document)
        .options(selectinload(Document.owner), selectinload(Document.permissions))
        .where(Document.id == doc_id)
    ).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("Document not found.")
    return doc


def _filter_valid_share_user_ids(
    db: Session,
    candidate_ids: list[uuid.UUID],
    owner_id: uuid.UUID,
) -> list[uuid.UUID]:
    unique_ids = [uid for uid in dict.fromkeys(candidate_ids) if uid != owner_id]
    if not unique_ids:
        return []
    return list(
        db.execute(
            select(User.id).where(User.id.in_(unique_ids), User.is_active.is_(True))
        ).scalars().all()
    )


def upload_document(
    db: Session,
    *,
    actor: User,
    raw_filename: str | None,
    content_type: str | None,
    content: bytes,
    visibility: str = "private",
    password: str | None = None,
    allowed_user_ids: list[uuid.UUID] | None = None,
    document_type: str = "other",
    ip_address: str | None = None,
) -> DocumentOut:
    if not actor.can_upload:
        record_audit_event(
            db,
            action="DOCUMENT_UPLOAD",
            outcome="denied",
            actor=actor,
            target_type="document",
            detail="Upload blocked by administrator policy",
            ip_address=ip_address,
        )
        db.commit()
        raise ForbiddenError("Document uploads are currently disabled for your account.")

    if visibility not in {"private", "public"}:
        raise ValidationAppError("Visibility must be 'private' or 'public'.")
    if document_type not in {"transcript", "certificate", "assignment", "other"}:
        raise ValidationAppError("Invalid document type.")

    clean_password = password if (visibility == "public" and password) else None
    if clean_password is not None and len(clean_password) < 4:
        raise ValidationAppError("Public document password must be at least 4 characters.")

    settings = get_settings()
    filename, ext, mime_type = validate_uploaded_file(
        raw_filename,
        content_type,
        content,
        settings.MAX_UPLOAD_SIZE_BYTES,
    )

    doc_id = uuid.uuid4()
    storage_filename = f"{uuid.uuid4()}.enc"
    storage_file = resolve_private_storage_file(storage_filename)

    encryption = EncryptionService(settings.MASTER_ENCRYPTION_KEY)
    envelope = encryption.encrypt_document(content, doc_id)

    valid_share_ids: list[uuid.UUID] = []
    if allowed_user_ids:
        valid_share_ids = _filter_valid_share_user_ids(db, allowed_user_ids, actor.id)

    storage_file.write_bytes(envelope.ciphertext)
    try:
        doc = Document(
            id=doc_id,
            owner_id=actor.id,
            original_filename=filename,
            storage_filename=storage_filename,
            mime_type=mime_type,
            file_extension=ext,
            document_type=document_type,
            file_size=len(content),
            visibility=visibility,
            password_hash=hash_secret(clean_password) if clean_password else None,
            sha256_hash=envelope.sha256_hash,
            encryption_nonce=envelope.file_nonce_b64,
            wrapped_dek=envelope.wrapped_dek_b64,
            dek_nonce=envelope.dek_nonce_b64,
            encryption_version=envelope.encryption_version,
        )
        db.add(doc)
        db.flush()

        for target_uid in valid_share_ids:
            db.add(
                DocumentPermission(
                    document_id=doc.id,
                    user_id=target_uid,
                    permission="viewer",
                    granted_by=actor.id,
                )
            )

        record_audit_event(
            db,
            action="DOCUMENT_UPLOAD",
            outcome="success",
            actor=actor,
            target_type="document",
            target_id=doc.id,
            detail=f"Uploaded {filename} ({visibility}, {len(content)} bytes)",
            ip_address=ip_address,
        )
        db.commit()
    except Exception:
        db.rollback()
        remove_storage_file_quietly(storage_filename)
        raise

    reloaded = _load_document(db, doc_id)
    return document_to_out(reloaded, actor)


def list_documents(
    db: Session,
    *,
    actor: User,
    q: str | None = None,
    visibility: str | None = None,
    document_type: str | None = None,
    owner_id: uuid.UUID | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    shared_only: bool = False,
) -> list[DocumentOut]:
    permission_exists = exists().where(
        and_(
            DocumentPermission.document_id == Document.id,
            DocumentPermission.user_id == actor.id,
        )
    )

    stmt = (
        select(Document)
        .options(selectinload(Document.owner), selectinload(Document.permissions))
        .where(
            or_(
                Document.owner_id == actor.id,
                Document.visibility == "public",
                permission_exists,
            )
        )
        .order_by(Document.created_at.desc())
    )

    if shared_only:
        stmt = stmt.where(and_(Document.owner_id != actor.id, permission_exists))
    if q:
        stmt = stmt.where(Document.original_filename.ilike(f"%{q.strip()}%"))
    if visibility in {"private", "public"}:
        stmt = stmt.where(Document.visibility == visibility)
    if document_type in {"transcript", "certificate", "assignment", "other"}:
        stmt = stmt.where(Document.document_type == document_type)
    if owner_id is not None:
        stmt = stmt.where(Document.owner_id == owner_id)
    if date_from is not None:
        stmt = stmt.where(Document.created_at >= date_from)
    if date_to is not None:
        stmt = stmt.where(Document.created_at <= date_to)

    docs = db.execute(stmt).scalars().all()
    return [document_to_out(doc, actor) for doc in docs]


def get_document_metadata(
    db: Session,
    *,
    doc_id: uuid.UUID,
    actor: User,
    ip_address: str | None = None,
) -> DocumentOut:
    doc = _load_document(db, doc_id)
    is_owner = doc.owner_id == actor.id
    has_grant = any(perm.user_id == actor.id for perm in doc.permissions)

    if doc.visibility == "private" and not (is_owner or has_grant):
        record_audit_event(
            db,
            action="DOCUMENT_METADATA_DENIED",
            outcome="denied",
            actor=actor,
            target_type="document",
            target_id=doc.id,
            detail="Unauthorized metadata access attempt on private document",
            ip_address=ip_address,
        )
        db.commit()
        raise ForbiddenError("You do not have permission to access this document.")

    return document_to_out(doc, actor)


def authorize_and_decrypt_document(
    db: Session,
    *,
    doc_id: uuid.UUID,
    actor: User,
    password: str | None = None,
    ip_address: str | None = None,
) -> tuple[bytes, Document]:
    doc = _load_document(db, doc_id)
    is_owner = doc.owner_id == actor.id
    has_grant = any(perm.user_id == actor.id for perm in doc.permissions)

    if doc.visibility == "private":
        if not (is_owner or has_grant):
            record_audit_event(
                db,
                action="DOCUMENT_DOWNLOAD_DENIED",
                outcome="denied",
                actor=actor,
                target_type="document",
                target_id=doc.id,
                detail="Unauthorized download attempt on private document",
                ip_address=ip_address,
            )
            db.commit()
            raise ForbiddenError("You do not have permission to download this private document.")
    else:
        if not (is_owner or has_grant) and doc.password_hash:
            if not password:
                raise ForbiddenError(
                    "Document password is required.",
                    code="PASSWORD_REQUIRED",
                )
            if not verify_secret(password, doc.password_hash):
                record_audit_event(
                    db,
                    action="DOCUMENT_DOWNLOAD_DENIED",
                    outcome="denied",
                    actor=actor,
                    target_type="document",
                    target_id=doc.id,
                    detail="Incorrect document password entered",
                    ip_address=ip_address,
                )
                db.commit()
                raise ForbiddenError(
                    "Incorrect document password.",
                    code="INVALID_DOCUMENT_PASSWORD",
                )

    storage_file = resolve_private_storage_file(doc.storage_filename)
    if not storage_file.exists():
        record_audit_event(
            db,
            action="DOCUMENT_INTEGRITY_FAILED",
            outcome="failure",
            actor=actor,
            target_type="document",
            target_id=doc.id,
            detail="Encrypted storage file missing",
            ip_address=ip_address,
        )
        db.commit()
        raise IntegrityAppError("Encrypted document payload could not be located.")

    ciphertext = storage_file.read_bytes()
    encryption = EncryptionService()
    try:
        plaintext = encryption.decrypt_and_verify(
            ciphertext=ciphertext,
            document_id=doc.id,
            file_nonce_b64=doc.encryption_nonce,
            wrapped_dek_b64=doc.wrapped_dek,
            dek_nonce_b64=doc.dek_nonce,
            expected_sha256=doc.sha256_hash,
        )
    except IntegrityVerificationError as exc:
        record_audit_event(
            db,
            action="DOCUMENT_INTEGRITY_FAILED",
            outcome="failure",
            actor=actor,
            target_type="document",
            target_id=doc.id,
            detail=str(exc),
            ip_address=ip_address,
        )
        db.commit()
        raise IntegrityAppError(
            "Document integrity verification failed. Access blocked for safety."
        ) from exc

    record_audit_event(
        db,
        action="DOCUMENT_DOWNLOAD",
        outcome="success",
        actor=actor,
        target_type="document",
        target_id=doc.id,
        detail=f"Downloaded {doc.original_filename}",
        ip_address=ip_address,
    )
    db.commit()
    return plaintext, doc


def verify_document_integrity(
    db: Session,
    *,
    doc_id: uuid.UUID,
    actor: User,
    ip_address: str | None = None,
) -> DocumentVerifyOut:
    doc = _load_document(db, doc_id)
    is_owner = doc.owner_id == actor.id
    has_grant = any(perm.user_id == actor.id for perm in doc.permissions)
    is_admin = actor.primary_role == "admin"

    if doc.visibility == "private" and not (is_owner or has_grant or is_admin):
        raise ForbiddenError("You do not have permission to verify this document.")

    storage_file = resolve_private_storage_file(doc.storage_filename)
    if not storage_file.exists():
        record_audit_event(
            db,
            action="DOCUMENT_INTEGRITY_FAILED",
            outcome="failure",
            actor=actor,
            target_type="document",
            target_id=doc.id,
            detail="Integrity check failed: encrypted payload missing",
            ip_address=ip_address,
        )
        db.commit()
        return DocumentVerifyOut(
            id=doc.id,
            name=doc.original_filename,
            sha256_hash=doc.sha256_hash,
            integrity_valid=False,
            detail="Encrypted document payload is missing.",
        )

    encryption = EncryptionService()
    try:
        encryption.decrypt_and_verify(
            ciphertext=storage_file.read_bytes(),
            document_id=doc.id,
            file_nonce_b64=doc.encryption_nonce,
            wrapped_dek_b64=doc.wrapped_dek,
            dek_nonce_b64=doc.dek_nonce,
            expected_sha256=doc.sha256_hash,
        )
    except IntegrityVerificationError:
        record_audit_event(
            db,
            action="DOCUMENT_INTEGRITY_FAILED",
            outcome="failure",
            actor=actor,
            target_type="document",
            target_id=doc.id,
            detail="Integrity check detected tampering or corruption",
            ip_address=ip_address,
        )
        db.commit()
        return DocumentVerifyOut(
            id=doc.id,
            name=doc.original_filename,
            sha256_hash=doc.sha256_hash,
            integrity_valid=False,
            detail="Integrity verification failed: file may have been modified or corrupted.",
        )

    record_audit_event(
        db,
        action="DOCUMENT_INTEGRITY_VERIFIED",
        outcome="success",
        actor=actor,
        target_type="document",
        target_id=doc.id,
        detail="AES-256-GCM tag and SHA-256 digest verified",
        ip_address=ip_address,
    )
    db.commit()
    return DocumentVerifyOut(
        id=doc.id,
        name=doc.original_filename,
        sha256_hash=doc.sha256_hash,
        integrity_valid=True,
        detail="AES-256-GCM authentication tag and SHA-256 hash verified.",
    )


def update_document(
    db: Session,
    *,
    doc_id: uuid.UUID,
    actor: User,
    payload: DocumentUpdateRequest,
    ip_address: str | None = None,
) -> DocumentOut:
    doc = _load_document(db, doc_id)
    if doc.owner_id != actor.id:
        record_audit_event(
            db,
            action="DOCUMENT_UPDATE_DENIED",
            outcome="denied",
            actor=actor,
            target_type="document",
            target_id=doc.id,
            detail="Non-owner attempted to modify document settings",
            ip_address=ip_address,
        )
        db.commit()
        raise ForbiddenError("Only the document owner can update document settings.")

    was_public = doc.visibility == "public"
    next_visibility = payload.visibility or doc.visibility
    doc.visibility = next_visibility
    if payload.document_type is not None:
        doc.document_type = payload.document_type

    if next_visibility == "private":
        doc.password_hash = None
        if payload.allowed_user_ids is not None:
            valid_ids = _filter_valid_share_user_ids(db, payload.allowed_user_ids, actor.id)
            doc.permissions.clear()
            db.flush()
            for uid in valid_ids:
                doc.permissions.append(
                    DocumentPermission(
                        document_id=doc.id,
                        user_id=uid,
                        permission="viewer",
                        granted_by=actor.id,
                    )
                )
        elif was_public and payload.visibility == "private":
            doc.permissions.clear()
    else:
        if payload.password is not None:
            doc.password_hash = hash_secret(payload.password) if payload.password != "" else None
        if payload.allowed_user_ids is not None:
            valid_ids = _filter_valid_share_user_ids(db, payload.allowed_user_ids, actor.id)
            doc.permissions.clear()
            db.flush()
            for uid in valid_ids:
                doc.permissions.append(
                    DocumentPermission(
                        document_id=doc.id,
                        user_id=uid,
                        permission="viewer",
                        granted_by=actor.id,
                    )
                )

    record_audit_event(
        db,
        action="DOCUMENT_UPDATE",
        outcome="success",
        actor=actor,
        target_type="document",
        target_id=doc.id,
        detail=f"Updated settings for {doc.original_filename} (visibility={doc.visibility})",
        ip_address=ip_address,
    )
    db.commit()

    reloaded = _load_document(db, doc.id)
    return document_to_out(reloaded, actor)


def delete_document(
    db: Session,
    *,
    doc_id: uuid.UUID,
    actor: User,
    ip_address: str | None = None,
) -> None:
    doc = _load_document(db, doc_id)
    if doc.owner_id != actor.id:
        record_audit_event(
            db,
            action="DOCUMENT_DELETE_DENIED",
            outcome="denied",
            actor=actor,
            target_type="document",
            target_id=doc.id,
            detail="Non-owner attempted to delete document",
            ip_address=ip_address,
        )
        db.commit()
        raise ForbiddenError("Only the document owner can delete this document.")

    storage_filename = doc.storage_filename
    original_filename = doc.original_filename
    db.delete(doc)
    record_audit_event(
        db,
        action="DOCUMENT_DELETE",
        outcome="success",
        actor=actor,
        target_type="document",
        target_id=doc_id,
        detail=f"Deleted document {original_filename}",
        ip_address=ip_address,
    )
    db.commit()
    remove_storage_file_quietly(storage_filename)
