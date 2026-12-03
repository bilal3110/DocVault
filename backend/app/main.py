from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, auth, documents, sharing, users
from app.core.config import get_settings
from app.core.database import SessionLocal, engine
from app.middleware.error_handler import SecurityHeadersMiddleware, register_exception_handlers
from app.models import Base
from app.services.auth_service import ensure_roles_and_admin_seeded


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.storage_path.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        ensure_roles_and_admin_seeded(session)
    yield
    engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title=settings.APP_NAME,
        description="Secure academic document storage, encryption, integrity verification, and RBAC sharing platform.",
        version="1.0.0",
        lifespan=lifespan,
    )

    application.add_middleware(SecurityHeadersMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Content-Disposition"],
    )

    register_exception_handlers(application)

    application.include_router(auth.router)
    application.include_router(users.router)
    application.include_router(documents.router)
    application.include_router(sharing.router)
    application.include_router(admin.router)

    @application.get("/", tags=["Health"])
    def root():
        return {"message": "Welcome to DocVault API", "status": "running"}

    @application.get("/health", tags=["Health"])
    def health_check():
        return {"status": "healthy"}

    return application


app = create_app()
