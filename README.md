# False Positive Killer (FPK)

**v0.1.0** — Security-hardened SARIF 2.1.0 triage, pure-AST deterministic verification, and human-in-the-loop review platform.

> **Core Truth Principle:** `likely_false_positive` is **NOT** "proven safe". Production findings must never be auto-closed or suppressed without explicit human approval. Deterministic verifiers and human reviewers — never ungrounded LLM reasoning — determine every triage status.

---

## Architecture

```text
SARIF 2.1.0 (Semgrep / CodeQL)
        │  [<=10 MiB, depth <=64, Pydantic v2 validation]
        ▼
Safe Context Extractor ──▶ Path Canonicalization (resolve() + symlink escape block)
        │
        ▼
RuleVerifier Plugins (Pure Python AST, Zero Host Code Execution)
  ├── sql_injection_ast
  ├── command_execution_ast
  ├── path_traversal_ast
  └── unsafe_yaml_deserialization_ast
        │
        ├──▶ Deterministic Verdict (confirmed / likely_false_positive / not_reproducible)
        └──▶ Explicit Refusal (needs_review when indirection prevents proof)
        │
        ▼
Human Sign-Off Workflow (FastAPI + SQLAlchemy/Alembic + Next.js 15 Triage Studio)
        │
        ▼
Reproducible Reports (JSON + XSS-Escaped HTML with SHA-256 Reproducibility Strip)
```

- `packages/fpk-core` — Standalone Python analysis, SARIF parser, AST plugin engine, security boundaries, and report exporters (zero coupling to FastAPI, SQLAlchemy, or Next.js).
- `packages/fpk-cli` — Offline-capable Typer CLI (`fpk`) sharing `fpk-core`.
- `apps/api` — Hardened FastAPI REST backend with SQLAlchemy + Alembic (SQLite locally, PostgreSQL in production), sliding-window rate limiting, strict CORS, and CSP headers.
- `apps/web` — Next.js 15 + TypeScript + Tailwind CSS triage studio with split-pane keyboard navigation (`j`/`k`), 4-column evidence cards, dark/light mode, and benchmark explorer.
- `examples/benchmarks` — Curated Semgrep/CodeQL SARIF files paired with vulnerable, patched, and ambiguous Python fixtures.

---

## Quick Start

### 1. Python CLI & Core (`uv`)

```bash
uv sync --group dev

# Inspect a SARIF file safely
uv run fpk inspect examples/benchmarks/sarif/semgrep_demo.sarif

# Run deterministic triage and export an XSS-escaped HTML report
uv run fpk triage examples/benchmarks/sarif/semgrep_demo.sarif \
  --repo examples/benchmarks \
  --format html \
  --out report.html

# Verify paired benchmark precision, recall, and refusal rate
uv run fpk verify-benchmark
```

CI exit codes for `fpk triage`:
- `0` — Completed (or no `--fail-on-*` trigger)
- `1` — Validation, traversal, or I/O error
- `2` — Confirmed vulnerabilities found (with `--fail-on-confirmed`)
- `3` — Manual-review findings found (with `--fail-on-needs-review`)

### 2. Full Stack Locally (API + Next.js Studio)

```bash
# Terminal 1: FastAPI backend (port 8000)
cd apps/api
uv run alembic upgrade head
uv run uvicorn fpk_api.main:app --host 127.0.0.1 --port 8000

# Terminal 2: Next.js 15 frontend (port 3000)
cd apps/web
npm ci
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 npm run dev
```

Or with Docker Compose:

```bash
docker compose up --build
```

---

## Paired Benchmark Results (Real Verified Runs)

Measured directly via `uv run fpk verify-benchmark` over the 20 curated cases in [`examples/benchmarks/manifest.json`](examples/benchmarks/manifest.json):

| Metric | Value |
|---|---|
| Total Paired & Refusal Cases | 20 |
| Passed Cases | 20 / 20 |
| True Positives (TP) | 8 |
| True Negatives (TN) | 8 |
| False Positives (FP) | 0 |
| False Negatives (FN) | 0 |
| Expected Refusals Caught (`needs_review`) | 4 |
| Unexpected Refusals | 0 |
| Precision | 1.0000 |
| Recall | 1.0000 |
| Refusal Rate | 0.2000 |

See [docs/benchmark.md](docs/benchmark.md) and [docs/verifiers.md](docs/verifiers.md) for case-by-case breakdowns.

---

## Security Model & Known Limitations

- **Never executes untrusted target code on the host:** All built-in verifiers inspect Python source strictly via `ast.parse()`. Optional Docker isolation never falls back to host execution.
- **Traversal & Symlink Protection:** Rejects `..`, null bytes, external schemes, and symlinks pointing outside the approved workspace root.
- **Stored XSS & Secret Redaction:** Escapes all untrusted SARIF/source/reviewer strings via `html.escape(..., quote=True)` in HTML reports and React JSX text nodes in Next.js (`dangerouslySetInnerHTML` forbidden via ESLint).
- **AI Privacy & Non-Authority:** Disabled by default (`FPK_AI_MODE=disabled`). Even when enabled locally or explicitly opted in (`FPK_ALLOW_EXTERNAL_AI=true`), AI output can only summarize already-collected deterministic evidence and cannot modify `TriageStatus`.
- **Current Limitations (v0.1.0):**
  - Verifiers inspect intraprocedural Python AST patterns; cross-file/framework indirection intentionally returns `needs_review` rather than guessing.
  - Built-in verifiers target Python SQLi, command execution, path traversal, and YAML/pickle deserialization; unsupported rules safely refuse to `needs_review`.
  - In-memory rate limiting is single-instance; multi-replica production deployments should front the API with edge/Redis rate limiting.

---

## Documentation

- [Architecture](docs/architecture.md)
- [Deterministic Verifiers](docs/verifiers.md)
- [Security Model](docs/security-model.md)
- [Benchmark Methodology](docs/benchmark.md)

## License

MIT — see [LICENSE](LICENSE).
