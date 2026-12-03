from datetime import datetime
import json
from urllib.parse import quote
import uuid

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.document import (
    DocumentDownloadRequest,
    DocumentOut,
    DocumentUpdateRequest,
    DocumentVerifyOut,
)
from app.services import document_service
from app.services.exceptions import ValidationAppError

router = APIRouter(prefix="/api/documents", tags=["Documents"])


def _parse_allowed_user_ids(raw: str | None) -> list[uuid.UUID]:
    if not raw or not raw.strip():
        return []
    stripped = raw.strip()
    try:
        if stripped.startswith("["):
            parsed = json.loads(stripped)
            if not isinstance(parsed, list):
                raise ValueError
            return [uuid.UUID(str(item)) for item in parsed]
        return [uuid.UUID(item.strip()) for item in stripped.split(",") if item.strip()]
    except Exception as exc:
        raise ValidationAppError("Invalid allowed_user_ids format.") from exc


def _build_content_disposition(filename: str) -> str:
    ascii_safe = "".join(ch if 32 <= ord(ch) < 127 and ch not in {'"', "\\", ";"} else "_" for ch in filename)
    encoded = quote(filename, safe="")
    return f'attachment; filename="{ascii_safe}"; filename*=UTF-8\'\'{encoded}'


@router.get("", response_model=list[DocumentOut])
def list_documents(
    q: str | None = Query(default=None, max_length=120),
    visibility: str | None = Query(default=None),
    document_type: str | None = Query(default=None),
    owner_id: uuid.UUID | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    shared_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DocumentOut]:
    return document_service.list_documents(
        db,
        actor=current_user,
        q=q,
        visibility=visibility,
        document_type=document_type,
        owner_id=owner_id,
        date_from=date_from,
        date_to=date_to,
        shared_only=shared_only,
    )


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def upload_document(
    request: Request,
    file: UploadFile = File(...),
    visibility: str = Form("private"),
    password: str | None = Form(None),
    allowed_user_ids: str | None = Form(None),
    document_type: str = Form("other"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentOut:
    max_bytes = get_settings().MAX_UPLOAD_SIZE_BYTES
    content = file.file.read(max_bytes + 1)
    parsed_user_ids = _parse_allowed_user_ids(allowed_user_ids)
    return document_service.upload_document(
        db,
        actor=current_user,
        raw_filename=file.filename,
        content_type=file.content_type,
        content=content,
        visibility=visibility,
        password=password,
        allowed_user_ids=parsed_user_ids,
        document_type=document_type,
        ip_address=get_client_ip(request),
    )


@router.get("/{doc_id}", response_model=DocumentOut)
def get_document(
    doc_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentOut:
    return document_service.get_document_metadata(
        db,
        doc_id=doc_id,
        actor=current_user,
        ip_address=get_client_ip(request),
    )


@router.post("/{doc_id}/download")
def download_document(
    doc_id: uuid.UUID,
    request: Request,
    payload: DocumentDownloadRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    plaintext, doc = document_service.authorize_and_decrypt_document(
        db,
        doc_id=doc_id,
        actor=current_user,
        password=payload.password if payload else None,
        ip_address=get_client_ip(request),
    )
    return Response(
        content=plaintext,
        media_type=doc.mime_type,
        headers={
            "Content-Disposition": _build_content_disposition(doc.original_filename),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )


@router.get("/{doc_id}/verify", response_model=DocumentVerifyOut)
def verify_document(
    doc_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentVerifyOut:
    return document_service.verify_document_integrity(
        db,
        doc_id=doc_id,
        actor=current_user,
        ip_address=get_client_ip(request),
    )


@router.patch("/{doc_id}", response_model=DocumentOut)
def update_document(
    doc_id: uuid.UUID,
    payload: DocumentUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentOut:
    return document_service.update_document(
        db,
        doc_id=doc_id,
        actor=current_user,
        payload=payload,
        ip_address=get_client_ip(request),
    )


@router.delete("/{doc_id}", response_model=MessageResponse)
def delete_document(
    doc_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    document_service.delete_document(
        db,
        doc_id=doc_id,
        actor=current_user,
        ip_address=get_client_ip(request),
    )
    return MessageResponse(message="Document deleted successfully.")
