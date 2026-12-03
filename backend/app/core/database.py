from collections.abc import Generator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import BACKEND_DIR, get_settings


def _normalize_database_url(url: str) -> str:
    """Resolve relative SQLite file paths against the backend directory."""
    if url.startswith("postgresql+asyncpg://"):
        url = url.replace("postgresql+asyncpg://", "postgresql+psycopg://", 1)
    if url.startswith("sqlite+aiosqlite://"):
        url = url.replace("sqlite+aiosqlite://", "sqlite://", 1)
    prefix = "sqlite:///./"
    if url.startswith(prefix):
        rel = url[len(prefix):]
        return f"sqlite:///{(BACKEND_DIR / rel).as_posix()}"
    return url


def create_engine_and_sessionmaker(database_url: str) -> tuple[Engine, sessionmaker[Session]]:
    normalized_url = _normalize_database_url(database_url)
    is_sqlite = normalized_url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    engine = create_engine(
        normalized_url,
        echo=False,
        future=True,
        connect_args=connect_args,
        pool_pre_ping=not is_sqlite,
    )

    if is_sqlite:
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    session_factory = sessionmaker(
        bind=engine,
        class_=Session,
        expire_on_commit=False,
        autoflush=False,
    )
    return engine, session_factory


settings = get_settings()
engine, SessionLocal = create_engine_and_sessionmaker(settings.DATABASE_URL)


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session
