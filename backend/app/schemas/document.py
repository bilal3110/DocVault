from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, Field, field_validator


DocumentVisibility = Literal["private", "public"]
DocumentType = Literal["transcript", "certificate", "assignment", "other"]


class DocumentOut(BaseModel):
    id: uuid.UUID
    name: str
    mime_type: str
    file_extension: str
    document_type: str
    size: int
    visibility: str
    has_password: bool
    can_open_without_password: bool
    owner_id: uuid.UUID
    owner_name: str
    allowed_user_ids: list[uuid.UUID] = Field(default_factory=list)
    shared_with_me: bool = False
    sha256_hash: str
    encryption_version: str
    created_at: datetime
    updated_at: datetime


class DocumentUpdateRequest(BaseModel):
    visibility: DocumentVisibility | None = None
    password: str | None = Field(default=None, max_length=128)
    allowed_user_ids: list[uuid.UUID] | None = None
    document_type: DocumentType | None = None

    @field_validator("password")
    @classmethod
    def validate_optional_password(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return value
        if len(value) < 4:
            raise ValueError("Document password must be at least 4 characters.")
        return value


class DocumentDownloadRequest(BaseModel):
    password: str | None = Field(default=None, max_length=128)


class DocumentVerifyOut(BaseModel):
    id: uuid.UUID
    name: str
    sha256_hash: str
    integrity_valid: bool
    detail: str
