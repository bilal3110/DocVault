from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import UserPublic
from app.schemas.user import ShareTargetOut
from app.services.auth_service import user_to_public

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.get("/me", response_model=UserPublic)
def get_profile(current_user: User = Depends(get_current_user)) -> UserPublic:
    return user_to_public(current_user)


@router.get("/share-targets", response_model=list[ShareTargetOut])
def list_share_targets(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ShareTargetOut]:
    """Return minimal directory of active users available for document sharing."""
    users = db.execute(
        select(User)
        .where(User.id != current_user.id, User.is_active.is_(True))
        .order_by(User.name.asc())
    ).scalars().all()
    return [ShareTargetOut.model_validate(user) for user in users]
