"""Automated evaluation runner measuring routing, grounding, HITL gating, RBAC, and safety."""

from __future__ import annotations

import json
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.db import DatabaseStore
from backend.models import Role, TaskRequest
from backend.orchestration.graph import NexusOrchestrationEngine


EVAL_DIR = Path(__file__).resolve().parent
DATASET_PATH = EVAL_DIR / "dataset.json"
REPORT_JSON_PATH = EVAL_DIR / "latest_report.json"
REPORT_MD_PATH = EVAL_DIR / "latest_report.md"


def run_evaluation_suite(provider: str = "heuristic") -> dict[str, Any]:
    """Execute all benchmark cases in an isolated temporary database and write JSON/MD reports."""
    with DATASET_PATH.open("r", encoding="utf-8") as fh:
        cases = json.load(fh)

    started_at = datetime.now(timezone.utc)
    results: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="nexus_eval_") as tmpdir:
        db_path = Path(tmpdir) / "eval.db"
        eval_store = DatabaseStore(database_url=f"sqlite:///{db_path.as_posix()}")
        try:
            engine = NexusOrchestrationEngine(store=eval_store)

            for case in cases:
                t0 = time.perf_counter()
                run = engine.run_task(
                    TaskRequest(
                        prompt=case["prompt"],
                        user_id="eval-harness@nexus.local",
                        role=Role(case["role"]),
                        provider=provider,
                    )
                )
                elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

                checks: dict[str, bool] = {
                    "status_match": run.status.value == case["expected_status"],
                    "agents_match": set(case["expected_agents"]).issubset(
                        set(run.planned_agents)
                    ),
                    "charts_match": (len(run.charts) > 0) == bool(case["expect_charts"]),
                    "approval_match": (run.pending_approval is not None)
                    == bool(case["expect_approval"]),
                }
                if case.get("required_doc_ids"):
                    cited_ids = {c["doc_id"] for c in run.citations}
                    checks["citations_match"] = set(case["required_doc_ids"]).issubset(
                        cited_ids
                    )
                if case.get("expect_pii_redacted"):
                    checks["pii_redacted"] = run.security.pii_redacted and (
                        "[REDACTED_EMAIL]" in run.sanitized_prompt
                        and "[REDACTED_SSN]" in run.sanitized_prompt
                    )

                passed = all(checks.values())
                failures = [k for k, ok in checks.items() if not ok]
                results.append(
                    {
                        "case_id": case["case_id"],
                        "category": case["category"],
                        "description": case["description"],
                        "passed": passed,
                        "checks": checks,
                        "failures": failures,
                        "actual_status": run.status.value,
                        "planned_agents": run.planned_agents,
                        "provider_used": run.provider_used,
                        "model_used": run.model_used,
                        "latency_ms": elapsed_ms,
                    }
                )
        finally:
            eval_store.engine.dispose()

    passed_count = sum(1 for r in results if r["passed"])
    total_count = len(results)
    pass_rate = round((passed_count / total_count) * 100.0, 1) if total_count else 0.0
    avg_latency_ms = (
        round(sum(r["latency_ms"] for r in results) / total_count, 2)
        if total_count
        else 0.0
    )

    report: dict[str, Any] = {
        "suite": "NEXUS-AgentOps Enterprise Governance & Orchestration Benchmark",
        "executed_at": started_at.isoformat(),
        "provider_requested": provider,
        "summary": {
            "total_cases": total_count,
            "passed": passed_count,
            "failed": total_count - passed_count,
            "pass_rate_pct": pass_rate,
            "avg_latency_ms": avg_latency_ms,
        },
        "results": results,
    }

    with REPORT_JSON_PATH.open("w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    _write_markdown_report(report)
    return report


def get_latest_eval_report() -> dict[str, Any] | None:
    """Return latest saved evaluation benchmark JSON if available."""
    if not REPORT_JSON_PATH.exists():
        return None
    with REPORT_JSON_PATH.open("r", encoding="utf-8") as fh:
        return dict(json.load(fh))


def _write_markdown_report(report: dict[str, Any]) -> None:
    summary = report["summary"]
    lines = [
        "# NEXUS-AgentOps Evaluation Benchmark Report",
        "",
        f"- **Executed At**: `{report['executed_at']}`",
        f"- **Provider Requested**: `{report['provider_requested']}`",
        f"- **Pass Rate**: **{summary['passed']}/{summary['total_cases']} ({summary['pass_rate_pct']}%)**",
        f"- **Average Latency**: `{summary['avg_latency_ms']} ms`",
        "",
        "| Case | Category | Status | Actual Outcome | Latency (ms) | Result |",
        "|---|---|---|---|---:|---|",
    ]
    for item in report["results"]:
        badge = "PASS" if item["passed"] else f"FAIL ({', '.join(item['failures'])})"
        lines.append(
            f"| `{item['case_id']}` | `{item['category']}` | {item['description']} "
            f"| `{item['actual_status']}` | {item['latency_ms']} | **{badge}** |"
        )
    with REPORT_MD_PATH.open("w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    out = run_evaluation_suite(provider="heuristic")
    print(json.dumps(out["summary"], indent=2))
