"""Database engine and session lifecycle helpers."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker


class DatabaseConfigurationError(RuntimeError):
    """Raised when the PostgreSQL connection is missing or invalid."""


def database_url() -> str:
    value = os.getenv("DATABASE_URL", "").strip()
    if not value:
        raise DatabaseConfigurationError("DATABASE_URL is not configured.")
    if not value.startswith(("postgresql+psycopg://", "postgresql://")):
        raise DatabaseConfigurationError(
            "DATABASE_URL must use PostgreSQL (postgresql+psycopg://)."
        )
    if value.startswith("postgresql://"):
        value = value.replace("postgresql://", "postgresql+psycopg://", 1)
    return value


@lru_cache(maxsize=4)
def get_engine(url: str) -> Engine:
    """Return a process-wide pooled engine for the supplied database URL."""
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=1800,
        pool_size=5,
        max_overflow=5,
        pool_timeout=15,
    )


@lru_cache(maxsize=4)
def get_session_factory(url: str) -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(url), expire_on_commit=False, autoflush=False)


@contextmanager
def session_scope(url: str | None = None) -> Iterator[Session]:
    """Yield a transactional session and always close it."""
    resolved_url = url or database_url()
    session = get_session_factory(resolved_url)()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_database(url: str | None = None) -> None:
    """Raise a connection error if PostgreSQL cannot answer a simple query."""
    resolved_url = url or database_url()
    with get_engine(resolved_url).connect() as connection:
        connection.execute(text("SELECT 1"))
