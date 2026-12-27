"""Phase 5 tests for FastAPI endpoints, SQLAlchemy/Alembic persistence, and security controls."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fpk_api.config import Settings
from fpk_api.database import reset_engine_cache
from fpk_api.main import create_app


@pytest.fixture()
def api_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "test_fpk.db"
    bench_dir = Path(__file__).resolve().parent.parent / "examples" / "benchmarks"
    monkeypatch.setenv("FPK_DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("FPK_BENCHMARK_DIR", str(bench_dir))
    monkeypatch.setenv("FPK_WORKSPACE_ROOT", str(bench_dir))
    reset_engine_cache()
    settings = Settings(
        database_url=f"sqlite:///{db_file.as_posix()}",
        benchmark_dir=str(bench_dir),
        workspace_root=str(bench_dir),
        cors_origins="https://fpk.example.com",
        rate_limit_per_minute=200,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        yield client
    reset_engine_cache()


def test_alembic_upgrade_head_on_fresh_sqlite(tmp_path: Path) -> None:
    db_file = tmp_path / "alembic_check.db"
    api_dir = Path(__file__).resolve().parent.parent / "apps" / "api"
    env = {
        **dict(__import__("os").environ),
        "FPK_DATABASE_URL": f"sqlite:///{db_file.as_posix()}",
    }
    proc = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=api_dir,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert db_file.exists()


def test_api_health_workspaces_demo_decision_and_reports(api_client: TestClient) -> None:
    health = api_client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["ai_mode"] == "disabled"
    assert health.headers["x-content-type-options"] == "nosniff"
    assert "content-security-policy" in health.headers

    ws = api_client.get("/api/v1/workspaces")
    assert ws.status_code == 200
    assert len(ws.json()["demos"]) == 2

    demo = api_client.post("/api/v1/runs/demo", json={"demo_id": "semgrep_demo"})
    assert demo.status_code == 201
    run_data = demo.json()
    run_id = run_data["id"]
    assert run_data["summary"]["total"] == 10
    assert run_data["summary"]["confirmed"] == 4
    assert run_data["summary"]["likely_false_positive"] == 4
    assert run_data["summary"]["needs_review"] == 2
    assert run_data["summary"]["human_pending"] == 10

    # Approve one likely_false_positive finding as human reviewer
    fp_item = next(
        f for f in run_data["findings"] if f["outcome"]["status"] == "likely_false_positive"
    )
    dec_res = api_client.post(
        f"/api/v1/findings/{fp_item['id']}/decision",
        json={
            "action": "approve",
            "reviewer": "alice.sec",
            "note": "Verified parameterized SQLite tuple binding.",
        },
    )
    assert dec_res.status_code == 200
    assert dec_res.json()["human_decision"]["state"] == "approved"
    assert dec_res.json()["human_decision"]["reviewer"] == "alice.sec"

    # Confirm overview reflects real human_approved count
    ov = api_client.get("/api/v1/overview")
    assert ov.status_code == 200
    assert ov.json()["human_approved"] == 1
    assert ov.json()["benchmark_summary"]["metrics"]["passed_cases"] == 20

    # Filter findings
    filtered = api_client.get("/api/v1/findings", params={"run_id": run_id, "status": "confirmed"})
    assert filtered.status_code == 200
    assert len(filtered.json()) == 4

    # Export JSON and HTML reports
    rep_json = api_client.get(f"/api/v1/runs/{run_id}/report.json")
    assert rep_json.status_code == 200
    assert rep_json.json()["summary"]["human_approved"] == 1

    rep_html = api_client.get(f"/api/v1/runs/{run_id}/report.html")
    assert rep_html.status_code == 200
    assert "likely_false_positive is NOT proven safe" in rep_html.text
    assert "alice.sec" in rep_html.text


def test_api_import_upload_and_benchmarks_endpoint(api_client: TestClient) -> None:
    sarif_bytes = (
        Path(__file__).resolve().parent.parent
        / "examples"
        / "benchmarks"
        / "sarif"
        / "codeql_demo.sarif"
    ).read_bytes()
    resp = api_client.post(
        "/api/v1/runs/import",
        files={"sarif_file": ("codeql_demo.sarif", sarif_bytes, "application/json")},
        data={"workspace_key": "benchmarks"},
    )
    assert resp.status_code == 201
    assert resp.json()["summary"]["total"] == 10

    bench = api_client.get("/api/v1/benchmarks")
    assert bench.status_code == 200
    assert len(bench.json()["verifiers"]) == 4
    assert bench.json()["benchmark"]["metrics"]["total_cases"] == 20


def test_api_rejects_bad_sarif_oversized_and_rate_limit(tmp_path: Path) -> None:
    bench_dir = Path(__file__).resolve().parent.parent / "examples" / "benchmarks"
    db_file = tmp_path / "sec_fpk.db"
    reset_engine_cache()
    settings = Settings(
        database_url=f"sqlite:///{db_file.as_posix()}",
        benchmark_dir=str(bench_dir),
        workspace_root=str(bench_dir),
        max_sarif_bytes=2048,
        rate_limit_per_minute=4,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        # 1) Oversized -> 413
        big = b'{"version":"2.1.0","runs":[' + b" " * 3000 + b"]}"
        r_big = client.post(
            "/api/v1/runs/import",
            files={"sarif_file": ("big.sarif", big, "application/json")},
            data={"workspace_key": "benchmarks"},
        )
        assert r_big.status_code == 413

        # 2) Malformed / path traversal -> 422
        bad_sarif = json.dumps(
            {
                "version": "2.1.0",
                "runs": [
                    {
                        "tool": {"driver": {"name": "semgrep"}},
                        "results": [
                            {
                                "ruleId": "python.lang.security.audit.formatted-sql-query",
                                "message": {"text": "x"},
                                "locations": [
                                    {
                                        "physicalLocation": {
                                            "artifactLocation": {"uri": "../../etc/passwd"},
                                            "region": {"startLine": 1},
                                        }
                                    }
                                ],
                            }
                        ],
                    }
                ],
            }
        ).encode()
        r_bad = client.post(
            "/api/v1/runs/import",
            files={"sarif_file": ("bad.sarif", bad_sarif, "application/json")},
            data={"workspace_key": "benchmarks"},
        )
        assert r_bad.status_code == 422

        # 3) Sliding-window rate limit -> 429 (2 requests already used, 3 & 4 ok, 5th -> 429)
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/api/v1/health").status_code == 200
        r_429 = client.get("/api/v1/health")
        assert r_429.status_code == 429
    reset_engine_cache()
