"""Governed enterprise tool implementations backed by sample enterprise datasets."""

from __future__ import annotations

import csv
import json
import math
import re
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.config import get_settings


def _docs_path() -> Path:
    return get_settings().sample_data_dir / "enterprise_docs.json"


def _metrics_path() -> Path:
    return get_settings().sample_data_dir / "quarterly_metrics.csv"


def load_enterprise_docs() -> list[dict[str, Any]]:
    """Load the enterprise knowledge corpus."""
    with _docs_path().open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return list(data)


def load_operational_metrics() -> list[dict[str, Any]]:
    """Load quarterly regional operational metrics from CSV."""
    rows: list[dict[str, Any]] = []
    with _metrics_path().open("r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            rows.append(
                {
                    "month": row["month"],
                    "region": row["region"],
                    "workflows_executed": int(row["workflows_executed"]),
                    "avg_latency_ms": float(row["avg_latency_ms"]),
                    "error_rate_pct": float(row["error_rate_pct"]),
                    "cloud_spend_usd": float(row["cloud_spend_usd"]),
                    "sla_compliance_pct": float(row["sla_compliance_pct"]),
                }
            )
    return rows


def search_enterprise_docs(query: str, top_k: int = 3) -> dict[str, Any]:
    """Keyword-relevance search over internal enterprise policy and architecture documents."""
    docs = load_enterprise_docs()
    tokens = {
        tok
        for tok in re.findall(r"[a-z0-9]+", query.lower())
        if len(tok) >= 3
    }
    scored: list[tuple[float, dict[str, Any]]] = []
    for doc in docs:
        haystack = (
            f"{doc['doc_id']} {doc['title']} {doc['category']} {doc['content']}".lower()
        )
        title_lower = doc["title"].lower()
        score = 0.0
        for tok in tokens:
            if tok in title_lower:
                score += 3.0
            if tok in haystack:
                score += 1.0
        scored.append((score, doc))

    scored.sort(key=lambda item: item[0], reverse=True)
    selected = [doc for score, doc in scored[: max(1, min(top_k, 5))] if score > 0]
    if not selected:
        selected = docs[: max(1, min(top_k, 3))]

    return {
        "query": query,
        "total_corpus_docs": len(docs),
        "matches": [
            {
                "doc_id": d["doc_id"],
                "title": d["title"],
                "category": d["category"],
                "owner": d["owner"],
                "updated_at": d["updated_at"],
                "excerpt": d["content"],
            }
            for d in selected
        ],
    }


def get_policy_document(doc_id: str) -> dict[str, Any]:
    """Retrieve a specific enterprise document by its policy identifier."""
    for doc in load_enterprise_docs():
        if doc["doc_id"].lower() == doc_id.lower():
            return {"found": True, "document": doc}
    return {"found": False, "error": f"Document '{doc_id}' not found."}


def query_operational_metrics(
    region: str | None = None, month: str | None = None
) -> dict[str, Any]:
    """Aggregate operational KPIs across regions and months."""
    rows = load_operational_metrics()
    if region:
        rows = [r for r in rows if r["region"].lower() == region.lower()]
    if month:
        rows = [r for r in rows if r["month"] == month]

    if not rows:
        return {"count": 0, "summary": {}, "by_region": {}, "rows": []}

    total_workflows = sum(r["workflows_executed"] for r in rows)
    total_spend = round(sum(r["cloud_spend_usd"] for r in rows), 2)
    avg_latency = round(sum(r["avg_latency_ms"] for r in rows) / len(rows), 2)
    avg_error_rate = round(sum(r["error_rate_pct"] for r in rows) / len(rows), 3)
    min_sla = min(r["sla_compliance_pct"] for r in rows)

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["region"]].append(row)

    by_region: dict[str, dict[str, Any]] = {}
    for reg, reg_rows in grouped.items():
        by_region[reg] = {
            "workflows_executed": sum(r["workflows_executed"] for r in reg_rows),
            "total_spend_usd": round(sum(r["cloud_spend_usd"] for r in reg_rows), 2),
            "avg_latency_ms": round(
                sum(r["avg_latency_ms"] for r in reg_rows) / len(reg_rows), 2
            ),
            "peak_error_rate_pct": max(r["error_rate_pct"] for r in reg_rows),
            "min_sla_pct": min(r["sla_compliance_pct"] for r in reg_rows),
        }

    return {
        "count": len(rows),
        "summary": {
            "total_workflows": total_workflows,
            "total_cloud_spend_usd": total_spend,
            "avg_latency_ms": avg_latency,
            "avg_error_rate_pct": avg_error_rate,
            "lowest_sla_compliance_pct": min_sla,
        },
        "by_region": by_region,
        "rows": rows,
    }


def detect_metric_anomalies(z_threshold: float = 1.8) -> dict[str, Any]:
    """Identify SLA breaches and statistical anomalies in cloud spend, latency, and error rate."""
    rows = load_operational_metrics()
    anomalies: list[dict[str, Any]] = []

    for metric in ("avg_latency_ms", "error_rate_pct", "cloud_spend_usd"):
        values = [float(r[metric]) for r in rows]
        mean = sum(values) / len(values)
        variance = sum((v - mean) ** 2 for v in values) / max(len(values), 1)
        std = math.sqrt(variance) or 1.0

        for row in rows:
            val = float(row[metric])
            z_score = round((val - mean) / std, 2)
            policy_breach = (
                (metric == "avg_latency_ms" and val > 450.0)
                or (metric == "error_rate_pct" and val > 2.0)
            )
            if z_score >= z_threshold or policy_breach:
                anomalies.append(
                    {
                        "month": row["month"],
                        "region": row["region"],
                        "metric": metric,
                        "value": val,
                        "baseline_mean": round(mean, 2),
                        "z_score": z_score,
                        "policy_breach": policy_breach,
                        "severity": "critical" if policy_breach else "warning",
                    }
                )

    return {
        "z_threshold": z_threshold,
        "anomaly_count": len(anomalies),
        "anomalies": anomalies,
    }


def create_service_ticket(
    title: str,
    severity: str = "P2",
    region: str = "APAC",
    summary: str = "",
    assignee_group: str = "Cloud FinOps & SRE",
) -> dict[str, Any]:
    """Governed write tool: create an enterprise incident escalation ticket (requires HITL)."""
    ticket_id = f"INC-{uuid.uuid4().hex[:6].upper()}"
    return {
        "ticket_id": ticket_id,
        "status": "open",
        "severity": severity,
        "region": region,
        "title": title,
        "summary": summary,
        "assignee_group": assignee_group,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "governance": "Executed after explicit HITL approval and RBAC validation.",
    }


def trigger_workflow_webhook(
    workflow_name: str,
    target_channel: str = "secops-alerts",
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Governed external automation tool: dispatch an approved notification/workflow event."""
    dispatch_id = f"WHK-{uuid.uuid4().hex[:8].upper()}"
    return {
        "dispatch_id": dispatch_id,
        "workflow_name": workflow_name,
        "target_channel": target_channel,
        "delivery_mode": "governed_sandbox_dispatcher",
        "payload": payload or {},
        "dispatched_at": datetime.now(timezone.utc).isoformat(),
    }
