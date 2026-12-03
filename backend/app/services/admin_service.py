import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.security import hash_secret
from app.models.audit_log import AuditLog
from app.models.document import Document, DocumentPermission
from app.models.role import UserRole
from app.models.user import User
from app.schemas.admin import (
    AdminCreateUserRequest,
    AdminUpdateUserRequest,
    AuditLogListResponse,
    AuditLogOut,
)
from app.schemas.auth import UserPublic
from app.schemas.document import DocumentOut
from app.services.audit_service import record_audit_event
from app.services.auth_service import get_role_by_name, load_user_with_roles, user_to_public
from app.services.document_service import (
    _filter_valid_share_user_ids,
    _load_document,
    document_to_out,
    remove_storage_file_quietly,
)
from app.services.exceptions import ConflictError, NotFoundError, ValidationAppError


def list_users(db: Session, *, exclude_user_id: uuid.UUID | None = None) -> list[UserPublic]:
    stmt = (
        select(User)
        .options(selectinload(User.user_roles).selectinload(UserRole.role))
        .order_by(User.created_at.desc())
    )
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    users = db.execute(stmt).scalars().all()
    return [user_to_public(user) for user in users]


def create_user(
    db: Session,
    *,
    actor: User,
    payload: AdminCreateUserRequest,
    ip_address: str | None = None,
) -> UserPublic:
    if db.execute(select(User).where(User.username == payload.username)).scalar_one_or_none() is not None:
        raise ConflictError("That username is already in use.")

    if db.execute(select(User).where(User.email == payload.email)).scalar_one_or_none() is not None:
        raise ConflictError("An account with this email already exists.")

    role = get_role_by_name(db, payload.role)
    user = User(
        name=payload.name,
        username=payload.username,
        email=payload.email,
        password_hash=hash_secret(payload.password),
        can_upload=payload.can_upload,
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role_id=role.id))

    record_audit_event(
        db,
        action="ADMIN_USER_CREATE",
        outcome="success",
        actor=actor,
        target_type="user",
        target_id=user.id,
        detail=f"Admin created user @{user.username} with role {payload.role}",
        ip_address=ip_address,
    )
    db.commit()

    reloaded = load_user_with_roles(db, user.id)
    assert reloaded is not None
    return user_to_public(reloaded)


def update_user(
    db: Session,
    *,
    actor: User,
    user_id: uuid.UUID,
    payload: AdminUpdateUserRequest,
    ip_address: str | None = None,
) -> UserPublic:
    user = load_user_with_roles(db, user_id)
    if user is None:
        raise NotFoundError("User not found.")

    if payload.username is not None and payload.username != user.username:
        dup = db.execute(
            select(User).where(User.username == payload.username, User.id != user.id)
        ).scalar_one_or_none()
        if dup is not None:
            raise ConflictError("That username is already in use.")
        user.username = payload.username

    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.password is not None:
        user.password_hash = hash_secret(payload.password)
    if payload.can_upload is not None:
        user.can_upload = payload.can_upload
    if payload.is_active is not None:
        if user.id == actor.id and not payload.is_active:
            raise ValidationAppError("You cannot disable your own administrator account.")
        user.is_active = payload.is_active

    if payload.role is not None:
        if user.id == actor.id and payload.role != "admin":
            raise ValidationAppError("You cannot remove your own administrator role.")
        role = get_role_by_name(db, payload.role)
        user.user_roles.clear()
        db.flush()
        user.user_roles.append(UserRole(user_id=user.id, role_id=role.id))

    record_audit_event(
        db,
        action="ADMIN_USER_UPDATE",
        outcome="success",
        actor=actor,
        target_type="user",
        target_id=user.id,
        detail=f"Admin updated user @{user.username}",
        ip_address=ip_address,
    )
    db.commit()

    reloaded = load_user_with_roles(db, user.id)
    assert reloaded is not None
    return user_to_public(reloaded)


def assign_role(
    db: Session,
    *,
    actor: User,
    user_id: uuid.UUID,
    role_name: str,
    ip_address: str | None = None,
) -> UserPublic:
    return update_user(
        db,
        actor=actor,
        user_id=user_id,
        payload=AdminUpdateUserRequest(role=role_name),
        ip_address=ip_address,
    )


def delete_user(
    db: Session,
    *,
    actor: User,
    user_id: uuid.UUID,
    ip_address: str | None = None,
) -> None:
    if user_id == actor.id:
        raise ValidationAppError("You cannot delete your own administrator account.")

    user = load_user_with_roles(db, user_id)
    if user is None:
        raise NotFoundError("User not found.")

    storage_files = list(
        db.execute(select(Document.storage_filename).where(Document.owner_id == user_id)).scalars().all()
    )
    target_username = user.username

    db.delete(user)
    record_audit_event(
        db,
        action="ADMIN_USER_DELETE",
        outcome="success",
        actor=actor,
        target_type="user",
        target_id=user_id,
        detail=f"Admin deleted user @{target_username} and {len(storage_files)} owned document(s)",
        ip_address=ip_address,
    )
    db.commit()

    for storage_filename in storage_files:
        remove_storage_file_quietly(storage_filename)


def list_user_documents(
    db: Session,
    *,
    actor: User,
    user_id: uuid.UUID,
) -> list[DocumentOut]:
    user = load_user_with_roles(db, user_id)
    if user is None:
        raise NotFoundError("User not found.")

    docs = db.execute(
        select(Document)
        .options(selectinload(Document.owner), selectinload(Document.permissions))
        .where(Document.owner_id == user_id)
        .order_by(Document.created_at.desc())
    ).scalars().all()
    return [document_to_out(doc, actor) for doc in docs]


def update_public_document_password(
    db: Session,
    *,
    actor: User,
    doc_id: uuid.UUID,
    password: str,
    ip_address: str | None = None,
) -> DocumentOut:
    doc = _load_document(db, doc_id)
    if doc.visibility != "public":
        raise ValidationAppError("Only public document passwords can be managed by administrators.")

    doc.password_hash = hash_secret(password) if password != "" else None
    record_audit_event(
        db,
        action="ADMIN_DOCUMENT_UPDATE",
        outcome="success",
        actor=actor,
        target_type="document",
        target_id=doc.id,
        detail=f"Admin updated document password for {doc.original_filename}",
        ip_address=ip_address,
    )
    db.commit()
    reloaded = _load_document(db, doc.id)
    return document_to_out(reloaded, actor)


def update_public_document_access(
    db: Session,
    *,
    actor: User,
    doc_id: uuid.UUID,
    allowed_user_ids: list[uuid.UUID],
    ip_address: str | None = None,
) -> DocumentOut:
    doc = _load_document(db, doc_id)
    if doc.visibility != "public":
        raise ValidationAppError("Only public document sharing access can be managed here.")

    valid_ids = _filter_valid_share_user_ids(db, allowed_user_ids, doc.owner_id)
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
        action="ADMIN_DOCUMENT_UPDATE",
        outcome="success",
        actor=actor,
        target_type="document",
        target_id=doc.id,
        detail=f"Admin updated password-free access list ({len(valid_ids)} users) for {doc.original_filename}",
        ip_address=ip_address,
    )
    db.commit()
    reloaded = _load_document(db, doc.id)
    return document_to_out(reloaded, actor)


def delete_any_document(
    db: Session,
    *,
    actor: User,
    doc_id: uuid.UUID,
    ip_address: str | None = None,
) -> None:
    doc = _load_document(db, doc_id)
    storage_filename = doc.storage_filename
    original_filename = doc.original_filename

    db.delete(doc)
    record_audit_event(
        db,
        action="ADMIN_DOCUMENT_DELETE",
        outcome="success",
        actor=actor,
        target_type="document",
        target_id=doc_id,
        detail=f"Admin deleted document {original_filename}",
        ip_address=ip_address,
    )
    db.commit()
    remove_storage_file_quietly(storage_filename)


def list_audit_logs(
    db: Session,
    *,
    action: str | None = None,
    outcome: str | None = None,
    actor_username: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> AuditLogListResponse:
    base_stmt = select(AuditLog)
    count_stmt = select(func.count()).select_from(AuditLog)

    if action:
        base_stmt = base_stmt.where(AuditLog.action == action.strip())
        count_stmt = count_stmt.where(AuditLog.action == action.strip())
    if outcome:
        base_stmt = base_stmt.where(AuditLog.outcome == outcome.strip())
        count_stmt = count_stmt.where(AuditLog.outcome == outcome.strip())
    if actor_username:
        uname = actor_username.strip().lower()
        base_stmt = base_stmt.where(AuditLog.actor_username.ilike(f"%{uname}%"))
        count_stmt = count_stmt.where(AuditLog.actor_username.ilike(f"%{uname}%"))

    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(
        base_stmt.order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)
    ).scalars().all()

    return AuditLogListResponse(
        items=[
            AuditLogOut(
                id=row.id,
                actor_id=row.actor_id,
                actor_username=row.actor_username,
                action=row.action,
                target_type=row.target_type,
                target_id=row.target_id,
                outcome=row.outcome,
                detail=row.detail,
                ip_address=row.ip_address,
                created_at=row.created_at,
            )
            for row in rows
        ],
        total=total,
    )
