import uuid

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import TokenError, decode_access_token
from app.models.user import RevokedToken, User
from app.services.auth_service import load_user_with_roles
from app.services.exceptions import ForbiddenError, UnauthorizedError

bearer_scheme = HTTPBearer(auto_error=False)


def get_client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    if request.client:
        return request.client.host[:64]
    return None


def get_current_user_and_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> tuple[User, dict]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Authentication required.")

    try:
        payload = decode_access_token(credentials.credentials)
    except TokenError as exc:
        raise UnauthorizedError(str(exc)) from exc

    jti = payload.get("jti")
    if jti:
        revoked = db.execute(select(RevokedToken).where(RevokedToken.jti == jti)).scalar_one_or_none()
        if revoked is not None:
            raise UnauthorizedError("Session has been signed out. Please sign in again.")

    try:
        user_id = uuid.UUID(str(payload.get("sub")))
    except ValueError as exc:
        raise UnauthorizedError("Invalid authentication token subject.") from exc

    user = load_user_with_roles(db, user_id)
    if user is None:
        raise UnauthorizedError("Account no longer exists.")
    if not user.is_active:
        raise ForbiddenError("This account is disabled.")

    return user, payload


def get_current_user(
    user_and_token: tuple[User, dict] = Depends(get_current_user_and_token),
) -> User:
    return user_and_token[0]


def require_roles(*allowed_roles: str):
    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.primary_role not in allowed_roles:
            raise ForbiddenError("You do not have permission to access this resource.")
        return current_user

    return _dependency


require_admin = require_roles("admin")
