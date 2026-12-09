"""VeriClaim deterministic, evidence-first claim analysis prototype.

Important: fraud_score is a rule-based review indicator, not a probability or
proof of fraud. Image inspection checks file integrity/quality only; it does
not classify damage without a trained computer-vision model.
"""
from __future__ import annotations
import json
import re
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from typing import Any
from vericlaim.rag import retrieve_clauses
from vericlaim.vision import detect_vehicle_damage
from vericlaim.fraud_ml import predict_fraud
from vericlaim.arbitrator import arbitrate_evidence

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CLAIMS_FILE = DATA / "synthetic-dataset" / "claims.json"
POLICIES_FILE = DATA / "synthetic-dataset" / "policies.json"
CONTRACT_FILE = DATA / "synthetic-dataset" / "contracts" / "auto-policy-synthetic.md"
SUPPORTED_IMAGES = {".svg", ".png", ".jpg", ".jpeg", ".webp"}
SUPPORTED_DOCS = {".txt", ".pdf"}


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_reference_data():
    claims = load_json(CLAIMS_FILE)
    policies = {p["policy_id"]: p for p in load_json(POLICIES_FILE)}
    return claims, policies, CONTRACT_FILE.read_text(encoding="utf-8")


def extract_amount(text: str):
    patterns = [
        r"Montant total TTC\s*:\s*([0-9]+(?:[.,][0-9]+)?)\s*EUR",
        r"(?:total|amount)[^\d]{0,30}([0-9]+(?:[.,][0-9]+)?)\s*(?:EUR|€)",
    ]
    for pattern in patterns:
        m = re.search(pattern, text, re.I)
        if m:
            return float(m.group(1).replace(",", "."))
    return None


def extract_estimate_date(text: str):
    m = re.search(r"(?:Date du devis|Quote date)\s*:\s*(\d{4}-\d{2}-\d{2})", text, re.I)
    if not m:
        return None
    try:
        return date.fromisoformat(m.group(1)).isoformat()
    except ValueError:
        return None


def read_attachment(path: Path):
    suffix = path.suffix.lower()
    if suffix == ".txt":
        return path.read_text(encoding="utf-8"), "text"
    if suffix == ".pdf":
        try:
            import fitz
            with fitz.open(path) as doc:
                text = "\n".join(page.get_text() for page in doc)
                if text.strip():
                    return text, "pdf_text"
                # Optional OCR fallback for scanned PDFs; requires Tesseract binary.
                try:
                    import pytesseract
                    from PIL import Image
                    import io
                    pages = []
                    for page in doc:
                        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                        image = Image.open(io.BytesIO(pix.tobytes("png")))
                        pages.append(pytesseract.image_to_string(image))
                    ocr_text = "\n".join(pages)
                    if ocr_text.strip():
                        return ocr_text, "pdf_ocr"
                except Exception:
                    pass
                return "", "pdf_empty_or_ocr_unavailable"
        except Exception as exc:
            raise ValueError(f"PDF extraction failed: {exc}") from exc
    raise ValueError(f"Unsupported document type: {suffix}")


def inspect_image(path: Path):
    """Inspect image integrity and dimensions, not semantic damage content."""
    if path.suffix.lower() == ".svg":
        try:
            root = ET.parse(path).getroot()
            ns = {"svg": "http://www.w3.org/2000/svg"}
            title = root.find(".//svg:title", ns)
            desc = root.find(".//svg:desc", ns)
            text = " ".join(x for x in [title.text if title is not None else "", desc.text if desc is not None else ""] if x)
            return {"valid": True, "format": "SVG", "width": None, "height": None,
                    "description": text, "analysis_method": "svg_metadata_only", "confidence": 0.75 if text else 0.0}
        except Exception as exc:
            return {"valid": False, "error": f"SVG parsing failed: {exc}", "analysis_method": "failed", "confidence": 0.0}
    try:
        from PIL import Image, ImageStat
        with Image.open(path) as img:
            img.verify()
        with Image.open(path) as img:
            width, height = img.size
            fmt = img.format or path.suffix[1:].upper()
            if width < 64 or height < 64:
                return {"valid": True, "format": fmt, "width": width, "height": height,
                        "low_quality": True, "error": "Image resolution is below 64x64 pixels.",
                        "analysis_method": "file_quality_check", "confidence": 0.0}
            gray = img.convert("L").resize((64, 64))
            variance = ImageStat.Stat(gray).var[0]
            return {"valid": True, "format": fmt, "width": width, "height": height,
                    "brightness_variance": round(variance, 2), "low_quality": variance < 3,
                    "analysis_method": "file_integrity_and_quality_check", "confidence": 0.8}
    except Exception as exc:
        return {"valid": False, "error": f"Image cannot be decoded: {exc}", "analysis_method": "failed", "confidence": 0.0}


def validate_claim(claim: dict[str, Any]):
    errors = []
    if not isinstance(claim, dict):
        return ["Claim must be a JSON object."]
    if not str(claim.get("claim_id", "")).strip():
        errors.append("Missing claim_id.")
    incident = claim.get("incident")
    if not isinstance(incident, dict):
        errors.append("incident must be an object.")
        incident = {}
    raw_date = incident.get("date")
    if not raw_date:
        errors.append("Missing incident.date.")
    else:
        try:
            date.fromisoformat(str(raw_date))
        except ValueError:
            errors.append("incident.date must use YYYY-MM-DD.")
    amount = claim.get("estimated_amount_eur")
    if amount is not None:
        try:
            if float(amount) < 0:
                errors.append("estimated_amount_eur cannot be negative.")
        except (TypeError, ValueError):
            errors.append("estimated_amount_eur must be numeric.")
    if not isinstance(claim.get("attachments", []), list):
        errors.append("attachments must be a list.")
    return errors


def clause_text(contract: str, clause_id: str):
    pattern = rf"(## Clause {re.escape(clause_id)}[^\n]*\n)(.*?)(?=\n## Clause |\Z)"
    m = re.search(pattern, contract, re.S)
    return (m.group(1).strip() + "\n" + m.group(2).strip()) if m else None


def _invalid_result(claim, errors):
    return {"claim_id": claim.get("claim_id", "UNKNOWN") if isinstance(claim, dict) else "UNKNOWN",
            "status": "invalid_input", "errors": errors, "decision": "undetermined",
            "route": "human_review", "fraud_score": None, "fraud_risk": "unknown",
            "fraud_signals": [], "needs_human_review": True, "citations": [],
            "error_states": ["invalid_input", "needs_human_review"],
            "evidence_store": {"claim_id": "UNKNOWN", "domain": "auto", "evidences": [],
                               "fraud": {"score": 0.0, "signals": []},
                               "consistency": {"status": "ambiguous", "issues": errors}}}


def analyze_claim(claim: dict, policy: dict, contract: str, base_dir: Path | None = None):
    errors = validate_claim(claim)
    if errors:
        return _invalid_result(claim, errors)
    if not isinstance(policy, dict) or not policy.get("policy_id"):
        return _invalid_result(claim, ["Policy is missing or invalid."])
    try:
        policy_start = date.fromisoformat(policy["effective_from"])
        policy_end = date.fromisoformat(policy["effective_to"])
    except (KeyError, ValueError, TypeError):
        return _invalid_result(claim, ["Policy effective dates are missing or invalid."])

    base_dir = (base_dir or DATA / "synthetic-dataset").resolve()
    allowed_root = DATA.resolve() if base_dir == (DATA / "synthetic-dataset").resolve() else base_dir
    incident = claim["incident"]
    incident_date = date.fromisoformat(incident["date"])
    incident_type = str(incident.get("type", "collision")).lower()
    evidences, issues, signals, clause_ids = [], [], [], []
    estimate_amount = estimate_date = None
    image_count = document_count = 0
    image_model_outputs = []
    image_dimensions = []

    def add_evidence(eid, source_type, source_ref, statement, confidence, attributes=None):
        evidences.append({"evidence_id": eid, "source_type": source_type, "source_ref": str(source_ref),
                          "claim": statement, "confidence": max(0.0, min(float(confidence), 1.0)),
                          "attributes": attributes or {}})

    add_evidence("ev-form-incident-date", "form", "claim.json#/incident/date",
                 f"Declared incident date is {incident_date.isoformat()}.", 1.0,
                 {"incident_date": incident_date.isoformat(), "incident_type": incident_type})
    add_evidence("ev-form-claim-amount", "form", "claim.json#/estimated_amount_eur",
                 f"Claimed amount is {claim.get('estimated_amount_eur')} EUR.", 1.0,
                 {"amount_eur": claim.get("estimated_amount_eur")})

    for index, rel in enumerate(claim.get("attachments", []), start=1):
        candidate = (base_dir / str(rel)).resolve()
        if allowed_root not in candidate.parents and candidate != allowed_root:
            issues.append(f"Unsafe attachment path rejected: {rel}")
            continue
        if not candidate.is_file():
            issues.append(f"Missing attachment: {rel}")
            continue
        suffix = candidate.suffix.lower()
        if suffix in SUPPORTED_IMAGES:
            image_count += 1
            info = inspect_image(candidate)
            if not info.get("valid"):
                issues.append(f"Invalid image {candidate.name}: {info.get('error', 'unreadable')}")
            elif info.get("low_quality"):
                issues.append(f"Low-quality image {candidate.name}: {info.get('error', 'low visual variance')} ")
            if info.get("width") and info.get("height"):
                image_dimensions.append((info["width"], info["height"]))
            vision = detect_vehicle_damage(candidate) if suffix != ".svg" and info.get("valid") else {
                "available": False, "status": "svg_metadata_only", "detections": [],
                "message": "SVG metadata is not visual damage recognition."}
            image_model_outputs.append(vision)
            if vision.get("available") and vision.get("detections"):
                damage_summary = "; ".join(f"{d['class']} ({d['confidence']:.0%})" for d in vision["detections"])
                statement = f"Optional trained detector identified: {damage_summary}. Human verification remains required."
            else:
                statement = f"Image file checked ({info.get('format', suffix)}); no semantic damage classification available ({vision.get('status')})."
            add_evidence(f"ev-image-{index}", "image", candidate.name, statement,
                         max(info.get("confidence", 0.0), max([d.get("confidence", 0.0) for d in vision.get("detections", [])] or [0.0])),
                         {**info, "vision_model": vision})
        elif suffix in SUPPORTED_DOCS:
            document_count += 1
            try:
                extracted, kind = read_attachment(candidate)
                amount = extract_amount(extracted)
                qdate = extract_estimate_date(extracted)
                if amount is not None:
                    estimate_amount = amount
                if qdate:
                    estimate_date = qdate
                add_evidence(f"ev-document-{index}", "pdf", candidate.name,
                             f"Repair estimate fields extracted: amount={amount} EUR; quote_date={qdate}.",
                             0.98 if amount is not None else 0.55,
                             {"amount_eur": amount, "quote_date": qdate, "extraction_type": kind,
                              "text_characters": len(extracted)})
                if not extracted.strip():
                    issues.append(f"Document contains no extractable text: {candidate.name}")
            except (ValueError, OSError) as exc:
                issues.append(str(exc))
        else:
            issues.append(f"Unsupported attachment type: {suffix or 'unknown'}")

    has_estimate = estimate_amount is not None
    has_image = image_count > 0
    if not has_estimate:
        issues.append("Repair estimate evidence is missing or could not be extracted.")
    if not has_image:
        issues.append("No supported damage image was provided.")

    active = policy_start <= incident_date <= policy_end
    coverages = set(policy.get("coverage", []))
    if active:
        clause_ids.append("C-01")
    else:
        clause_ids.append("C-01")
        issues.append("Incident date falls outside policy effective dates.")
    if incident_type == "mechanical_failure" and "collision_damage" not in coverages:
        clause_ids.append("C-02")

    # Explainable heuristic score: weighted indicators, not a trained ML probability.
    fraud_points = 0.0
    claimed = float(claim.get("estimated_amount_eur") or 0)
    if incident_type == "collision" and estimate_amount is not None and claimed > 0:
        ratio = abs(claimed - estimate_amount) / max(claimed, estimate_amount, 1)
        if ratio >= 0.35:
            fraud_points += 0.45
            signals.append(f"Amount mismatch of {ratio:.0%}: form={claimed:.0f} EUR vs estimate={estimate_amount:.0f} EUR (weight 0.45).")
    if incident_type == "collision" and estimate_date:
        quote_day = date.fromisoformat(estimate_date)
        if quote_day < incident_date:
            fraud_points += 0.40
            signals.append(f"Repair quote date ({estimate_date}) precedes incident date ({incident_date.isoformat()}) (weight 0.40).")
    fraud_score = round(min(fraud_points, 1.0), 2)
    mismatch_ratio = (abs(claimed - estimate_amount) / max(claimed, estimate_amount, 1)
                      if estimate_amount is not None and claimed > 0 else 0.0)
    quote_before = int(bool(estimate_date and date.fromisoformat(estimate_date) < incident_date))
    damage_detections = [d for out in image_model_outputs for d in out.get("detections", [])]
    image_area = sum(w * h for w, h in image_dimensions) or 1
    damage_area = sum(max(0, d["bbox_xyxy"][2] - d["bbox_xyxy"][0]) * max(0, d["bbox_xyxy"][3] - d["bbox_xyxy"][1])
                      for d in damage_detections if d.get("bbox_xyxy") and len(d["bbox_xyxy"]) == 4)
    ml_fraud = predict_fraud({
        "estimate_mismatch_ratio": mismatch_ratio, "quote_before_incident": quote_before,
        "incident_amount_log": __import__("math").log1p(max(claimed, 0)),
        "has_image": int(has_image), "has_estimate": int(has_estimate), "policy_active": int(active),
        "image_damage_count": len(damage_detections), "damage_area_ratio": damage_area / image_area,
        "incident_type": incident_type
    })
    if ml_fraud:
        fraud_score = round(ml_fraud["fraud_probability"], 2)
        signals.append(f"Trained fraud model ({ml_fraud['model_type']}) estimated risk score {fraud_score:.0%}; this is a triage signal, not proof.")
    if signals:
        clause_ids.append("C-04")

    if not active:
        decision, route = "not_covered", "automatic"
    elif incident_type == "mechanical_failure" and "collision_damage" not in coverages:
        decision, route = "not_covered", "automatic"
    elif fraud_score >= 0.70:
        decision, route = "undetermined", "fraud_review"
    elif not has_estimate or not has_image or issues:
        decision, route = "undetermined", "human_review"
        clause_ids.append("C-03")
    elif incident_type == "collision" and "collision_damage" in coverages:
        decision, route = "covered", "automatic"
        clause_ids.append("C-05")
    else:
        decision, route = "undetermined", "human_review"
        clause_ids.append("C-03")

    # Contract RAG/retrieval: deterministic top-k clause retrieval with matched terms.
    retrieval_query = " ".join([incident_type, str(incident.get("description", "")),
                                 "coverage effective dates deductible evidence fraud review"])
    retrieved_clauses = retrieve_clauses(contract, retrieval_query, top_k=3)
    clause_ids = list(dict.fromkeys(clause_ids))
    citations = []
    for cid in clause_ids:
        body = clause_text(contract, cid)
        if body:
            eid = f"ev-contract-{cid.lower()}"
            add_evidence(eid, "contract", f"auto-policy-synthetic.md#{cid}", body.replace("\n", " "),
                         1.0, {"clause_id": cid,
                               "retrieval_score": next((x["retrieval_score"] for x in retrieved_clauses if x["clause_id"] == cid), 0.0),
                               "matched_terms": next((x["matched_terms"] for x in retrieved_clauses if x["clause_id"] == cid), [])})
            citations.append(cid)
        else:
            issues.append(f"Contract clause {cid} not found; citation cannot be validated.")

    consistency = "inconsistent" if fraud_score >= 0.70 else ("ambiguous" if issues or route != "automatic" else "consistent")
    deductible = float(policy.get("deductible_eur", 0))
    eligible = max(0.0, estimate_amount - deductible) if decision == "covered" and estimate_amount is not None else None
    risk = "high" if fraud_score >= 0.70 else ("medium" if fraud_score >= 0.35 else ("low" if has_estimate else "unknown"))
    if decision == "covered":
        explanation = f"Collision is within policy dates and collision coverage is present. Indicative eligible amount: {estimate_amount:.2f} - {deductible:.2f} EUR deductible."
    elif decision == "not_covered":
        explanation = "The event is outside policy dates or excluded by the selected coverage."
    else:
        explanation = "No automatic coverage conclusion: the case is routed for human review."
    if signals:
        explanation += " Fraud indicators require investigation; they are not proof of fraud."
    if issues:
        explanation += " Evidence or consistency issues were detected."

    store = {"claim_id": claim["claim_id"], "domain": "auto", "evidences": evidences,
             "fraud": {"score": fraud_score, "signals": signals},
             "consistency": {"status": consistency, "issues": issues}}
    # Blind arbitrator receives only the validated EvidenceStore and policy summary.
    arbitration = arbitrate_evidence(store, policy)
    decision = arbitration["decision"]
    route = arbitration["route"]
    eligible = arbitration["eligible_amount_eur"]
    explanation = " ".join(arbitration["reasons"])
    if signals:
        explanation += " Fraud indicators require investigation; they are not proof of fraud."
    if issues:
        explanation += " Evidence or consistency issues were detected."
    result = {"claim_id": claim["claim_id"], "status": "processed", "decision": decision,
              "route": route, "fraud_score": fraud_score, "fraud_risk": risk,
              "fraud_signals": signals, "eligible_amount_eur": round(eligible, 2) if eligible is not None else None,
              "citations": citations, "confidence": 0.90 if route == "automatic" else 0.55,
              "needs_human_review": route != "automatic", "explanation": explanation,
              "evidence_store": store,
              "contract_retrieval": [{"clause_id": x["clause_id"], "title": x["title"],
                                      "retrieval_score": x["retrieval_score"], "matched_terms": x["matched_terms"]}
                                     for x in retrieved_clauses],
              "vision": {"model_available": any(x.get("available") for x in image_model_outputs),
                         "images_with_detections": sum(bool(x.get("detections")) for x in image_model_outputs),
                         "outputs": image_model_outputs},
              "fraud_model": ml_fraud,
              "arbitration": arbitration,
              "metrics": {"policy_active": active, "has_image_attachment": has_image,
                          "has_repair_estimate": has_estimate, "image_count": image_count,
                          "document_count": document_count, "estimate_amount_eur": estimate_amount,
                          "estimate_date": estimate_date}}
    # Evidence-only consistency audit: verify every cited clause is present in the store.
    stored_clause_ids = {e.get("attributes", {}).get("clause_id") for e in evidences if e.get("source_type") == "contract"}
    invalid_citations = [cid for cid in citations if cid not in stored_clause_ids]
    consistency_audit = {"citation_integrity": "passed" if not invalid_citations else "failed",
                         "invalid_citations": invalid_citations,
                         "evidence_count": len(evidences),
                         "review_required": bool(invalid_citations) or route != "automatic"}
    if invalid_citations:
        route, decision = "human_review", "undetermined"
        issues.extend([f"Invalid citation: {cid}" for cid in invalid_citations])
        result["route"] = route
        result["decision"] = decision
        result["needs_human_review"] = True
    result["consistency_audit"] = consistency_audit
    result["draft_letter"] = {
        "language": "fr",
        "subject": f"Votre dossier de sinistre {claim['claim_id']} — résultat indicatif",
        "body": (f"Nous avons analysé votre dossier {claim['claim_id']}. Orientation indicative : {decision}. "
                 f"Motif : {explanation} Références contractuelles consultées : {', '.join(citations) if citations else 'aucune'}. "
                 "Cette sortie est un brouillon automatisé et ne constitue pas une décision définitive. "
                 "Une vérification par un gestionnaire habilité est nécessaire avant toute communication officielle.")
    }
    error_states = []
    if any("Low-quality image" in x for x in issues): error_states.append("low_quality")
    if any("extraction" in x.lower() or "extractable text" in x.lower() for x in issues): error_states.append("extraction_failed")
    if any("citation" in x.lower() or "clause" in x.lower() and "not found" in x.lower() for x in issues): error_states.append("citation_invalid")
    if route != "automatic": error_states.append("needs_human_review")
    result["error_states"] = list(dict.fromkeys(error_states))
    return result


def run_all_cases():
    claims, policies, contract = load_reference_data()
    outputs = []
    for claim in claims:
        policy = policies.get(claim.get("policy_id"))
        outputs.append(analyze_claim(claim, policy, contract) if policy else
                       _invalid_result(claim, [f"Policy not found: {claim.get('policy_id')}"]))
    return outputs
