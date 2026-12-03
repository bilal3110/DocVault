from datetime import UTC, datetime
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.security import create_access_token, hash_secret, verify_secret
from app.models.role import Role, UserRole
from app.models.user import RevokedToken, User
from app.schemas.auth import LoginRequest, SignupRequest, TokenResponse, UserPublic
from app.services.audit_service import record_audit_event
from app.services.exceptions import ConflictError, ForbiddenError, UnauthorizedError

DEFAULT_ROLES = {
    "student": "Standard student account for academic document storage and sharing",
    "faculty": "Faculty account for accessing and managing shared academic documents",
    "admin": "System administrator for user, role, metadata, and audit management",
}


def user_to_public(user: User) -> UserPublic:
    return UserPublic(
        id=user.id,
        name=user.name,
        username=user.username,
        email=user.email,
        role=user.primary_role,
        roles=user.role_names,
        can_upload=user.can_upload,
        is_active=user.is_active,
        created_at=user.created_at,
    )


def get_role_by_name(db: Session, role_name: str) -> Role:
    role = db.execute(select(Role).where(Role.name == role_name)).scalar_one_or_none()
    if role is None:
        role = Role(name=role_name, description=DEFAULT_ROLES.get(role_name))
        db.add(role)
        db.flush()
    return role


def load_user_with_roles(db: Session, user_id: uuid.UUID) -> User | None:
    return db.execute(
        select(User)
        .options(selectinload(User.user_roles).selectinload(UserRole.role))
        .where(User.id == user_id)
    ).scalar_one_or_none()


def ensure_roles_and_admin_seeded(db: Session) -> None:
    """Seed the three standard RBAC roles and an initial administrator if none exists."""
    roles_map: dict[str, Role] = {}
    for role_name, description in DEFAULT_ROLES.items():
        role = db.execute(select(Role).where(Role.name == role_name)).scalar_one_or_none()
        if role is None:
            role = Role(name=role_name, description=description)
            db.add(role)
            db.flush()
        roles_map[role_name] = role

    admin_role = roles_map["admin"]
    existing_admin_link = db.execute(
        select(UserRole).where(UserRole.role_id == admin_role.id).limit(1)
    ).scalar_one_or_none()
    if existing_admin_link is None:
        settings = get_settings()
        admin_user = db.execute(
            select(User).where(User.username == settings.INITIAL_ADMIN_USERNAME.lower())
        ).scalar_one_or_none()
        if admin_user is None:
            admin_user = User(
                name=settings.INITIAL_ADMIN_NAME,
                username=settings.INITIAL_ADMIN_USERNAME.lower(),
                email=settings.INITIAL_ADMIN_EMAIL.lower(),
                password_hash=hash_secret(settings.INITIAL_ADMIN_PASSWORD),
                can_upload=True,
                is_active=True,
            )
            db.add(admin_user)
            db.flush()
        db.add(UserRole(user_id=admin_user.id, role_id=admin_role.id))

    db.commit()


def register_user(
    db: Session,
    payload: SignupRequest,
    ip_address: str | None = None,
) -> UserPublic:
    if db.execute(select(User).where(User.username == payload.username)).scalar_one_or_none() is not None:
        raise ConflictError("That username is already in use.")

    if db.execute(select(User).where(User.email == payload.email)).scalar_one_or_none() is not None:
        raise ConflictError("An account with this email already exists.")

    student_role = get_role_by_name(db, "student")
    user = User(
        name=payload.name,
        username=payload.username,
        email=payload.email,
        password_hash=hash_secret(payload.password),
        can_upload=True,
        is_active=True,
    )
    db.add(user)
    db.flush()

    db.add(UserRole(user_id=user.id, role_id=student_role.id))
    record_audit_event(
        db,
        action="USER_REGISTER",
        outcome="success",
        actor=user,
        target_type="user",
        target_id=user.id,
        detail="New user registered with student role",
        ip_address=ip_address,
    )
    db.commit()

    reloaded = load_user_with_roles(db, user.id)
    assert reloaded is not None
    return user_to_public(reloaded)


def authenticate_user(
    db: Session,
    payload: LoginRequest,
    ip_address: str | None = None,
) -> TokenResponse:
    user = db.execute(
        select(User)
        .options(selectinload(User.user_roles).selectinload(UserRole.role))
        .where(User.username == payload.username)
    ).scalar_one_or_none()

    if user is None or not verify_secret(payload.password, user.password_hash):
        record_audit_event(
            db,
            action="LOGIN_FAILED",
            outcome="failure",
            actor=user,
            actor_username=payload.username,
            target_type="auth",
            detail="Invalid username or password",
            ip_address=ip_address,
        )
        db.commit()
        raise UnauthorizedError("Invalid username or password.")

    if not user.is_active:
        record_audit_event(
            db,
            action="LOGIN_FAILED",
            outcome="denied",
            actor=user,
            target_type="auth",
            detail="Inactive account attempted login",
            ip_address=ip_address,
        )
        db.commit()
        raise ForbiddenError("This account is disabled.")

    token, _jti, expires_at = create_access_token(user_id=user.id, role=user.primary_role)
    record_audit_event(
        db,
        action="LOGIN_SUCCESS",
        outcome="success",
        actor=user,
        target_type="auth",
        detail=f"User signed in with role {user.primary_role}",
        ip_address=ip_address,
    )
    db.commit()

    return TokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=user_to_public(user),
    )


def logout_user(
    db: Session,
    jti: str,
    exp_timestamp: int,
    actor: User,
    ip_address: str | None = None,
) -> None:
    if db.execute(select(RevokedToken).where(RevokedToken.jti == jti)).scalar_one_or_none() is None:
        db.add(
            RevokedToken(
                jti=jti,
                expires_at=datetime.fromtimestamp(exp_timestamp, tz=UTC),
            )
        )
    record_audit_event(
        db,
        action="LOGOUT",
        outcome="success",
        actor=actor,
        target_type="auth",
        detail="User signed out and token revoked",
        ip_address=ip_address,
    )
    db.commit()
