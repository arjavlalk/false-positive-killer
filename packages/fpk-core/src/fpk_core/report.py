"""Reproducible JSON and XSS-escaped self-contained HTML triage report exporters."""

from __future__ import annotations

from fpk_core.models import TriageReport, TriageResult, TriageStatus
from fpk_core.security import escape_html

_STATUS_BADGE_LABELS: dict[TriageStatus, tuple[str, str]] = {
    TriageStatus.CONFIRMED: ("CONFIRMED", "badge-confirmed"),
    TriageStatus.LIKELY_FALSE_POSITIVE: ("LIKELY FALSE POSITIVE", "badge-fp"),
    TriageStatus.NEEDS_REVIEW: ("NEEDS REVIEW", "badge-review"),
    TriageStatus.NOT_REPRODUCIBLE: ("NOT REPRODUCIBLE", "badge-unrepro"),
}


def export_report_json(report: TriageReport) -> str:
    """Export an auditable, deterministic JSON triage report."""
    return report.model_dump_json(indent=2)


def _render_result_row(item: TriageResult) -> str:
    finding = item.finding
    outcome = item.outcome
    decision = item.human_decision
    badge_label, badge_cls = _STATUS_BADGE_LABELS[outcome.status]

    ev_items = "".join(
        f"<li><span class='mono tag'>{escape_html(ev.kind)}</span> {escape_html(ev.summary)}</li>"
        for ev in outcome.evidence
    )
    if not ev_items:
        ev_items = "<li>No automated AST evidence recorded.</li>"

    refusal_html = ""
    if outcome.refusal_reason:
        refusal_html = (
            f"<div class='refusal-box'><strong>Refusal:</strong> "
            f"{escape_html(outcome.refusal_reason)}</div>"
        )

    fp_warning = ""
    if outcome.status == TriageStatus.LIKELY_FALSE_POSITIVE:
        fp_warning = (
            "<div class='safety-warn'>Likely false positive ≠ proven safe. "
            "Human sign-off required before suppressing.</div>"
        )

    excerpt_html = (
        f"<pre class='code-block'><code>{escape_html(item.context.raw_excerpt)}</code></pre>"
        if item.context.raw_excerpt
        else f"<div class='muted'>{escape_html(item.context.read_error or 'No excerpt')}</div>"
    )

    reviewer_str = escape_html(decision.reviewer or "Unassigned")
    decided_status_str = escape_html(
        decision.decided_status.value if decision.decided_status else "Pending"
    )
    note_str = escape_html(decision.note) if decision.note else "<span class='muted'>—</span>"
    cwes = ", ".join(finding.cwe_ids) if finding.cwe_ids else "—"
    file_hash = escape_html((item.context.file_sha256 or "n/a")[:16])
    verifier_meta = f"{escape_html(outcome.verifier_id)} v{escape_html(outcome.verifier_version)}"
    ctx_path = escape_html(item.context.resolved_path_rel)

    return f"""
    <article class="finding-card">
      <div class="finding-head">
        <div>
          <span class="pill mono">{escape_html(finding.tool)}</span>
          <span class="pill mono">{escape_html(finding.rule_id)}</span>
          <span class="pill">{escape_html(finding.severity.value.upper())}</span>
          <span class="pill mono">{escape_html(cwes)}</span>
        </div>
        <span class="badge {badge_cls}">{badge_label}</span>
      </div>
      <div class="location mono">
        {escape_html(finding.uri)}:{finding.start_line}
        <span class="muted">(sha256: {file_hash})</span>
      </div>
      <div class="four-col">
        <div class="col-box">
          <h4>1. Original Scanner Output</h4>
          <p>{escape_html(finding.message)}</p>
          <p class="muted mono">Fingerprint: {escape_html(finding.fingerprint[:24])}</p>
        </div>
        <div class="col-box">
          <h4>2. Deterministic Verifier Evidence</h4>
          <p class="muted mono">Verifier: {verifier_meta}</p>
          <ul>{ev_items}</ul>
          {refusal_html}
        </div>
        <div class="col-box">
          <h4>3. Automated Triage</h4>
          <p><span class="badge {badge_cls}">{badge_label}</span></p>
          <p>{escape_html(outcome.rationale)}</p>
          {fp_warning}
        </div>
        <div class="col-box">
          <h4>4. Human Reviewer Decision</h4>
          <p><strong>State:</strong> {escape_html(decision.state.value.upper())}</p>
          <p><strong>Decision:</strong> {decided_status_str}</p>
          <p><strong>Reviewer:</strong> {reviewer_str}</p>
          <p><strong>Note:</strong> {note_str}</p>
        </div>
      </div>
      <details>
        <summary>Inspect Read-Only Source Context ({ctx_path})</summary>
        {excerpt_html}
      </details>
    </article>
    """


def export_report_html(report: TriageReport) -> str:
    """Export a self-contained, strictly XSS-escaped HTML report styled in the FPK palette."""
    repro = report.reproducibility
    summary = report.summary
    cards_html = "\n".join(_render_result_row(r) for r in report.results)
    if not cards_html:
        cards_html = "<div class='empty'>No findings in SARIF report.</div>"

    source_hash_rows = "".join(
        f"<tr><td class='mono'>{escape_html(path)}</td>"
        f"<td class='mono'>{escape_html(digest)}</td></tr>"
        for path, digest in repro.source_hashes.items()
    )
    if not source_hash_rows:
        source_hash_rows = "<tr><td colspan='2' class='muted'>No source files hashed.</td></tr>"

    csp = "default-src 'none'; style-src 'unsafe-inline';"
    scanner_meta = f"{escape_html(repro.tool_name)} {escape_html(repro.tool_version)}"
    exec_iso = escape_html(repro.executed_at.isoformat())

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta http-equiv="Content-Security-Policy" content="{csp}" />
  <title>False Positive Killer — Triage Report ({escape_html(report.sarif_filename)})</title>
  <style>
    :root {{
      --bg-abyss: #101820;
      --bg-slate: #354B60;
      --accent-steel: #7394AC;
      --mist-ice: #B8D0DE;
      --surface-frost: #F0F5F7;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg-abyss);
      color: var(--surface-frost);
      font-family: 'Helvetica Neue', 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      line-height: 1.5;
    }}
    .mono {{
      font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace;
      font-size: 0.85em;
    }}
    .hero {{
      background:
        radial-gradient(circle at top right, rgba(115, 148, 172, 0.35), transparent 55%),
        linear-gradient(135deg, #101820 0%, #1c2c3b 55%, #354B60 100%);
      border-bottom: 1px solid rgba(184, 208, 222, 0.25);
      padding: 32px 24px;
    }}
    .container {{ max-width: 1240px; margin: 0 auto; }}
    h1 {{ margin: 0 0 8px; font-weight: 600; letter-spacing: -0.02em; font-size: 1.75rem; }}
    .subtitle {{ color: var(--mist-ice); margin: 0 0 16px; font-size: 0.95rem; }}
    .disclaimer {{
      background: rgba(217, 119, 6, 0.14);
      border: 1px solid rgba(217, 119, 6, 0.45);
      color: #FDE68A;
      border-radius: 10px;
      padding: 12px 16px;
      font-size: 0.9rem;
      margin-top: 12px;
    }}
    .kpis {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 12px;
      margin-top: 20px;
    }}
    .kpi {{
      background: rgba(53, 75, 96, 0.45);
      border: 1px solid rgba(184, 208, 222, 0.25);
      border-radius: 10px;
      padding: 12px 14px;
    }}
    .kpi-label {{
      color: var(--mist-ice);
      font-size: 0.78rem;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }}
    .kpi-val {{ font-size: 1.5rem; font-weight: 600; margin-top: 4px; }}
    .section {{ padding: 24px; }}
    .pill {{
      display: inline-block;
      border: 1px solid rgba(184, 208, 222, 0.25);
      background: rgba(53, 75, 96, 0.35);
      color: var(--surface-frost);
      border-radius: 999px;
      padding: 2px 10px;
      font-size: 0.75rem;
      margin-right: 6px;
    }}
    .badge {{
      display: inline-block;
      border-radius: 999px;
      padding: 3px 11px;
      font-size: 0.75rem;
      font-weight: 600;
      letter-spacing: 0.03em;
    }}
    .badge-confirmed {{
      background: rgba(225, 29, 72, 0.18);
      color: #FDA4AF;
      border: 1px solid rgba(225, 29, 72, 0.5);
    }}
    .badge-fp {{
      background: rgba(13, 148, 136, 0.18);
      color: #5EEAD4;
      border: 1px solid rgba(13, 148, 136, 0.5);
    }}
    .badge-review {{
      background: rgba(217, 119, 6, 0.18);
      color: #FCD34D;
      border: 1px solid rgba(217, 119, 6, 0.5);
    }}
    .badge-unrepro {{
      background: rgba(115, 148, 172, 0.22);
      color: var(--mist-ice);
      border: 1px solid rgba(115, 148, 172, 0.5);
    }}
    .finding-card {{
      background: rgba(26, 39, 51, 0.85);
      border: 1px solid rgba(184, 208, 222, 0.22);
      border-radius: 12px;
      padding: 18px;
      margin-bottom: 18px;
    }}
    .finding-head {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
    }}
    .location {{ margin: 10px 0 14px; color: var(--mist-ice); }}
    .four-col {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
      gap: 12px;
    }}
    .col-box {{
      background: rgba(16, 24, 32, 0.65);
      border: 1px solid rgba(184, 208, 222, 0.16);
      border-radius: 8px;
      padding: 12px;
      font-size: 0.88rem;
    }}
    .col-box h4 {{
      margin: 0 0 8px;
      font-size: 0.82rem;
      color: var(--accent-steel);
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }}
    .col-box ul {{ padding-left: 18px; margin: 6px 0; }}
    .safety-warn {{
      margin-top: 8px;
      padding: 8px 10px;
      border-radius: 6px;
      background: rgba(217, 119, 6, 0.14);
      border: 1px solid rgba(217, 119, 6, 0.4);
      color: #FDE68A;
      font-size: 0.8rem;
    }}
    .refusal-box {{
      margin-top: 8px;
      padding: 8px 10px;
      border-radius: 6px;
      background: rgba(115, 148, 172, 0.16);
      border: 1px solid rgba(115, 148, 172, 0.35);
      font-size: 0.8rem;
    }}
    details {{ margin-top: 12px; }}
    summary {{ cursor: pointer; color: var(--accent-steel); font-size: 0.86rem; font-weight: 500; }}
    .code-block {{
      background: #0b1117;
      border: 1px solid rgba(184, 208, 222, 0.18);
      border-radius: 8px;
      padding: 12px;
      overflow-x: auto;
      font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace;
      font-size: 0.82rem;
      color: var(--surface-frost);
    }}
    .muted {{ color: rgba(184, 208, 222, 0.72); }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 12px; font-size: 0.85rem; }}
    th, td {{
      text-align: left;
      padding: 8px 10px;
      border-bottom: 1px solid rgba(184, 208, 222, 0.18);
    }}
    th {{ color: var(--mist-ice); font-weight: 500; }}
  </style>
</head>
<body>
  <header class="hero">
    <div class="container">
      <div class="pill mono">False Positive Killer v{escape_html(repro.fpk_version)}</div>
      <h1>Auditable SARIF Triage &amp; Deterministic Verification Report</h1>
      <p class="subtitle">
        Report <span class="mono">{escape_html(report.report_id)}</span> &middot;
        SARIF <span class="mono">{escape_html(report.sarif_filename)}</span> &middot;
        Workspace <span class="mono">{escape_html(report.workspace_label)}</span>
      </p>
      <div class="disclaimer">
        <strong>Core Truth Guardrail:</strong> {escape_html(report.false_positive_disclaimer)}
      </div>
      <div class="kpis">
        <div class="kpi">
          <div class="kpi-label">Imported</div>
          <div class="kpi-val">{summary.total}</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Confirmed</div>
          <div class="kpi-val">{summary.confirmed}</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Likely FP</div>
          <div class="kpi-val">{summary.likely_false_positive}</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Needs Review</div>
          <div class="kpi-val">{summary.needs_review}</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Human Approved</div>
          <div class="kpi-val">{summary.human_approved}</div>
        </div>
      </div>
    </div>
  </header>
  <main class="container section">
    <h2>Findings (4-Column Evidence Chain)</h2>
    {cards_html}
    <h2>Reproducibility Metadata</h2>
    <div class="finding-card">
      <p><strong>Scanner:</strong> <span class="mono">{scanner_meta}</span></p>
      <p><strong>Command:</strong> <span class="mono">{escape_html(repro.command)}</span></p>
      <p>
        <strong>SARIF SHA-256:</strong>
        <span class="mono">{escape_html(repro.sarif_sha256)}</span>
      </p>
      <p>
        <strong>AI Summarizer Mode:</strong>
        <span class="mono">{escape_html(repro.ai_mode)}</span>
      </p>
      <p><strong>Executed At (UTC):</strong> <span class="mono">{exec_iso}</span></p>
      <table>
        <thead><tr><th>Inspected Source File</th><th>SHA-256</th></tr></thead>
        <tbody>{source_hash_rows}</tbody>
      </table>
    </div>
  </main>
</body>
</html>
"""
