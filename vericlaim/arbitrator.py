"""Blind, deterministic arbitrator: consumes EvidenceStore, never raw attachments."""
from __future__ import annotations
from datetime import date


def arbitrate_evidence(evidence_store: dict, policy_summary: dict) -> dict:
    evidences = evidence_store.get("evidences", [])
    by_type = {}
    for evidence in evidences:
        by_type.setdefault(evidence.get("source_type"), []).append(evidence)
    form_evidence = by_type.get("form", [])
    incident = next((e.get("attributes", {}) for e in form_evidence if "incident_date" in e.get("attributes", {})), {})
    incident_date = incident.get("incident_date")
    incident_type = incident.get("incident_type", "unknown")
    estimate = next((e.get("attributes", {}).get("amount_eur") for e in by_type.get("pdf", [])
                     if e.get("attributes", {}).get("amount_eur") is not None), None)
    has_image = bool(by_type.get("image"))
    fraud_score = float(evidence_store.get("fraud", {}).get("score", 0.0))
    issues = list(evidence_store.get("consistency", {}).get("issues", []))
    reasons = []
    try:
        active = date.fromisoformat(policy_summary["effective_from"]) <= date.fromisoformat(incident_date) <= date.fromisoformat(policy_summary["effective_to"])
    except (KeyError, TypeError, ValueError):
        active = False
        issues.append("Policy or incident date unavailable to evidence-only arbitrator.")
    coverages = set(policy_summary.get("coverage", []))
    if not active:
        decision, route = "not_covered", "automatic"
        reasons.append("Incident date is outside the policy effective period.")
    elif incident_type == "mechanical_failure" and "collision_damage" not in coverages:
        decision, route = "not_covered", "automatic"
        reasons.append("Mechanical failure is not included in collision damage coverage.")
    elif fraud_score >= 0.70:
        decision, route = "undetermined", "fraud_review"
        reasons.append("High explainable fraud-risk indicator requires specialist review.")
    elif estimate is None or not has_image or issues:
        decision, route = "undetermined", "human_review"
        reasons.append("Required evidence is missing or inconsistent.")
    elif incident_type == "collision" and "collision_damage" in coverages:
        decision, route = "covered", "automatic"
        reasons.append("Collision coverage and policy dates are consistent with the evidence packet.")
    else:
        decision, route = "undetermined", "human_review"
        reasons.append("Evidence does not support a safe automatic conclusion.")
    deductible = float(policy_summary.get("deductible_eur", 0))
    eligible = max(0.0, float(estimate) - deductible) if decision == "covered" and estimate is not None else None
    return {"decision": decision, "route": route, "eligible_amount_eur": round(eligible, 2) if eligible is not None else None,
            "reasons": reasons, "input_boundary": "EvidenceStore + policy summary only; raw attachments not provided",
            "needs_human_review": route != "automatic"}
