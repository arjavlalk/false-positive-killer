"""SQLAlchemy engine and session management."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from typing import Any

from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from fpk_api.config import get_settings


def build_engine(database_url: str | None = None) -> Engine:
    url = database_url or get_settings().effective_database_url
    connect_args: dict[str, Any] = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        if url.startswith("sqlite:///") and not url.endswith(":memory:"):
            db_path_str = url[len("sqlite:///") :].split("?", 1)[0]
            if db_path_str:
                Path(db_path_str).parent.mkdir(parents=True, exist_ok=True)
    return create_engine(url, connect_args=connect_args, pool_pre_ping=True, future=True)


def build_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def reset_engine_cache() -> None:
    """Clear cached Settings so environment overrides apply cleanly in tests."""
    get_settings.cache_clear()


def get_db(request: Request) -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session from app.state."""
    factory: sessionmaker[Session] | None = getattr(request.app.state, "session_factory", None)
    if factory is None:
        engine = build_engine()
        request.app.state.engine = engine
        factory = build_session_factory(engine)
        request.app.state.session_factory = factory
    db = factory()
    try:
        yield db
    finally:
        db.close()
