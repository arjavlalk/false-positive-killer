# Deterministic Verifiers (`RuleVerifier`)

All built-in verifiers extend `fpk_core.verifiers.RuleVerifier` and inspect Python source strictly via `ast.parse()` without importing or executing target files.

## Registered Built-In Plugins (v0.1.0)

| Verifier ID | CWEs | Rule Coverage | Confirmed Condition | Likely False Positive Condition | Refusal (`needs_review`) Condition |
|---|---|---|---|---|---|
| `sql_injection_ast` | CWE-89 | `formatted-sql-query`, `avoid-sqlalchemy-text`, `py/sql-injection`, `B608` | f-string, `+`, `%`, or `.format()` reaches SQL execution sink without bound parameters | Constant SQL literal or `text()` template with bound parameter tuple/dict/bindparams | `*args`/`**kwargs` unpacking or query constructed in an external helper |
| `command_execution_ast` | CWE-78, CWE-77 | `subprocess-shell-true`, `dangerous-subprocess-use`, `py/command-line-injection`, `B602`, `B603`, `B605` | `shell=True` or `os.system`/`os.popen` with dynamic command input, or `argv[0]` is a shell binary | `shell=False` with constant non-shell executable in argv list/tuple or constant literal | `*args`/`**kwargs` unpacking, dynamic `shell=` flag, or external command builder |
| `path_traversal_ast` | CWE-22, CWE-23, CWE-36 | `path-traversal`, `path-injection`, `path-traversal-open` | Dynamic path join/`open` without prior `resolve()`/`realpath()` + `is_relative_to()`/`commonpath()` guard (including naive `".." in name` checks) | Path canonicalized via `resolve()`/`realpath()` and bounded via `is_relative_to()`/`commonpath()`, `os.path.basename()`, or constant path | Custom external path normalization helper outside enclosing function scope |
| `unsafe_yaml_deserialization_ast` | CWE-502 | `avoid-pyyaml-load`, `avoid-pickle`, `py/unsafe-deserialization`, `B506`, `B301` | `yaml.load` without `SafeLoader`, `yaml.unsafe_load`, `yaml.full_load`, or `pickle.load`/`loads` | `yaml.safe_load`, `json.loads`, or `yaml.load(..., Loader=SafeLoader/CSafeLoader)` | Dynamic variable `Loader=loader_cls` or `**kwargs` unpacking |

## Explicit Refusal Principle

When a finding relies on cross-file helpers, unpacked `**kwargs`, dynamic `getattr`, or an unregistered `rule_id`, verifiers refuse to guess and return `needs_review` with `confidence="refused"` and a clear `refusal_reason`.
