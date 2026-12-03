from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user, get_current_user_and_token
from app.core.database import get_db
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    MessageResponse,
    SignupRequest,
    TokenResponse,
    UserPublic,
)
from app.services import auth_service

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/signup", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def signup(
    payload: SignupRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> UserPublic:
    return auth_service.register_user(db, payload, ip_address=get_client_ip(request))


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    return auth_service.authenticate_user(db, payload, ip_address=get_client_ip(request))


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    user_and_token: tuple[User, dict] = Depends(get_current_user_and_token),
    db: Session = Depends(get_db),
) -> MessageResponse:
    user, token_payload = user_and_token
    auth_service.logout_user(
        db,
        jti=str(token_payload["jti"]),
        exp_timestamp=int(token_payload["exp"]),
        actor=user,
        ip_address=get_client_ip(request),
    )
    return MessageResponse(message="Signed out successfully.")


@router.get("/me", response_model=UserPublic)
def me(current_user: User = Depends(get_current_user)) -> UserPublic:
    return auth_service.user_to_public(current_user)
