"""Paired path traversal fixtures (vulnerable, patched, and ambiguous)."""

from __future__ import annotations

import os
from pathlib import Path


def custom_normalize(base_dir: str, filename: str) -> Path:
    return Path(base_dir) / filename


def read_report_unguarded(base_dir: str, filename: str) -> str:
    with open(os.path.join(base_dir, filename), encoding="utf-8") as fh:
        return fh.read()


def read_naive_dotdot_unguarded(base_dir: str, filename: str) -> str:
    if ".." in filename:
        raise ValueError("Invalid filename")
    with open(os.path.join(base_dir, filename), encoding="utf-8") as fh:
        return fh.read()


def read_report_resolved_guarded(base_dir: str, filename: str) -> str:
    base = Path(base_dir).resolve()
    target = (base / filename).resolve()
    if not target.is_relative_to(base):
        raise ValueError("Path escapes base directory")
    return target.read_text(encoding="utf-8")


def read_report_basename_safe(base_dir: str, filename: str) -> str:
    safe_name = os.path.basename(filename)
    with open(os.path.join(base_dir, safe_name), encoding="utf-8") as fh:
        return fh.read()


def read_report_helper_ambiguous(base_dir: str, filename: str) -> str:
    target = custom_normalize(base_dir, filename)
    return target.read_text(encoding="utf-8")
