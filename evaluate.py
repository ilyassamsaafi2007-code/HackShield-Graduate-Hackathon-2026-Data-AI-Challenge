"""Evaluate only against the repository's four visible synthetic development cases."""
import json
import time
from pathlib import Path
from vericlaim.engine import run_all_cases, ROOT

expected = {x["claim_id"]: x for x in json.loads((ROOT / "data/synthetic-dataset/expected-results.json").read_text(encoding="utf-8"))}
start = time.perf_counter()
actual = run_all_cases()
elapsed = time.perf_counter() - start
n = len(actual)
decision_ok = sum(r.get("decision") == expected[r["claim_id"]]["coverage_decision"] for r in actual)
route_ok = sum(r.get("route") == expected[r["claim_id"]]["route"] for r in actual)
fraud_ok = sum(r.get("fraud_risk") == expected[r["claim_id"]]["fraud_risk"] for r in actual)
metrics = {
    "dataset": "repository synthetic development set",
    "n_cases": n,
    "decision_accuracy": round(decision_ok / n, 4) if n else None,
    "route_accuracy": round(route_ok / n, 4) if n else None,
    "fraud_risk_label_accuracy": round(fraud_ok / n, 4) if n else None,
    "human_or_fraud_review_cases": sum(r.get("needs_human_review", False) for r in actual),
    "human_or_fraud_review_rate": round(sum(r.get("needs_human_review", False) for r in actual) / n, 4) if n else None,
    "total_processing_seconds": round(elapsed, 6),
    "mean_processing_seconds_per_case": round(elapsed / n, 6) if n else None,
    "warning": "Tiny, visible synthetic development set; results are not a generalization estimate and not an independent benchmark."
}
(ROOT / "results" / "evaluation-metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(metrics, ensure_ascii=False, indent=2))
