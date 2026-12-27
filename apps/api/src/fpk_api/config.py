"""Environment-driven settings for False Positive Killer API."""

from __future__ import annotations

import os
import tempfile
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_repo_root() -> Path:
    # Check env override or walk up from this file to find examples/benchmarks
    env_root = os.environ.get("FPK_REPO_ROOT")
    if env_root:
        return Path(env_root).resolve()
    cwd = Path.cwd().resolve()
    if (cwd / "examples" / "benchmarks").is_dir():
        return cwd
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "examples" / "benchmarks").is_dir():
            return parent
    return cwd


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="FPK_",
        env_file=".env",
        extra="ignore",
    )

    database_url: str = Field(
        default="",
        description="Optional explicit database URL; falls back to DATABASE_URL or SQLite.",
    )
    cors_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        description="Comma-separated strict CORS origin allowlist.",
    )
    max_sarif_bytes: int = Field(default=10 * 1024 * 1024, ge=1024)
    rate_limit_per_minute: int = Field(default=60, ge=1, le=10000)
    workspace_root: str = Field(default="")
    benchmark_dir: str = Field(default="")
    ai_mode: str = Field(default="disabled")
    allow_external_ai: bool = Field(default=False)

    @property
    def effective_database_url(self) -> str:
        raw = self.database_url.strip() or os.environ.get("DATABASE_URL", "").strip()
        if not raw:
            db_dir = Path.cwd() / "data"
            try:
                db_dir.mkdir(parents=True, exist_ok=True)
                probe = db_dir / ".write_probe"
                probe.write_text("ok", encoding="utf-8")
                probe.unlink(missing_ok=True)
            except OSError:
                db_dir = Path(tempfile.gettempdir()) / "fpk_data"
                db_dir.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{(db_dir / 'fpk.db').as_posix()}"
        if raw.startswith("postgres://"):
            return "postgresql+psycopg://" + raw[len("postgres://") :]
        if raw.startswith("postgresql://"):
            return "postgresql+psycopg://" + raw[len("postgresql://") :]
        return raw

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [
            o.strip().rstrip("/")
            for o in self.cors_origins.split(",")
            if o.strip() and o.strip() != "*"
        ]
        return origins

    @property
    def resolved_benchmark_dir(self) -> Path:
        if self.benchmark_dir.strip():
            return Path(self.benchmark_dir).resolve()
        return (_default_repo_root() / "examples" / "benchmarks").resolve()

    @property
    def resolved_workspace_root(self) -> Path:
        if self.workspace_root.strip():
            return Path(self.workspace_root).resolve()
        return self.resolved_benchmark_dir


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
