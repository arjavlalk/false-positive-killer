"""FastAPI application and /api/v1 REST endpoints for False Positive Killer."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, Response
from sqlalchemy.orm import Session

from fpk_api.config import Settings, get_settings
from fpk_api.database import build_engine, build_session_factory, get_db
from fpk_api.db_models import Base
from fpk_api.schemas import (
    DemoOption,
    DemoRunRequest,
    HealthResponse,
    HumanDecisionRequest,
    OverviewStatsResponse,
    PersistedFindingDTO,
    TriageRunDetailDTO,
    TriageRunSummaryDTO,
    VerifiersAndBenchmarkResponse,
    WorkspaceOption,
    WorkspacesCatalogResponse,
)
from fpk_api.security import (
    SecurityHeadersAndRateLimitMiddleware,
    SlidingWindowRateLimiter,
    read_upload_bounded,
    resolve_approved_workspace,
)
from fpk_api.service import (
    build_triage_report_from_run,
    get_finding_detail,
    get_overview_stats,
    get_run_detail,
    get_verifiers_metadata,
    list_findings,
    list_runs,
    load_demo_sarif_bytes,
    record_human_decision,
    run_triage_and_persist,
)
from fpk_core import FPK_VERSION, get_default_verifiers, run_benchmark
from fpk_core.report import export_report_html, export_report_json
from fpk_core.sarif import SarifValidationError
from fpk_core.security import PathTraversalError, PayloadTooLargeError, SecurityValidationError


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Create and configure the hardened FastAPI application."""
    settings = custom_settings or get_settings()
    rate_limiter = SlidingWindowRateLimiter(
        limit_per_window=settings.rate_limit_per_minute,
        window_seconds=60,
    )

    @asynccontextmanager
    async def lifespan(fastapi_app: FastAPI) -> AsyncIterator[None]:
        engine = build_engine(settings.effective_database_url)
        fastapi_app.state.engine = engine
        fastapi_app.state.session_factory = build_session_factory(engine)
        Base.metadata.create_all(bind=engine)
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="False Positive Killer (FPK) API",
        version=FPK_VERSION,
        description=(
            "Security-hardened SARIF 2.1.0 triage, deterministic AST verification, "
            "and human-in-the-loop review backend."
        ),
        lifespan=lifespan,
    )

    app.state.rate_limiter = rate_limiter
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )
    app.add_middleware(SecurityHeadersAndRateLimitMiddleware, limiter=rate_limiter)

    @app.exception_handler(Exception)
    async def safe_unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
        # Never expose stack traces or internal host paths in API responses.
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error. Check server logs for diagnostics."},
        )

    router = APIRouter(prefix="/api/v1")

    @router.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            version=FPK_VERSION,
            ai_mode=settings.ai_mode,
            verifiers_loaded=len(get_default_verifiers()),
        )

    @router.get("/workspaces", response_model=WorkspacesCatalogResponse)
    def workspaces_catalog() -> WorkspacesCatalogResponse:
        return WorkspacesCatalogResponse(
            workspaces=[
                WorkspaceOption(
                    key="benchmarks",
                    label="Curated Paired Benchmarks",
                    description=(
                        "Built-in vulnerable, patched, and ambiguous Python fixtures "
                        "(examples/benchmarks)."
                    ),
                ),
            ],
            demos=[
                DemoOption(
                    demo_id="semgrep_demo",
                    label="Semgrep Paired Benchmark Demo",
                    tool="semgrep",
                    description=(
                        "10 paired SQL injection & command execution findings "
                        "(vulnerable, patched, ambiguous)."
                    ),
                ),
                DemoOption(
                    demo_id="codeql_demo",
                    label="CodeQL Paired Benchmark Demo",
                    tool="codeql",
                    description=(
                        "10 paired path traversal & unsafe YAML/deserialization findings "
                        "(vulnerable, patched, ambiguous)."
                    ),
                ),
            ],
        )

    @router.get("/overview", response_model=OverviewStatsResponse)
    def overview(db: Annotated[Session, Depends(get_db)]) -> OverviewStatsResponse:
        return get_overview_stats(db, settings.resolved_benchmark_dir)

    @router.post("/runs/import", response_model=TriageRunDetailDTO, status_code=201)
    async def import_sarif_run(
        request: Request,
        db: Annotated[Session, Depends(get_db)],
        sarif_file: Annotated[UploadFile, File(description="SARIF 2.1.0 JSON file (max 10 MiB)")],
        workspace_key: Annotated[str, Form()] = "benchmarks",
    ) -> TriageRunDetailDTO:
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > settings.max_sarif_bytes + 4096:
                    raise HTTPException(
                        status_code=413,
                        detail=(
                            f"Uploaded SARIF exceeds maximum allowed size of "
                            f"{settings.max_sarif_bytes} bytes."
                        ),
                    )
            except ValueError:
                pass

        try:
            raw_bytes = await read_upload_bounded(sarif_file, settings.max_sarif_bytes)
            ws_root, ws_label = resolve_approved_workspace(
                workspace_key,
                settings.resolved_benchmark_dir,
                settings.resolved_workspace_root,
            )
        except PayloadTooLargeError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        safe_filename = Path(sarif_file.filename or "upload.sarif").name or "upload.sarif"
        try:
            return run_triage_and_persist(
                db=db,
                sarif_payload=raw_bytes,
                workspace_root=ws_root,
                workspace_label=ws_label,
                sarif_filename=safe_filename,
                command=f"POST /api/v1/runs/import ({safe_filename})",
                max_bytes=settings.max_sarif_bytes,
            )
        except PayloadTooLargeError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from exc
        except (SarifValidationError, PathTraversalError, SecurityValidationError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/runs/demo", response_model=TriageRunDetailDTO, status_code=201)
    def run_curated_demo(
        payload: DemoRunRequest,
        db: Annotated[Session, Depends(get_db)],
    ) -> TriageRunDetailDTO:
        bench_dir = settings.resolved_benchmark_dir
        try:
            raw_bytes, filename = load_demo_sarif_bytes(bench_dir, payload.demo_id)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail="Demo SARIF fixture unavailable.") from exc

        return run_triage_and_persist(
            db=db,
            sarif_payload=raw_bytes,
            workspace_root=bench_dir,
            workspace_label="examples/benchmarks",
            sarif_filename=filename,
            command=f"POST /api/v1/runs/demo ({payload.demo_id})",
            max_bytes=settings.max_sarif_bytes,
        )

    @router.get("/runs", response_model=list[TriageRunSummaryDTO])
    def get_runs(
        db: Annotated[Session, Depends(get_db)],
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
    ) -> list[TriageRunSummaryDTO]:
        return list_runs(db, limit=limit)

    @router.get("/runs/{run_id}", response_model=TriageRunDetailDTO)
    def get_run(run_id: str, db: Annotated[Session, Depends(get_db)]) -> TriageRunDetailDTO:
        detail = get_run_detail(db, run_id)
        if detail is None:
            raise HTTPException(status_code=404, detail="Triage run not found.")
        return detail

    @router.get("/findings", response_model=list[PersistedFindingDTO])
    def get_findings(
        db: Annotated[Session, Depends(get_db)],
        run_id: str | None = None,
        status: str | None = None,
        severity: str | None = None,
        tool: str | None = None,
        rule_id: str | None = None,
        human_state: str | None = None,
        q: str | None = None,
        limit: Annotated[int, Query(ge=1, le=500)] = 200,
    ) -> list[PersistedFindingDTO]:
        return list_findings(
            db=db,
            run_id=run_id,
            status=status,
            severity=severity,
            tool=tool,
            rule_id=rule_id,
            human_state=human_state,
            q=q,
            limit=limit,
        )

    @router.get("/findings/{finding_pk}", response_model=PersistedFindingDTO)
    def get_finding(
        finding_pk: str, db: Annotated[Session, Depends(get_db)]
    ) -> PersistedFindingDTO:
        item = get_finding_detail(db, finding_pk)
        if item is None:
            raise HTTPException(status_code=404, detail="Finding not found.")
        return item

    @router.post("/findings/{finding_pk}/decision", response_model=PersistedFindingDTO)
    def submit_human_decision(
        finding_pk: str,
        payload: HumanDecisionRequest,
        db: Annotated[Session, Depends(get_db)],
    ) -> PersistedFindingDTO:
        try:
            updated = record_human_decision(db, finding_pk, payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if updated is None:
            raise HTTPException(status_code=404, detail="Finding not found.")
        return updated

    @router.get("/benchmarks", response_model=VerifiersAndBenchmarkResponse)
    def benchmarks_and_verifiers() -> VerifiersAndBenchmarkResponse:
        report = run_benchmark(settings.resolved_benchmark_dir)
        return VerifiersAndBenchmarkResponse(
            verifiers=get_verifiers_metadata(),
            benchmark=report,
        )

    @router.get("/runs/{run_id}/report.json")
    def download_report_json(run_id: str, db: Annotated[Session, Depends(get_db)]) -> Response:
        report = build_triage_report_from_run(db, run_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Triage run not found.")
        return Response(
            content=export_report_json(report),
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="fpk-report-{run_id[:8]}.json"',
                "X-Content-Type-Options": "nosniff",
            },
        )

    @router.get("/runs/{run_id}/report.html")
    def download_report_html(run_id: str, db: Annotated[Session, Depends(get_db)]) -> HTMLResponse:
        report = build_triage_report_from_run(db, run_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Triage run not found.")
        return HTMLResponse(
            content=export_report_html(report),
            headers={
                "Content-Security-Policy": (
                    "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none';"
                ),
                "X-Content-Type-Options": "nosniff",
            },
        )

    app.include_router(router)
    return app


app = create_app()
