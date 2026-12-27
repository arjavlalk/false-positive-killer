"""Offline-capable Typer CLI for False Positive Killer (`fpk`)."""

from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from fpk_core import FPK_VERSION, TriageEngine, TriageReport, parse_sarif, run_benchmark
from fpk_core.report import export_report_html, export_report_json
from fpk_core.sarif import SarifValidationError
from fpk_core.security import SecurityValidationError, check_json_depth_and_parse

app = typer.Typer(
    name="fpk",
    help="False Positive Killer — SARIF 2.1.0 deterministic triage & verification CLI.",
    no_args_is_help=True,
)
console = Console()
err_console = Console(stderr=True)


class ReportFormat(StrEnum):
    JSON = "json"
    HTML = "html"


def _default_benchmark_dir() -> Path:
    return Path.cwd() / "examples" / "benchmarks"


@app.command()
def version() -> None:
    """Print FPK version."""
    console.print(f"fpk {FPK_VERSION}")


@app.command()
def inspect(
    sarif_path: Annotated[Path, typer.Argument(help="Path to SARIF 2.1.0 JSON file.")],
) -> None:
    """Safely parse and inspect a SARIF 2.1.0 file without inspecting source code."""
    if not sarif_path.is_file():
        err_console.print(f"[red]Error:[/red] SARIF file not found: {sarif_path}")
        raise typer.Exit(code=1)

    try:
        findings, sarif_sha, tool, tool_ver = parse_sarif(sarif_path.read_bytes())
    except (SarifValidationError, SecurityValidationError, OSError) as exc:
        err_console.print(f"[red]Validation failed:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    console.print(f"[bold]Tool:[/bold] {tool} ({tool_ver})")
    console.print(f"[bold]SARIF SHA-256:[/bold] {sarif_sha}")
    console.print(f"[bold]Total Findings:[/bold] {len(findings)}")

    table = Table(title="Normalized SARIF Findings")
    table.add_column("ID", style="cyan")
    table.add_column("Rule ID")
    table.add_column("Severity")
    table.add_column("Location")
    for f in findings:
        table.add_row(f.finding_id, f.rule_id, f.severity.value, f"{f.uri}:{f.start_line}")
    console.print(table)


@app.command()
def triage(
    sarif_path: Annotated[Path, typer.Argument(help="Path to SARIF 2.1.0 JSON file.")],
    repo: Annotated[Path, typer.Option("--repo", help="Approved workspace root directory.")],
    out: Annotated[Path | None, typer.Option("--out", help="Output report path.")] = None,
    fmt: Annotated[
        ReportFormat, typer.Option("--format", help="Output format.")
    ] = ReportFormat.JSON,
    fail_on_confirmed: Annotated[
        bool,
        typer.Option("--fail-on-confirmed", help="Exit with code 2 if any finding is confirmed."),
    ] = False,
    fail_on_needs_review: Annotated[
        bool,
        typer.Option(
            "--fail-on-needs-review",
            help="Exit with code 3 if any finding requires manual review.",
        ),
    ] = False,
) -> None:
    """Ingest a SARIF file, safely inspect workspace context, and run deterministic verifiers."""
    if not sarif_path.is_file():
        err_console.print(f"[red]Error:[/red] SARIF file not found: {sarif_path}")
        raise typer.Exit(code=1)
    if not repo.is_dir():
        err_console.print(f"[red]Error:[/red] Workspace directory not found: {repo}")
        raise typer.Exit(code=1)

    engine = TriageEngine()
    try:
        report = engine.triage_sarif(
            sarif_payload=sarif_path.read_bytes(),
            workspace_root=repo,
            sarif_filename=sarif_path.name,
            command=f"fpk triage {sarif_path.name} --repo {repo.name} --format {fmt.value}",
        )
    except (SarifValidationError, SecurityValidationError, OSError) as exc:
        err_console.print(f"[red]Triage rejected:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    rendered = (
        export_report_html(report) if fmt == ReportFormat.HTML else export_report_json(report)
    )
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rendered, encoding="utf-8")
        console.print(f"Wrote {fmt.value.upper()} report to {out}")
    elif fmt == ReportFormat.HTML:
        typer.echo(rendered)

    table = Table(title=f"FPK Triage Summary ({report.sarif_filename})")
    table.add_column("Metric")
    table.add_column("Count", justify="right")
    s = report.summary
    table.add_row("Imported", str(s.total))
    table.add_row("Confirmed", str(s.confirmed))
    table.add_row("Likely False Positive (!= proven safe)", str(s.likely_false_positive))
    table.add_row("Needs Review", str(s.needs_review))
    table.add_row("Not Reproducible", str(s.not_reproducible))
    table.add_row("Human Pending", str(s.human_pending))
    console.print(table)
    console.print(f"[yellow]{report.false_positive_disclaimer}[/yellow]")

    if fail_on_confirmed and s.confirmed > 0:
        raise typer.Exit(code=2)
    if fail_on_needs_review and s.needs_review > 0:
        raise typer.Exit(code=3)


@app.command("verify-benchmark")
def verify_benchmark(
    benchmark_dir: Annotated[
        Path | None,
        typer.Option(
            "--benchmark-dir", help="Path to benchmark directory containing manifest.json."
        ),
    ] = None,
    as_json: Annotated[bool, typer.Option("--json", help="Emit JSON metrics.")] = False,
) -> None:
    """Run deterministic verifiers against the paired vulnerable/patched benchmark dataset."""
    target_dir = benchmark_dir if benchmark_dir is not None else _default_benchmark_dir()
    if not (target_dir / "manifest.json").is_file():
        err_console.print(f"[red]Error:[/red] manifest.json not found in {target_dir}")
        raise typer.Exit(code=1)

    report = run_benchmark(target_dir)
    if as_json:
        typer.echo(report.model_dump_json(indent=2))
    else:
        m = report.metrics
        table = Table(title="FPK Paired Benchmark Verification")
        table.add_column("Metric")
        table.add_column("Value", justify="right")
        table.add_row("Total Cases", str(m.total_cases))
        table.add_row("Passed Cases", f"{m.passed_cases}/{m.total_cases}")
        table.add_row("True Positives (TP)", str(m.true_positives))
        table.add_row("True Negatives (TN)", str(m.true_negatives))
        table.add_row("False Positives (FP)", str(m.false_positives))
        table.add_row("False Negatives (FN)", str(m.false_negatives))
        table.add_row("Expected Refusals Caught", str(m.expected_refusals_caught))
        table.add_row("Unexpected Refusals", str(m.unexpected_refusals))
        table.add_row("Precision", f"{m.precision:.4f}" if m.precision is not None else "N/A")
        table.add_row("Recall", f"{m.recall:.4f}" if m.recall is not None else "N/A")
        table.add_row("Refusal Rate", f"{m.refusal_rate:.4f}")
        console.print(table)

    if report.metrics.passed_cases != report.metrics.total_cases:
        raise typer.Exit(code=1)


@app.command()
def report(
    triage_json: Annotated[Path, typer.Argument(help="Existing triage JSON report file.")],
    fmt: Annotated[
        ReportFormat, typer.Option("--format", help="Output format.")
    ] = ReportFormat.HTML,
    out: Annotated[Path | None, typer.Option("--out", help="Output file path.")] = None,
) -> None:
    """Render an existing triage JSON report into HTML or JSON."""
    if not triage_json.is_file():
        err_console.print(f"[red]Error:[/red] Triage JSON not found: {triage_json}")
        raise typer.Exit(code=1)

    try:
        parsed = check_json_depth_and_parse(triage_json.read_bytes())
        parsed_report = TriageReport.model_validate(parsed)
    except (SecurityValidationError, ValueError, json.JSONDecodeError) as exc:
        err_console.print(f"[red]Invalid report JSON:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    rendered = (
        export_report_html(parsed_report)
        if fmt == ReportFormat.HTML
        else export_report_json(parsed_report)
    )
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rendered, encoding="utf-8")
        console.print(f"Exported {fmt.value.upper()} report to {out}")
    else:
        typer.echo(rendered)
