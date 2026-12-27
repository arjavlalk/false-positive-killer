# Benchmark Methodology & Measured Results

## Paired Ground-Truth Dataset

`examples/benchmarks/` contains **20** curated Python analysis cases across **4** vulnerability categories and **2** real SARIF 2.1.0 dialects (`semgrep_demo.sarif` and `codeql_demo.sarif`), defined in `examples/benchmarks/manifest.json`:

- **8 True Vulnerable Cases (`confirmed`):**
  - `sqli-vuln-fstring` — f-string SQL query in `sqlite3.Cursor.execute`
  - `sqli-vuln-sqlalchemy-concat` — concatenated SQL in `sqlalchemy.text()`
  - `cmd-vuln-shell-true` — dynamic f-string passed to `subprocess.run(..., shell=True)`
  - `cmd-vuln-os-system` — concatenated command passed to `os.system()`
  - `path-vuln-unguarded` — unguarded `os.path.join` inside `open()`
  - `path-vuln-naive-dotdot` — incomplete `".." in filename` guard without `resolve()` + containment
  - `yaml-vuln-default-load` — `yaml.load()` without `SafeLoader`
  - `yaml-vuln-pickle` — `pickle.loads()` deserialization
- **8 Paired Safe Patches (`likely_false_positive`):**
  - `sqli-safe-parameterized` — static `?` placeholder with tuple parameter
  - `sqli-safe-bindparams` — static `sqlalchemy.text()` with named parameter mapping
  - `cmd-safe-argv-list` — `subprocess.run(["git", ...], shell=False)`
  - `cmd-safe-constant-list` — `subprocess.check_output(["uname", "-a"])`
  - `path-safe-resolved-guard` — `Path.resolve()` + `is_relative_to()` check before `read_text()`
  - `path-safe-basename` — `os.path.basename()` stripping directory traversal
  - `yaml-safe-load` — `yaml.safe_load()`
  - `yaml-safe-loader-kw` — `yaml.load(..., Loader=yaml.SafeLoader)`
- **4 Ambiguous / Refusal Cases (`needs_review`):**
  - `sqli-ambiguous-helper` — SQL constructed in an external helper function
  - `cmd-ambiguous-kwargs` — `subprocess.run(cmd_args, **extra_opts)`
  - `path-ambiguous-helper` — path built via custom `custom_normalize()` helper
  - `yaml-ambiguous-dynamic-loader` — `yaml.load(..., Loader=loader_cls)`

## Observed Results (`fpk verify-benchmark`)

Executed deterministically against `examples/benchmarks/manifest.json`:

| Metric | Observed Value |
|---|---|
| Total Cases | 20 |
| Passed Cases | 20 / 20 |
| True Positives (TP) | 8 |
| True Negatives (TN) | 8 |
| False Positives (FP) | 0 |
| False Negatives (FN) | 0 |
| Expected Refusals Caught | 4 |
| Unexpected Refusals | 0 |
| Precision (`TP / (TP + FP)`) | 1.0000 |
| Recall (`TP / (TP + FN)`) | 1.0000 |
| Refusal Rate | 0.2000 (20%) |

> **Scope Caveat:** These metrics measure performance strictly on the 20 curated paired Python benchmark cases above. Real-world repositories with interprocedural frameworks, dynamic metaprogramming, or non-Python targets will yield higher `needs_review` refusal rates and always require human review before suppression.
