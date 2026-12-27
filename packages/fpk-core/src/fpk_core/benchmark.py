"""Benchmark runner computing real precision, recall, and refusal metrics on paired fixtures."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from fpk_core.engine import TriageEngine
from fpk_core.models import (
    FPK_VERSION,
    BenchmarkCase,
    BenchmarkCaseResult,
    BenchmarkMetrics,
    BenchmarkReport,
    TriageStatus,
)
from fpk_core.security import sha256_bytes


class _BenchmarkManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cases: list[BenchmarkCase]


def run_benchmark(benchmark_dir: Path, engine: TriageEngine | None = None) -> BenchmarkReport:
    """Execute deterministic verifiers over paired vulnerable/patched/ambiguous SARIF fixtures."""
    manifest_path = benchmark_dir / "manifest.json"
    manifest_bytes = manifest_path.read_bytes()
    manifest_sha = sha256_bytes(manifest_bytes)
    manifest = _BenchmarkManifest.model_validate(json.loads(manifest_bytes.decode("utf-8")))

    active_engine = engine if engine is not None else TriageEngine()
    sarif_cache: dict[str, dict[tuple[str, str, int], tuple[TriageStatus, str, str]]] = {}

    case_results: list[BenchmarkCaseResult] = []
    tp = tn = fp = fn = expected_refusals = unexpected_refusals = 0

    for case in manifest.cases:
        if case.sarif_file not in sarif_cache:
            sarif_path = benchmark_dir / case.sarif_file
            report = active_engine.triage_sarif(
                sarif_payload=sarif_path.read_bytes(),
                workspace_root=benchmark_dir,
                sarif_filename=case.sarif_file,
                command="fpk verify-benchmark",
                workspace_label="examples/benchmarks",
            )
            mapping: dict[tuple[str, str, int], tuple[TriageStatus, str, str]] = {}
            for item in report.results:
                key = (item.finding.rule_id, item.finding.uri, item.finding.start_line)
                mapping[key] = (
                    item.outcome.status,
                    item.outcome.verifier_id,
                    item.outcome.rationale,
                )
            sarif_cache[case.sarif_file] = mapping

        lookup_key = (case.rule_id, case.file_uri, case.line)
        observed = sarif_cache[case.sarif_file].get(lookup_key)
        if observed is None:
            actual_status = TriageStatus.NOT_REPRODUCIBLE
            verifier_id = "missing_case"
            rationale = f"Case {lookup_key} not found in {case.sarif_file}"
        else:
            actual_status, verifier_id, rationale = observed

        expected = TriageStatus(case.expected_status.value)
        passed = actual_status == expected

        classification: Literal[
            "TP", "TN", "FP", "FN", "REFUSAL_EXPECTED", "REFUSAL_UNEXPECTED", "MISMATCH"
        ]
        if expected == TriageStatus.CONFIRMED:
            if actual_status == TriageStatus.CONFIRMED:
                tp += 1
                classification = "TP"
            elif actual_status == TriageStatus.LIKELY_FALSE_POSITIVE:
                fn += 1
                classification = "FN"
            elif actual_status == TriageStatus.NEEDS_REVIEW:
                unexpected_refusals += 1
                classification = "REFUSAL_UNEXPECTED"
            else:
                classification = "MISMATCH"
        elif expected == TriageStatus.LIKELY_FALSE_POSITIVE:
            if actual_status == TriageStatus.LIKELY_FALSE_POSITIVE:
                tn += 1
                classification = "TN"
            elif actual_status == TriageStatus.CONFIRMED:
                fp += 1
                classification = "FP"
            elif actual_status == TriageStatus.NEEDS_REVIEW:
                unexpected_refusals += 1
                classification = "REFUSAL_UNEXPECTED"
            else:
                classification = "MISMATCH"
        else:
            # Expected refusal / ambiguous case
            if actual_status == TriageStatus.NEEDS_REVIEW:
                expected_refusals += 1
                classification = "REFUSAL_EXPECTED"
            elif actual_status == TriageStatus.CONFIRMED:
                fp += 1
                classification = "FP"
            else:
                classification = "MISMATCH"

        case_results.append(
            BenchmarkCaseResult(
                case_id=case.case_id,
                title=case.title,
                category=case.category,
                tool=case.tool,
                rule_id=case.rule_id,
                file_uri=case.file_uri,
                line=case.line,
                expected_status=expected,
                actual_status=actual_status,
                verifier_id=verifier_id,
                passed=passed,
                classification=classification,
                rationale=rationale,
            )
        )

    total = len(case_results)
    passed_cases = sum(1 for c in case_results if c.passed)
    precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else None
    recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else None
    total_refusals = expected_refusals + unexpected_refusals
    refusal_rate = round(total_refusals / total, 4) if total > 0 else 0.0

    return BenchmarkReport(
        fpk_version=FPK_VERSION,
        manifest_sha256=manifest_sha,
        metrics=BenchmarkMetrics(
            total_cases=total,
            passed_cases=passed_cases,
            true_positives=tp,
            true_negatives=tn,
            false_positives=fp,
            false_negatives=fn,
            expected_refusals_caught=expected_refusals,
            unexpected_refusals=unexpected_refusals,
            precision=precision,
            recall=recall,
            refusal_rate=refusal_rate,
        ),
        cases=case_results,
    )
