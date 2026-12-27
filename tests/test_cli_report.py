"""Phase 4 tests for Typer CLI and JSON/HTML report exporters."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from fpk_cli.main import app
from fpk_core import TriageEngine
from fpk_core.report import export_report_html, export_report_json

runner = CliRunner()


def test_cli_version_and_inspect() -> None:
    res_ver = runner.invoke(app, ["version"])
    assert res_ver.exit_code == 0
    assert "0.1.0" in res_ver.stdout

    sarif_path = Path("examples/benchmarks/sarif/semgrep_demo.sarif")
    res_inspect = runner.invoke(app, ["inspect", str(sarif_path)])
    assert res_inspect.exit_code == 0
    assert "semgrep" in res_inspect.stdout


def test_cli_triage_exit_codes_and_report_export(tmp_path: Path) -> None:
    sarif_path = Path("examples/benchmarks/sarif/semgrep_demo.sarif")
    repo_path = Path("examples/benchmarks")
    out_json = tmp_path / "triage.json"
    out_html = tmp_path / "triage.html"

    res_ok = runner.invoke(
        app,
        ["triage", str(sarif_path), "--repo", str(repo_path), "--out", str(out_json)],
    )
    assert res_ok.exit_code == 0
    assert out_json.is_file()

    res_fail = runner.invoke(
        app,
        [
            "triage",
            str(sarif_path),
            "--repo",
            str(repo_path),
            "--fail-on-confirmed",
        ],
    )
    assert res_fail.exit_code == 2

    res_rep = runner.invoke(
        app,
        ["report", str(out_json), "--format", "html", "--out", str(out_html)],
    )
    assert res_rep.exit_code == 0
    html_text = out_html.read_text(encoding="utf-8")
    assert "likely_false_positive is NOT proven safe" in html_text
    assert "Content-Security-Policy" in html_text


def test_cli_verify_benchmark_passes() -> None:
    res = runner.invoke(app, ["verify-benchmark", "--json"])
    assert res.exit_code == 0
    data = json.loads(res.stdout)
    assert data["metrics"]["passed_cases"] == 20
    assert data["metrics"]["total_cases"] == 20


def test_html_report_strictly_escapes_xss_payloads(tmp_path: Path) -> None:
    src = tmp_path / "vuln.py"
    src.write_text(
        "# <img src=x onerror=alert(1)>\n"
        "def run(conn, uid):\n"
        "    conn.execute(f'SELECT * FROM t WHERE id={uid}')\n",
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
                        "message": {"text": "<script>alert('xss')</script>"},
                        "locations": [
                            {
                                "physicalLocation": {
                                    "artifactLocation": {"uri": "vuln.py"},
                                    "region": {"startLine": 3},
                                }
                            }
                        ],
                    }
                ],
            }
        ],
    }
    report = TriageEngine().triage_sarif(json.dumps(sarif), tmp_path)
    raw_json = export_report_json(report)
    assert "vuln.py" in raw_json
    html_out = export_report_html(report)
    assert "<script>alert('xss')</script>" not in html_out
    assert "&lt;script&gt;alert(&#x27;xss&#x27;)&lt;/script&gt;" in html_out
    assert "<img src=x onerror=alert(1)>" not in html_out
    assert "&lt;img src=x onerror=alert(1)&gt;" in html_out
