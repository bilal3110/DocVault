import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_admin
from app.core.database import get_db
from app.models.user import User
from app.schemas.admin import (
    AdminCreateUserRequest,
    AdminDocumentAccessRequest,
    AdminDocumentPasswordRequest,
    AdminRoleAssignRequest,
    AdminUpdateUserRequest,
    AuditLogListResponse,
)
from app.schemas.auth import MessageResponse, UserPublic
from app.schemas.document import DocumentOut
from app.services import admin_service

router = APIRouter(prefix="/api/admin", tags=["Administration"])


@router.get("/users", response_model=list[UserPublic])
def list_users(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[UserPublic]:
    return admin_service.list_users(db, exclude_user_id=current_admin.id)


@router.post("/users", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminCreateUserRequest,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserPublic:
    return admin_service.create_user(
        db,
        actor=current_admin,
        payload=payload,
        ip_address=get_client_ip(request),
    )


@router.patch("/users/{user_id}", response_model=UserPublic)
def update_user(
    user_id: uuid.UUID,
    payload: AdminUpdateUserRequest,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserPublic:
    return admin_service.update_user(
        db,
        actor=current_admin,
        user_id=user_id,
        payload=payload,
        ip_address=get_client_ip(request),
    )


@router.put("/users/{user_id}/role", response_model=UserPublic)
def assign_role(
    user_id: uuid.UUID,
    payload: AdminRoleAssignRequest,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserPublic:
    return admin_service.assign_role(
        db,
        actor=current_admin,
        user_id=user_id,
        role_name=payload.role,
        ip_address=get_client_ip(request),
    )


@router.delete("/users/{user_id}", response_model=MessageResponse)
def delete_user(
    user_id: uuid.UUID,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    admin_service.delete_user(
        db,
        actor=current_admin,
        user_id=user_id,
        ip_address=get_client_ip(request),
    )
    return MessageResponse(message="User and owned documents deleted successfully.")


@router.get("/users/{user_id}/documents", response_model=list[DocumentOut])
def list_user_documents(
    user_id: uuid.UUID,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[DocumentOut]:
    return admin_service.list_user_documents(db, actor=current_admin, user_id=user_id)


@router.patch("/documents/{doc_id}/password", response_model=DocumentOut)
def update_document_password(
    doc_id: uuid.UUID,
    payload: AdminDocumentPasswordRequest,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DocumentOut:
    return admin_service.update_public_document_password(
        db,
        actor=current_admin,
        doc_id=doc_id,
        password=payload.password,
        ip_address=get_client_ip(request),
    )


@router.put("/documents/{doc_id}/access", response_model=DocumentOut)
def update_document_access(
    doc_id: uuid.UUID,
    payload: AdminDocumentAccessRequest,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DocumentOut:
    return admin_service.update_public_document_access(
        db,
        actor=current_admin,
        doc_id=doc_id,
        allowed_user_ids=payload.allowed_user_ids,
        ip_address=get_client_ip(request),
    )


@router.delete("/documents/{doc_id}", response_model=MessageResponse)
def delete_document(
    doc_id: uuid.UUID,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> MessageResponse:
    admin_service.delete_any_document(
        db,
        actor=current_admin,
        doc_id=doc_id,
        ip_address=get_client_ip(request),
    )
    return MessageResponse(message="Document deleted successfully.")


@router.get("/audit-logs", response_model=AuditLogListResponse)
def list_audit_logs(
    action: str | None = Query(default=None, max_length=64),
    outcome: str | None = Query(default=None, max_length=16),
    actor_username: str | None = Query(default=None, max_length=64),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AuditLogListResponse:
    return admin_service.list_audit_logs(
        db,
        action=action,
        outcome=outcome,
        actor_username=actor_username,
        limit=limit,
        offset=offset,
    )
