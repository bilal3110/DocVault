from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel


class ShareGrantRequest(BaseModel):
    user_id: uuid.UUID
    permission: Literal["viewer"] = "viewer"


class SharePermissionOut(BaseModel):
    id: uuid.UUID
    document_id: uuid.UUID
    user_id: uuid.UUID
    username: str
    name: str
    permission: str
    granted_by: uuid.UUID | None
    created_at: datetime
