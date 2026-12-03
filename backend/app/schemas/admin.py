from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.auth import USERNAME_PATTERN

RoleName = Literal["student", "faculty", "admin"]


class AdminCreateUserRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    username: str = Field(min_length=2, max_length=64)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    role: RoleName = "student"
    can_upload: bool = True

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return cleaned

    @field_validator("username")
    @classmethod
    def clean_username(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned == "admin":
            raise ValueError("This username is reserved.")
        if not USERNAME_PATTERN.match(cleaned):
            raise ValueError(
                "Username must be 2-64 characters using lowercase letters, numbers, '.', '_' or '-'."
            )
        return cleaned

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class AdminUpdateUserRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    username: str | None = Field(default=None, min_length=2, max_length=64)
    password: str | None = Field(default=None, max_length=128)
    can_upload: bool | None = None
    is_active: bool | None = None
    role: RoleName | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return cleaned

    @field_validator("username")
    @classmethod
    def clean_username(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().lower()
        if cleaned == "admin":
            raise ValueError("This username is reserved.")
        if not USERNAME_PATTERN.match(cleaned):
            raise ValueError(
                "Username must be 2-64 characters using lowercase letters, numbers, '.', '_' or '-'."
            )
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        if len(value) < 6:
            raise ValueError("A new password must be at least 6 characters.")
        return value


class AdminRoleAssignRequest(BaseModel):
    role: RoleName


class AdminDocumentPasswordRequest(BaseModel):
    password: str = Field(max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if value != "" and len(value) < 4:
            raise ValueError("Document password must be at least 4 characters (or empty to clear).")
        return value


class AdminDocumentAccessRequest(BaseModel):
    allowed_user_ids: list[uuid.UUID]


class AuditLogOut(BaseModel):
    id: uuid.UUID
    actor_id: uuid.UUID | None
    actor_username: str | None
    action: str
    target_type: str | None
    target_id: str | None
    outcome: str
    detail: str | None
    ip_address: str | None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogOut]
    total: int
