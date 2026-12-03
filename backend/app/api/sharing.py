import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.sharing import ShareGrantRequest, SharePermissionOut
from app.services import sharing_service

router = APIRouter(prefix="/api/sharing", tags=["Sharing"])


@router.get("/documents/{doc_id}/permissions", response_model=list[SharePermissionOut])
def list_document_permissions(
    doc_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SharePermissionOut]:
    return sharing_service.list_permissions(
        db,
        doc_id=doc_id,
        actor=current_user,
        ip_address=get_client_ip(request),
    )


@router.post(
    "/documents/{doc_id}/permissions",
    response_model=SharePermissionOut,
    status_code=status.HTTP_201_CREATED,
)
def grant_document_permission(
    doc_id: uuid.UUID,
    payload: ShareGrantRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SharePermissionOut:
    return sharing_service.grant_permission(
        db,
        doc_id=doc_id,
        actor=current_user,
        target_user_id=payload.user_id,
        permission=payload.permission,
        ip_address=get_client_ip(request),
    )


@router.delete(
    "/documents/{doc_id}/permissions/{user_id}",
    response_model=MessageResponse,
)
def revoke_document_permission(
    doc_id: uuid.UUID,
    user_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    sharing_service.revoke_permission(
        db,
        doc_id=doc_id,
        actor=current_user,
        target_user_id=user_id,
        ip_address=get_client_ip(request),
    )
    return MessageResponse(message="Sharing access revoked.")
