"""Phase 2 tests for SARIF 2.1.0 normalization and safe workspace context extraction."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from fpk_core.context import load_source_context
from fpk_core.models import Severity
from fpk_core.sarif import SarifValidationError, parse_sarif
from fpk_core.security import PathTraversalError


def _sample_sarif(uri: str = "app/db.py", tool_name: str = "Semgrep OSS") -> bytes:
    payload = {
        "version": "2.1.0",
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": tool_name,
                        "semanticVersion": "1.95.0",
                        "rules": [
                            {
                                "id": "python.lang.security.audit.formatted-sql-query",
                                "name": "FormattedSqlQuery",
                                "properties": {
                                    "tags": ["security", "external/cwe/cwe-089"],
                                    "security-severity": "8.8",
                                },
                            }
                        ],
                    }
                },
                "results": [
                    {
                        "ruleId": "python.lang.security.audit.formatted-sql-query",
                        "ruleIndex": 0,
                        "level": "error",
                        "message": {"text": "Dynamic SQL string detected"},
                        "locations": [
                            {
                                "physicalLocation": {
                                    "artifactLocation": {"uri": uri},
                                    "region": {"startLine": 4, "endLine": 4, "startColumn": 5},
                                }
                            }
                        ],
                        "partialFingerprints": {"primaryLocationLineHash": "hash-001"},
                    }
                ],
            }
        ],
    }
    return json.dumps(payload).encode("utf-8")


def test_parse_sarif_normalizes_semgrep_and_codeql() -> None:
    findings, sha, tool, ver = parse_sarif(_sample_sarif(uri="%SRCROOT%/app/db.py"))
    assert len(findings) == 1
    assert len(sha) == 64
    assert tool == "semgrep"
    assert ver == "1.95.0"
    f = findings[0]
    assert f.uri == "app/db.py"
    assert f.severity == Severity.HIGH
    assert f.cwe_ids == ["CWE-89"]
    assert f.fingerprint == "hash-001"


def test_parse_sarif_rejects_bad_version_and_traversal() -> None:
    bad_ver = json.dumps(
        {"version": "2.0.0", "runs": [{"tool": {"driver": {"name": "x"}}, "results": []}]}
    ).encode()
    with pytest.raises(SarifValidationError, match=r"2\.1\.0"):
        parse_sarif(bad_ver)

    with pytest.raises(PathTraversalError):
        parse_sarif(_sample_sarif(uri="../../etc/passwd"))


def test_load_source_context_reads_window_and_handles_missing(tmp_path: Path) -> None:
    app_dir = tmp_path / "app"
    app_dir.mkdir()
    src = app_dir / "db.py"
    src.write_text(
        "\n".join(
            [
                "import sqlite3",
                "def get_user(conn, uid):",
                "    cur = conn.cursor()",
                "    cur.execute('SELECT * FROM users WHERE id = ?', (uid,))",
                "    return cur.fetchall()",
            ]
        ),
        encoding="utf-8",
    )

    ctx, full = load_source_context(tmp_path, "app/db.py", 4, 4, window=2)
    assert full is not None
    assert ctx.read_error is None
    assert ctx.file_sha256 is not None
    assert [ln.line_number for ln in ctx.lines] == [2, 3, 4, 5]
    assert sum(1 for ln in ctx.lines if ln.is_target) == 1

    missing_ctx, missing_full = load_source_context(tmp_path, "app/nope.py", 1, 1)
    assert missing_full is None
    assert missing_ctx.read_error is not None


def test_load_source_context_rejects_symlink_escape(tmp_path: Path) -> None:
    ws = tmp_path / "repo"
    ws.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("SECRET_OUTSIDE_DATA", encoding="utf-8")
    link = ws / "leak.py"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("Symlink creation requires elevated privileges on this Windows host")

    with pytest.raises(PathTraversalError, match="Symlink escape"):
        load_source_context(ws, "leak.py", 1, 1)
