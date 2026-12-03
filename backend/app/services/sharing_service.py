import uuid

from sqlalchemy import and_, select
from sqlalchemy.orm import Session, selectinload

from app.models.document import Document, DocumentPermission
from app.models.user import User
from app.schemas.sharing import SharePermissionOut
from app.services.audit_service import record_audit_event
from app.services.exceptions import ForbiddenError, NotFoundError, ValidationAppError


def _get_owned_document(
    db: Session,
    doc_id: uuid.UUID,
    actor: User,
    action_on_deny: str,
    ip_address: str | None,
) -> Document:
    doc = db.execute(select(Document).where(Document.id == doc_id)).scalar_one_or_none()
    if doc is None:
        raise NotFoundError("Document not found.")
    if doc.owner_id != actor.id:
        record_audit_event(
            db,
            action=action_on_deny,
            outcome="denied",
            actor=actor,
            target_type="document",
            target_id=doc.id,
            detail="Non-owner attempted to manage sharing permissions",
            ip_address=ip_address,
        )
        db.commit()
        raise ForbiddenError("Only the document owner can manage sharing permissions.")
    return doc


def _perm_to_out(perm: DocumentPermission) -> SharePermissionOut:
    return SharePermissionOut(
        id=perm.id,
        document_id=perm.document_id,
        user_id=perm.user_id,
        username=perm.user.username if perm.user else "",
        name=perm.user.name if perm.user else "",
        permission=perm.permission,
        granted_by=perm.granted_by,
        created_at=perm.created_at,
    )


def list_permissions(
    db: Session,
    *,
    doc_id: uuid.UUID,
    actor: User,
    ip_address: str | None = None,
) -> list[SharePermissionOut]:
    _get_owned_document(db, doc_id, actor, "SHARING_LIST_DENIED", ip_address)
    perms = db.execute(
        select(DocumentPermission)
        .options(selectinload(DocumentPermission.user))
        .where(DocumentPermission.document_id == doc_id)
        .order_by(DocumentPermission.created_at.asc())
    ).scalars().all()
    return [_perm_to_out(perm) for perm in perms]


def grant_permission(
    db: Session,
    *,
    doc_id: uuid.UUID,
    actor: User,
    target_user_id: uuid.UUID,
    permission: str = "viewer",
    ip_address: str | None = None,
) -> SharePermissionOut:
    doc = _get_owned_document(db, doc_id, actor, "SHARING_GRANT_DENIED", ip_address)
    if target_user_id == actor.id:
        raise ValidationAppError("Document owner already has full access.")

    target_user = db.execute(
        select(User).where(User.id == target_user_id, User.is_active.is_(True))
    ).scalar_one_or_none()
    if target_user is None:
        raise NotFoundError("Target user not found.")

    perm = db.execute(
        select(DocumentPermission)
        .options(selectinload(DocumentPermission.user))
        .where(
            and_(
                DocumentPermission.document_id == doc.id,
                DocumentPermission.user_id == target_user.id,
            )
        )
    ).scalar_one_or_none()
    if perm is None:
        perm = DocumentPermission(
            document_id=doc.id,
            user_id=target_user.id,
            permission=permission,
            granted_by=actor.id,
        )
        db.add(perm)
        db.flush()
    else:
        perm.permission = permission
        perm.granted_by = actor.id

    record_audit_event(
        db,
        action="SHARING_GRANT",
        outcome="success",
        actor=actor,
        target_type="permission",
        target_id=doc.id,
        detail=f"Granted {permission} access on {doc.original_filename} to @{target_user.username}",
        ip_address=ip_address,
    )
    db.commit()

    reloaded = db.execute(
        select(DocumentPermission)
        .options(selectinload(DocumentPermission.user))
        .where(DocumentPermission.id == perm.id)
    ).scalar_one()
    return _perm_to_out(reloaded)


def revoke_permission(
    db: Session,
    *,
    doc_id: uuid.UUID,
    actor: User,
    target_user_id: uuid.UUID,
    ip_address: str | None = None,
) -> None:
    doc = _get_owned_document(db, doc_id, actor, "SHARING_REVOKE_DENIED", ip_address)
    perm = db.execute(
        select(DocumentPermission).where(
            and_(
                DocumentPermission.document_id == doc.id,
                DocumentPermission.user_id == target_user_id,
            )
        )
    ).scalar_one_or_none()
    if perm is None:
        raise NotFoundError("Sharing permission not found for this user.")

    db.delete(perm)
    record_audit_event(
        db,
        action="SHARING_REVOKE",
        outcome="success",
        actor=actor,
        target_type="permission",
        target_id=doc.id,
        detail=f"Revoked access on {doc.original_filename} for user {target_user_id}",
        ip_address=ip_address,
    )
    db.commit()
