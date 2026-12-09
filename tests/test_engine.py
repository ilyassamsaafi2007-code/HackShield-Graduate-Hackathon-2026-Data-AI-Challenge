import json
from pathlib import Path
from jsonschema import validate
from vericlaim.engine import (load_reference_data, analyze_claim, validate_claim,
                              run_all_cases, ROOT)

SCHEMA = json.loads((ROOT / "contracts/evidence-store.schema.json").read_text(encoding="utf-8"))
EXPECTED = {x["claim_id"]: x for x in json.loads((ROOT / "data/synthetic-dataset/expected-results.json").read_text(encoding="utf-8"))}


def get_results():
    return {r["claim_id"]: r for r in run_all_cases()}


def test_all_four_expected_routes():
    results = get_results()
    for claim_id, expected in EXPECTED.items():
        assert results[claim_id]["decision"] == expected["coverage_decision"]
        assert results[claim_id]["route"] == expected["route"]
        assert results[claim_id]["fraud_risk"] == expected["fraud_risk"]


def test_case_001_deductible_and_citations():
    r = get_results()["CLM-SYN-001"]
    assert r["eligible_amount_eur"] == 1550.0
    assert "C-01" in r["citations"] and "C-05" in r["citations"]


def test_case_002_missing_estimate_goes_to_human():
    r = get_results()["CLM-SYN-002"]
    assert r["needs_human_review"] is True
    assert "C-03" in r["citations"]


def test_case_003_flags_contradictions_without_accusation():
    r = get_results()["CLM-SYN-003"]
    assert r["fraud_risk"] == "high"
    assert r["route"] == "fraud_review"
    assert "C-04" in r["citations"]
    assert "not proof" in r["explanation"]


def test_case_004_exclusion_clause():
    r = get_results()["CLM-SYN-004"]
    assert r["decision"] == "not_covered"
    assert "C-02" in r["citations"]


def test_invalid_date_is_rejected():
    assert any("YYYY-MM-DD" in e for e in validate_claim({"claim_id": "X", "incident": {"date": "bad-date"}}))


def test_evidence_store_matches_official_schema():
    for result in get_results().values():
        validate(instance=result["evidence_store"], schema=SCHEMA)


def test_citations_resolve_to_evidence_store():
    for result in get_results().values():
        ids = {e["evidence_id"] for e in result["evidence_store"]["evidences"]}
        clauses = {e["attributes"].get("clause_id") for e in result["evidence_store"]["evidences"] if e["source_type"] == "contract"}
        assert set(result["citations"]).issubset(ids | clauses)


def test_unsupported_attachment_goes_to_human_review(tmp_path):
    (tmp_path / "bad.exe").write_bytes(b"not a supported file")
    claims, policies, contract = load_reference_data()
    claim = {"claim_id": "CUSTOM-1", "incident": {"date": "2026-11-18", "type": "collision"},
             "estimated_amount_eur": 1000, "attachments": ["bad.exe"]}
    result = analyze_claim(claim, policies["POL-SYN-AUTO-001"], contract, tmp_path)
    assert result["route"] == "human_review"
    assert any("Unsupported attachment" in issue for issue in result["evidence_store"]["consistency"]["issues"])


def test_path_traversal_is_rejected(tmp_path):
    claims, policies, contract = load_reference_data()
    claim = {"claim_id": "CUSTOM-2", "incident": {"date": "2026-11-18", "type": "collision"},
             "estimated_amount_eur": 1000, "attachments": ["../outside.txt"]}
    result = analyze_claim(claim, policies["POL-SYN-AUTO-001"], contract, tmp_path)
    assert any("Unsafe attachment path" in issue for issue in result["evidence_store"]["consistency"]["issues"])


def test_missing_policy_returns_safe_invalid_result():
    claims, _, contract = load_reference_data()
    result = analyze_claim(claims[0], None, contract)
    assert result["status"] == "invalid_input"
    assert result["needs_human_review"] is True


def test_contract_retrieval_returns_auditable_clause_ids():
    from vericlaim.rag import retrieve_clauses, validate_citation
    _, _, contract = load_reference_data()
    found = retrieve_clauses(contract, "collision coverage policy effective dates", top_k=3)
    assert found
    assert all("matched_terms" in item and "retrieval_score" in item for item in found)
    r = get_results()["CLM-SYN-001"]
    evidence_ids = [e["evidence_id"] for e in r["evidence_store"]["evidences"]]
    assert validate_citation("C-01", contract, evidence_ids)


def test_vision_fails_safe_when_no_weights_are_installed(tmp_path):
    from vericlaim.vision import detect_vehicle_damage
    result = detect_vehicle_damage(tmp_path / "missing.jpg", tmp_path / "missing.pt")
    assert result["available"] is False
    assert result["status"] == "model_not_installed"


def test_ml_training_rejects_tiny_template(tmp_path):
    from vericlaim.fraud_ml import train_fraud_model
    import pytest
    template = ROOT / "data/synthetic-dataset/fraud-training-template.csv"
    with pytest.raises(ValueError, match="at least 2 rows per class"):
        train_fraud_model(template, tmp_path / "model.joblib")


def test_results_expose_explicit_review_state():
    result = get_results()["CLM-SYN-002"]
    assert "needs_human_review" in result["error_states"]
    assert result["vision"]["model_available"] is False


def test_decision_includes_letter_and_evidence_audit():
    result = get_results()["CLM-SYN-001"]
    assert result["draft_letter"]["subject"].startswith("Votre dossier")
    assert "brouillon automatisé" in result["draft_letter"]["body"]
    assert result["consistency_audit"]["citation_integrity"] == "passed"


def test_blind_arbitrator_uses_evidence_store_not_raw_attachments():
    from vericlaim.arbitrator import arbitrate_evidence
    claims, policies, contract = load_reference_data()
    result = analyze_claim(claims[0], policies[claims[0]["policy_id"]], contract)
    decision = arbitrate_evidence(result["evidence_store"], policies[claims[0]["policy_id"]])
    assert decision["decision"] == "covered"
    assert "raw attachments not provided" in decision["input_boundary"]
    assert "attachments" not in decision


def test_invalid_claim_exposes_official_error_state():
    claims, policies, contract = load_reference_data()
    result = analyze_claim({"claim_id": "BAD"}, policies["POL-SYN-AUTO-001"], contract)
    assert result["status"] == "invalid_input"
    assert "invalid_input" in result["error_states"]
    assert "needs_human_review" in result["error_states"]
