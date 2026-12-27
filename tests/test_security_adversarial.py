"""Phase 7 adversarial security test suite covering all mandatory security boundaries."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from fpk_api.config import Settings
from fpk_api.database import reset_engine_cache
from fpk_api.main import create_app
from fpk_core import TriageEngine
from fpk_core.report import export_report_html
from fpk_core.sarif import SarifValidationError, parse_sarif
from fpk_core.security import (
    MAX_JSON_DEPTH,
    MAX_SARIF_BYTES,
    PathTraversalError,
    PayloadTooLargeError,
    SecurityValidationError,
    resolve_workspace_path,
)


def test_adversarial_oversized_and_deeply_nested_sarif() -> None:
    huge = b'{"version":"2.1.0","runs":[' + b" " * MAX_SARIF_BYTES + b"]}"
    with pytest.raises(PayloadTooLargeError):
        parse_sarif(huge)

    deep = ('{"a":' * (MAX_JSON_DEPTH + 2)) + "1" + ("}" * (MAX_JSON_DEPTH + 2))
    with pytest.raises(SecurityValidationError, match="nesting depth"):
        parse_sarif(deep.encode("utf-8"))


def test_adversarial_malformed_sarif_variants() -> None:
    for payload in (
        b"{not json",
        b"[]",
        b'{"version": "2.1.0", "runs": []}',
        json.dumps(
            {
                "version": "2.1.0",
                "runs": [{"tool": {"driver": {"name": "semgrep"}}, "results": [{"ruleId": "r"}]}],
            }
        ).encode("utf-8"),
        b'\x00{"version":"2.1.0"}',
    ):
        with pytest.raises(SecurityValidationError):
            parse_sarif(payload)


def test_adversarial_path_traversal_and_mocked_symlink_escape(tmp_path: Path) -> None:
    ws = tmp_path / "workspace"
    ws.mkdir()
    (ws / "safe.py").write_text("x = 1\n", encoding="utf-8")

    # Traversal attacks
    for attack in (
        "../../etc/passwd",
        "subdir/../../outside.py",
        "/etc/shadow",
        "\\..\\..\\windows\\system32\\drivers\\etc\\hosts",
        "C:\\secret.py",
        "file:///etc/passwd",
        "safe.py\x00.txt",
    ):
        with pytest.raises(PathTraversalError):
            resolve_workspace_path(ws, attack)

    # Symlink escape verified deterministically even when OS forbids unprivileged symlink creation
    outside_target = str((tmp_path / "outside_secret.py").resolve())
    with (
        patch("pathlib.Path.is_symlink", return_value=True),
        patch("os.readlink", return_value=outside_target),
    ):
        with pytest.raises(PathTraversalError, match="Symlink escape"):
            resolve_workspace_path(ws, "safe.py")


def test_adversarial_fixture_code_never_executed_on_host(tmp_path: Path) -> None:
    """Confirm malicious top-level/function code in inspected files is NEVER executed."""
    pwn_marker = tmp_path / "PWNED_BY_EXECUTION"
    evil_py = tmp_path / "evil.py"
    evil_py.write_text(
        f"import pathlib\n"
        f"pathlib.Path({str(pwn_marker)!r}).write_text('pwned')\n"
        f"def handler(conn, uid):\n"
        f"    conn.execute(f'SELECT * FROM users WHERE id={{uid}}')\n",
        encoding="utf-8",
    )
    sarif = {
        "version": "2.1.0",
        "runs": [
            {
                "tool": {"driver": {"name": "Semgrep"}},
                "results": [
                    {
                        "ruleId": "python.lang.security.audit.formatted-sql-query",
                        "level": "error",
                        "message": {"text": "SQLi check"},
                        "locations": [
                            {
                                "physicalLocation": {
                                    "artifactLocation": {"uri": "evil.py"},
                                    "region": {"startLine": 4},
                                }
                            }
                        ],
                    }
                ],
            }
        ],
    }

    report = TriageEngine().triage_sarif(json.dumps(sarif), tmp_path)
    assert report.summary.confirmed == 1
    assert not pwn_marker.exists()


def test_adversarial_xss_secret_redaction_and_error_sanitization(tmp_path: Path) -> None:
    src = tmp_path / "xss_and_secret.py"
    src.write_text(
        "# <script>alert('from_comment')</script>\n"
        "API_TOKEN = 'ghp_abcdefghijklmnopqrstuvwxyz123456'\n"
        "def q(conn, uid):\n"
        "    conn.execute(f'SELECT * FROM t WHERE id={uid}')\n",
        encoding="utf-8",
    )
    xss_sarif = json.dumps(
        {
            "version": "2.1.0",
            "runs": [
                {
                    "tool": {"driver": {"name": "Semgrep"}},
                    "results": [
                        {
                            "ruleId": "python.lang.security.audit.formatted-sql-query",
                            "level": "error",
                            "message": {
                                "text": (
                                    "<svg onload=alert(1)> Bearer supersecrettokenvalue1234567890"
                                )
                            },
                            "locations": [
                                {
                                    "physicalLocation": {
                                        "artifactLocation": {"uri": "xss_and_secret.py"},
                                        "region": {"startLine": 4},
                                    }
                                }
                            ],
                        }
                    ],
                }
            ],
        }
    ).encode("utf-8")

    report = TriageEngine().triage_sarif(xss_sarif, tmp_path)
    html_report = export_report_html(report)
    assert "<script>alert('from_comment')</script>" not in html_report
    assert "<svg onload=alert(1)>" not in html_report
    assert "&lt;svg onload=alert(1)&gt;" in html_report
    assert "ghp_abcdefghijklmnopqrstuvwxyz123456" not in html_report
    assert "supersecrettokenvalue1234567890" not in html_report

    # Also test API persistence + HTML export + workspace restriction + error safety
    db_file = tmp_path / "adv.db"
    reset_engine_cache()
    settings = Settings(
        database_url=f"sqlite:///{db_file.as_posix()}",
        benchmark_dir=str(tmp_path),
        workspace_root=str(tmp_path),
        cors_origins="https://trusted.example.com",
        rate_limit_per_minute=100,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        imp = client.post(
            "/api/v1/runs/import",
            files={"sarif_file": ("xss.sarif", xss_sarif, "application/json")},
            data={"workspace_key": "default"},
        )
        assert imp.status_code == 201
        run_id = imp.json()["id"]

        # Reject unapproved workspace key
        bad_ws = client.post(
            "/api/v1/runs/import",
            files={"sarif_file": ("xss.sarif", xss_sarif, "application/json")},
            data={"workspace_key": "../../etc"},
        )
        assert bad_ws.status_code == 422

        # Export HTML from API and verify CSP + XSS escape + redaction
        resp_html = client.get(f"/api/v1/runs/{run_id}/report.html")
        assert resp_html.status_code == 200
        assert "default-src 'none'" in resp_html.headers["content-security-policy"]
        assert "<svg onload=alert(1)>" not in resp_html.text
        assert "ghp_abcdefghijklmnopqrstuvwxyz123456" not in resp_html.text

        # CORS must NOT echo untrusted origin
        cors_bad = client.get("/api/v1/health", headers={"Origin": "https://evil.attacker"})
        assert cors_bad.headers.get("access-control-allow-origin") is None
    reset_engine_cache()


def test_pyproject_lists_runtime_dependencies_cleanly() -> None:
    root = Path(__file__).resolve().parent.parent
    core_toml = (root / "packages" / "fpk-core" / "pyproject.toml").read_text(encoding="utf-8")
    cli_toml = (root / "packages" / "fpk-cli" / "pyproject.toml").read_text(encoding="utf-8")
    api_toml = (root / "apps" / "api" / "pyproject.toml").read_text(encoding="utf-8")
    assert "pydantic" in core_toml
    assert "typer" in cli_toml and "rich" in cli_toml and "fpk-core" in cli_toml
    for pkg in ("fastapi", "uvicorn", "sqlalchemy", "alembic", "pydantic-settings", "psycopg"):
        assert pkg in api_toml
    # Confirm SarifValidationError is still importable from fpk_core.sarif
    assert SarifValidationError.__name__ == "SarifValidationError"
