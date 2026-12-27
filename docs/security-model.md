# Security Model & Controls

False Positive Killer treats all SARIF documents, target repository source files, scanner messages, reviewer notes, and optional AI output as untrusted input.

## Mandatory Security Boundaries

1. **Input & Resource Caps:**
   - SARIF uploads capped at **10 MiB** (`MAX_SARIF_BYTES = 10 * 1024 * 1024`, HTTP `413` on API).
   - JSON nesting depth scanner runs before parsing and rejects nesting deeper than **64** levels (`MAX_JSON_DEPTH = 64`, HTTP `422` on API).
   - Strict Pydantic v2 validation on SARIF 2.1.0 documents and API schemas (`422` on malformed input).
2. **Path Traversal & Symlink Escape Prevention:**
   - All `artifactLocation.uri` values are normalized and validated via `resolve_workspace_path()` against an approved workspace root using `Path.resolve()`.
   - Null bytes (`\x00`), `..` segments, UNC/URL schemes, absolute host paths, and symlinks pointing outside the workspace root are rejected.
   - Public API restricts triage to pre-approved workspace keys rather than arbitrary server filesystem paths.
3. **Zero Host Execution of Untrusted Code:**
   - Target Python files are parsed solely with `ast.parse()`; they are never imported, `eval()`-ed, `exec()`-ed, or run via `pytest` on the host.
   - Any optional dynamic check helper (`run_docker_sandbox_check`) only invokes `docker run` with `--rm --network=none --read-only --cap-drop=ALL --security-opt=no-new-privileges --user 65534:65534 --memory=256m --cpus=0.5 --pids-limit=64`, `shell=False`, and a `15s` timeout. If Docker is unavailable, it never falls back to host execution and returns `needs_review`.
4. **Stored XSS, SQLi, and Secret-Leakage Prevention:**
   - HTML reports strictly escape all untrusted strings with `html.escape(..., quote=True)` and ship with `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline';">`.
   - Next.js UI forbids `dangerouslySetInnerHTML` (enforced via ESLint `react/no-danger: error`) and sets strict CSP, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy`.
   - Persistence uses SQLAlchemy parameterized queries exclusively.
   - Credential-shaped tokens (AWS keys, GitHub tokens, Bearer headers, DB credentials) are redacted in logs, context excerpts, and reports; API errors omit stack traces and host filesystem paths.
5. **AI Privacy & Non-Authority Guardrail:**
   - `FPK_AI_MODE` defaults to `disabled`.
   - `local` mode restricts endpoints strictly to loopback hosts (`localhost`, `127.0.0.1`, `::1`).
   - `external` mode refuses execution unless `FPK_ALLOW_EXTERNAL_AI=true` and `https://` are configured.
   - Untrusted excerpts are wrapped inside `<untrusted_data>` delimiters, and AI summaries can never alter `TriageStatus`.
6. **API Hardening:**
   - Per-IP sliding-window rate limiting (`60 req/60s` default -> HTTP `429` with `Retry-After`).
   - Explicit CORS allowlist (`FPK_CORS_ORIGINS`), never `*` with credentials.
