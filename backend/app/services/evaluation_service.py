"""Evaluation run persistence service."""

from __future__ import annotations

import uuid

from app.extensions import db
from app.models.conversation import EvaluationResult, EvaluationRun
from app.services.delivery_service import ServiceError


def save_evaluation_run(payload: dict) -> dict:
    run_id = payload.get("id") or str(uuid.uuid4())
    results_in = payload.get("results") or []
    total = int(payload.get("total_tasks", len(results_in)))
    passed = int(payload.get("successful_tasks", sum(1 for r in results_in if r.get("passed"))))
    violations_count = sum(1 for r in results_in if r.get("violations"))

    run = EvaluationRun(
        id=run_id,
        mode=str(payload.get("mode", "deterministic")),
        total_tasks=total,
        successful_tasks=passed,
        task_success_rate=round((passed / total) * 100, 2) if total else 0.0,
        constraint_violation_rate=round((violations_count / total) * 100, 2) if total else 0.0,
        metrics_json=payload.get("metrics") or {},
    )
    db.session.add(run)
    for r in results_in:
        db.session.add(
            EvaluationResult(
                run_id=run_id,
                intent_id=int(r.get("intent_id", 0)),
                intent_text=str(r.get("intent_text", "")),
                passed=bool(r.get("passed")),
                violations_json=list(r.get("violations") or []),
                tool_calls_count=int(r.get("tool_calls_count", 0)),
                latency_ms=float(r.get("latency_ms", 0.0)),
                details_json=r.get("details") or {},
            )
        )
    db.session.commit()
    return get_evaluation_run(run_id)


def list_evaluation_runs() -> list[dict]:
    runs = EvaluationRun.query.order_by(EvaluationRun.created_at.desc()).limit(20).all()
    return [
        {
            "id": r.id,
            "mode": r.mode,
            "total_tasks": r.total_tasks,
            "successful_tasks": r.successful_tasks,
            "task_success_rate": r.task_success_rate,
            "constraint_violation_rate": r.constraint_violation_rate,
            "metrics": r.metrics_json,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in runs
    ]


def get_evaluation_run(run_id: str) -> dict:
    run = db.session.get(EvaluationRun, run_id)
    if not run:
        raise ServiceError("Evaluation run not found.", code="NOT_FOUND", status_code=404)
    return {
        "id": run.id,
        "mode": run.mode,
        "total_tasks": run.total_tasks,
        "successful_tasks": run.successful_tasks,
        "task_success_rate": run.task_success_rate,
        "constraint_violation_rate": run.constraint_violation_rate,
        "metrics": run.metrics_json,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "results": [
            {
                "intent_id": res.intent_id,
                "intent_text": res.intent_text,
                "passed": res.passed,
                "violations": res.violations_json,
                "tool_calls_count": res.tool_calls_count,
                "latency_ms": res.latency_ms,
                "details": res.details_json,
            }
            for res in run.results
        ],
    }
