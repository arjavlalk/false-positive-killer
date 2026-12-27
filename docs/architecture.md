# Architecture

## Monorepo Layout

```text
false-positive-killer/
├── packages/
│   ├── fpk-core/      # Standalone SARIF 2.1.0 parser, AST verifiers, security controls, exporters
│   └── fpk-cli/       # Offline-capable Typer CLI (`fpk`) sharing fpk-core
├── apps/
│   ├── api/           # FastAPI REST API + SQLAlchemy + Alembic persistence
│   └── web/           # Next.js 15 + TypeScript + Tailwind CSS Triage Studio UI
├── examples/
│   └── benchmarks/    # Curated Semgrep & CodeQL SARIFs + paired vulnerable/patched/ambiguous fixtures
├── docs/              # Architecture, verifiers, security model, and benchmark methodology
├── tests/             # Unit, integration, CLI, and adversarial security tests
└── .github/workflows/ # SHA-pinned Python CI, Frontend CI, and Security Scan pipelines
```

## Design Boundaries

1. **`fpk-core` Independence:** `fpk-core` depends only on `pydantic` and Python's standard library (`ast`, `pathlib`, `html`, `http.client`). It has zero coupling to FastAPI, SQLAlchemy, Alembic, Typer, or Next.js.
2. **Deterministic Authority:** Only `RuleVerifier` plugins (pure AST/dataflow) and human reviewers (`HumanDecision`) can assign or modify `TriageStatus`. Optional AI summarization (`FPK_AI_MODE`) defaults to `disabled` and cannot mutate status.
3. **Evidence Chain:** Every finding maintains a 4-column audit chain:
   - Original scanner output (`NormalizedFinding`)
   - Deterministic verifier evidence (`EvidenceRecord` + `SourceContext`)
   - Automated triage (`VerificationOutcome`)
   - Human reviewer decision (`HumanDecision`)
4. **Reproducibility:** Every run records `fpk_version`, scanner name/version, invocation command, SARIF SHA-256, per-file inspected SHA-256 digests, verifier versions, AI mode, and UTC execution timestamp.
