"""Read-only workspace source context loader with path and size enforcement."""

from __future__ import annotations

from pathlib import Path

from fpk_core.models import SourceContext, SourceLine
from fpk_core.security import (
    MAX_SOURCE_FILE_BYTES,
    redact_secrets,
    resolve_workspace_path,
    sha256_bytes,
)


def read_safe_source_text(
    workspace_root: Path,
    uri: str,
    max_bytes: int = MAX_SOURCE_FILE_BYTES,
) -> tuple[str, str, str]:
    """Safely read UTF-8 source text inside workspace_root.

    Returns (resolved_rel_posix, file_sha256, full_source_text).
    Raises PathTraversalError on unsafe URI or symlink escape, and FileNotFoundError / ValueError
    when unreadable.
    """
    resolved, rel_posix = resolve_workspace_path(workspace_root, uri)
    if not resolved.exists():
        raise FileNotFoundError(f"Source file does not exist in workspace: {rel_posix}")
    if not resolved.is_file():
        raise ValueError(f"Target path is not a regular file: {rel_posix}")

    size = resolved.stat().st_size
    if size > max_bytes:
        raise ValueError(f"Source file exceeds maximum inspectable size ({max_bytes} bytes)")

    raw_bytes = resolved.read_bytes()
    file_hash = sha256_bytes(raw_bytes)
    text = raw_bytes.decode("utf-8", errors="replace")
    return rel_posix, file_hash, text


def load_source_context(
    workspace_root: Path,
    uri: str,
    target_start_line: int,
    target_end_line: int,
    window: int = 8,
) -> tuple[SourceContext, str | None]:
    """Load bounded source context window around target lines.

    Returns (SourceContext, full_text_or_none).
    PathTraversalError is intentionally NOT swallowed here so security boundaries fail closed.
    """
    resolved, rel_posix = resolve_workspace_path(workspace_root, uri)

    if not resolved.exists() or not resolved.is_file():
        return (
            SourceContext(
                uri=uri,
                resolved_path_rel=rel_posix,
                file_sha256=None,
                start_line=0,
                end_line=0,
                target_start_line=target_start_line,
                target_end_line=target_end_line,
                lines=[],
                raw_excerpt="",
                read_error="Target source file not found in workspace.",
            ),
            None,
        )

    size = resolved.stat().st_size
    if size > MAX_SOURCE_FILE_BYTES:
        return (
            SourceContext(
                uri=uri,
                resolved_path_rel=rel_posix,
                file_sha256=None,
                start_line=0,
                end_line=0,
                target_start_line=target_start_line,
                target_end_line=target_end_line,
                lines=[],
                raw_excerpt="",
                read_error=(
                    f"Source file exceeds maximum inspectable size ({MAX_SOURCE_FILE_BYTES} bytes)."
                ),
            ),
            None,
        )

    raw_bytes = resolved.read_bytes()
    file_hash = sha256_bytes(raw_bytes)
    full_text = raw_bytes.decode("utf-8", errors="replace")
    all_lines = full_text.splitlines()
    total_lines = len(all_lines)

    if total_lines == 0 or target_start_line > total_lines:
        return (
            SourceContext(
                uri=uri,
                resolved_path_rel=rel_posix,
                file_sha256=file_hash,
                start_line=0,
                end_line=0,
                target_start_line=target_start_line,
                target_end_line=target_end_line,
                lines=[],
                raw_excerpt="",
                read_error=(
                    f"Target line {target_start_line} exceeds file line count ({total_lines})."
                ),
            ),
            full_text,
        )

    clamped_end = min(max(target_end_line, target_start_line), total_lines)
    win_start = max(1, target_start_line - window)
    win_end = min(total_lines, clamped_end + window)

    context_lines: list[SourceLine] = []
    excerpt_parts: list[str] = []
    for line_no in range(win_start, win_end + 1):
        safe_line = redact_secrets(all_lines[line_no - 1])
        is_target = target_start_line <= line_no <= clamped_end
        context_lines.append(
            SourceLine(line_number=line_no, content=safe_line, is_target=is_target)
        )
        excerpt_parts.append(f"{line_no:>4} | {safe_line}")

    return (
        SourceContext(
            uri=uri,
            resolved_path_rel=rel_posix,
            file_sha256=file_hash,
            start_line=win_start,
            end_line=win_end,
            target_start_line=target_start_line,
            target_end_line=clamped_end,
            lines=context_lines,
            raw_excerpt="\n".join(excerpt_parts),
            read_error=None,
        ),
        full_text,
    )
