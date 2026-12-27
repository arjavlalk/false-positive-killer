"""Mandatory security boundaries, input validation, path canonicalization, and sandbox guard."""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import subprocess  # nosec B404
from pathlib import Path, PurePosixPath
from typing import Any

MAX_SARIF_BYTES = 10 * 1024 * 1024  # 10 MiB
MAX_SOURCE_FILE_BYTES = 2 * 1024 * 1024  # 2 MiB
MAX_JSON_DEPTH = 64

_URI_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://")
_WINDOWS_DRIVE_RE = re.compile(r"^[a-zA-Z]:")

# Patterns for redacting credential-shaped secrets from logs and exported reports.
_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{16,}\b"), "[REDACTED_GH_TOKEN]"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "[REDACTED_GH_PAT]"),
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"), "[REDACTED_API_KEY]"),
    (
        re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._\-]{16,}\b"),
        r"\1 [REDACTED_TOKEN]",
    ),
    (
        re.compile(
            r"(?i)\b(password|passwd|secret|api_key|apikey|access_token|private_key)"
            r"\s*([:=])\s*['\"]?([^\s'\",;]{6,})['\"]?"
        ),
        r"\1\2[REDACTED]",
    ),
    (
        re.compile(r"(?i)(postgres(?:ql)?|mysql|mongodb|redis)://([^:/\s]+):([^@/\s]+)@"),
        r"\1://\2:[REDACTED]@",
    ),
)


class SecurityValidationError(ValueError):
    """Raised when untrusted input violates a security boundary."""


class PayloadTooLargeError(SecurityValidationError):
    """Raised when an uploaded or imported SARIF payload exceeds the configured byte cap."""


class PathTraversalError(SecurityValidationError):
    """Raised when a SARIF URI attempts path traversal or symlink escape."""


def sha256_bytes(data: bytes) -> str:
    """Return hex-encoded SHA-256 digest of bytes."""
    return hashlib.sha256(data).hexdigest()


def check_json_depth_and_parse(
    raw_data: bytes | str, max_bytes: int = MAX_SARIF_BYTES, max_depth: int = MAX_JSON_DEPTH
) -> Any:
    """Validate byte limit and JSON nesting depth before parsing untrusted JSON."""
    if isinstance(raw_data, str):
        raw_bytes = raw_data.encode("utf-8")
        text = raw_data
    else:
        raw_bytes = raw_data
        if len(raw_bytes) > max_bytes:
            raise PayloadTooLargeError(
                f"SARIF payload exceeds maximum allowed size of {max_bytes} bytes"
            )
        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise SecurityValidationError("SARIF payload must be valid UTF-8") from exc

    if len(raw_bytes) > max_bytes:
        raise PayloadTooLargeError(
            f"SARIF payload exceeds maximum allowed size of {max_bytes} bytes"
        )

    if "\x00" in text:
        raise SecurityValidationError("SARIF payload must not contain null bytes")

    depth = 0
    in_string = False
    escaped = False
    for ch in text:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch in ("{", "["):
            depth += 1
            if depth > max_depth:
                raise SecurityValidationError(
                    f"JSON nesting depth exceeds maximum allowed depth of {max_depth}"
                )
        elif ch in ("}", "]"):
            depth = max(0, depth - 1)

    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise SecurityValidationError(f"Malformed JSON payload: {exc.msg}") from exc


def normalize_relative_uri(untrusted_uri: str) -> str:
    """Normalize an untrusted SARIF artifact URI to a safe relative POSIX path."""
    if not untrusted_uri or not isinstance(untrusted_uri, str):
        raise PathTraversalError("Empty or invalid artifact URI")
    if "\x00" in untrusted_uri:
        raise PathTraversalError("Artifact URI contains null byte")

    cleaned = untrusted_uri.strip()
    if cleaned.startswith("\\\\") or _URI_SCHEME_RE.match(cleaned):
        raise PathTraversalError(f"External or UNC URI scheme is forbidden: {cleaned!r}")
    if _WINDOWS_DRIVE_RE.match(cleaned):
        raise PathTraversalError(f"Absolute drive path is forbidden: {cleaned!r}")

    posix_candidate = cleaned.replace("\\", "/")
    if posix_candidate.startswith("/"):
        raise PathTraversalError(f"Absolute path outside workspace is forbidden: {cleaned!r}")

    # Remove leading "./" segments safely
    while posix_candidate.startswith("./"):
        posix_candidate = posix_candidate[2:]

    pure = PurePosixPath(posix_candidate)
    if not pure.parts or any(part in ("..", "") for part in pure.parts):
        raise PathTraversalError(f"Path traversal or invalid segment rejected: {cleaned!r}")
    if pure.is_absolute():
        raise PathTraversalError(f"Absolute path rejected: {cleaned!r}")

    return pure.as_posix()


def resolve_workspace_path(workspace_root: Path, untrusted_uri: str) -> tuple[Path, str]:
    """Canonicalize an untrusted SARIF URI inside workspace_root, rejecting escapes."""
    rel_posix = normalize_relative_uri(untrusted_uri)
    root_resolved = workspace_root.resolve(strict=True)
    if not root_resolved.is_dir():
        raise PathTraversalError("Workspace root must be an existing directory")

    candidate = root_resolved.joinpath(*PurePosixPath(rel_posix).parts)

    # Walk segments to reject symlinks (even dangling ones) that escape workspace_root.
    current = root_resolved
    for part in PurePosixPath(rel_posix).parts:
        current = current / part
        if current.is_symlink():
            link_target = Path(os.readlink(current))
            resolved_target = (
                link_target.resolve(strict=False)
                if link_target.is_absolute()
                else (current.parent / link_target).resolve(strict=False)
            )
            if not resolved_target.is_relative_to(root_resolved):
                raise PathTraversalError(
                    f"Symlink escape outside workspace root rejected for {rel_posix!r}"
                )

    resolved = candidate.resolve(strict=False)
    if not resolved.is_relative_to(root_resolved):
        raise PathTraversalError(f"Resolved path escapes workspace root: {rel_posix!r}")

    return resolved, rel_posix


def redact_secrets(text: str) -> str:
    """Redact credential-shaped tokens from untrusted text before logging or reporting."""
    redacted = text
    for pattern, replacement in _SECRET_PATTERNS:
        redacted = pattern.sub(replacement, redacted)
    return redacted


def escape_html(text: str) -> str:
    """Strictly HTML-escape untrusted strings including quotes."""
    return html.escape(text, quote=True)


def wrap_untrusted_for_ai(label: str, content: str, max_chars: int = 4000) -> str:
    """Wrap untrusted evidence text in delimiter tags with secret redaction."""
    safe_label = re.sub(r"[^a-zA-Z0-9_-]", "_", label)[:64] or "evidence"
    sanitized = redact_secrets(content[:max_chars])
    sanitized = sanitized.replace("</untrusted_data>", "&lt;/untrusted_data&gt;")
    return f'<untrusted_data label="{safe_label}">\n{sanitized}\n</untrusted_data>'


def run_docker_sandbox_check(
    image: str,
    workspace_root: Path,
    command_args: list[str],
    timeout_seconds: int = 15,
) -> tuple[bool, str]:
    """Execute an optional dynamic check ONLY inside a hardened isolated Docker container.

    Never falls back to host execution. If Docker is unavailable or disallowed, returns
    (False, explanation) so callers return `needs_review`.
    """
    docker_bin = shutil.which("docker")
    if docker_bin is None:
        return (
            False,
            "Docker sandbox unavailable; host execution forbidden, returning needs_review.",
        )

    if not command_args or any("\x00" in arg for arg in command_args):
        return (False, "Invalid sandbox command arguments.")

    root_resolved = workspace_root.resolve(strict=True)
    docker_cmd = [
        docker_bin,
        "run",
        "--rm",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user",
        "65534:65534",
        "--memory=256m",
        "--cpus=0.5",
        "--pids-limit=64",
        "-v",
        f"{root_resolved}:/workspace:ro",
        "-w",
        "/workspace",
        image,
        *command_args,
    ]
    try:
        completed = subprocess.run(  # noqa: S603  # nosec B603
            docker_cmd,
            shell=False,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            env={"PATH": "/usr/local/bin:/usr/bin:/bin"},
            check=False,
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        return (False, f"Docker sandbox execution did not complete cleanly: {type(exc).__name__}")

    if completed.returncode != 0:
        return (False, f"Docker sandbox exited with code {completed.returncode}.")
    return (True, redact_secrets(completed.stdout.strip()[:1000]))
