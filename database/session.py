"""Database connection and session configuration for SalesPulse."""

from __future__ import annotations

import os
from collections.abc import Generator
from functools import lru_cache
from urllib.parse import quote_plus

from dotenv import load_dotenv
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

load_dotenv(override=False)


def get_database_url() -> str:
    """Resolve database URL from environment without hardcoding credentials."""
    url = os.getenv("DATABASE_URL")
    if url and "change-me-local-db-password" not in url:
        return url
    host = os.getenv("POSTGRES_HOST", "127.0.0.1")
    port = os.getenv("POSTGRES_PORT", "5432")
    db = os.getenv("POSTGRES_DB", "salespulse")
    user = os.getenv("POSTGRES_USER", "salespulse_app")
    password = os.getenv("POSTGRES_PASSWORD", "")
    if password and password != "change-me-local-db-password":
        return f"postgresql+psycopg://{user}:{quote_plus(password)}@{host}:{port}/{db}"
    return f"postgresql+psycopg://{user}@{host}:{port}/{db}"


@lru_cache(maxsize=4)
def get_engine(url: str | None = None) -> Engine:
    """Create and cache a SQLAlchemy engine."""
    target = url or get_database_url()
    connect_args: dict[str, object] = {}
    if target.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    return create_engine(target, pool_pre_ping=True, future=True, connect_args=connect_args)


def get_session_factory(url: str | None = None) -> sessionmaker[Session]:
    """Return a configured sessionmaker."""
    return sessionmaker(bind=get_engine(url), autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
