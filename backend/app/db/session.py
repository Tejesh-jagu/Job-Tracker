"""SQLAlchemy engine and session dependency."""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


def create_db_engine(database_url: str) -> Engine:
    """Create a configured SQLAlchemy engine for the target database URL."""
    engine_kwargs: dict[str, object] = {
        "pool_pre_ping": True,
        "echo": settings.DB_ECHO,
    }
    if not database_url.startswith("sqlite"):
        engine_kwargs["pool_size"] = settings.DB_POOL_SIZE
        engine_kwargs["max_overflow"] = settings.DB_MAX_OVERFLOW

    return create_engine(database_url, **engine_kwargs)


engine = create_db_engine(settings.DATABASE_URL)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and ensure it closes after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_connection(db: Session) -> bool:
    """Verify PostgreSQL connectivity by executing a lightweight query."""
    db.execute(text("SELECT 1"))
    return True

