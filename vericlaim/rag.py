"""Deterministic, auditable retrieval over policy clauses (no LLM required)."""
from __future__ import annotations
import re
from typing import Iterable


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-zA-ZÀ-ÿ0-9]+", (text or "").lower()))


def split_clauses(contract: str) -> list[dict]:
    chunks = re.split(r"(?=^## Clause )", contract, flags=re.M)
    output = []
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        m = re.match(r"## Clause\s+([A-Z0-9-]+)\s*[-:—]?\s*(.*)", chunk)
        if not m:
            continue
        output.append({"clause_id": m.group(1), "title": m.group(2).strip(), "text": chunk})
    return output


def retrieve_clauses(contract: str, query: str, top_k: int = 3) -> list[dict]:
    """Transparent token-overlap retrieval. Score is relevance, not probability."""
    q = _tokens(query)
    ranked = []
    for clause in split_clauses(contract):
        words = _tokens(clause["title"] + " " + clause["text"])
        overlap = len(q & words)
        if overlap:
            ranked.append({**clause, "matched_terms": sorted(q & words),
                           "retrieval_score": round(overlap / max(len(q), 1), 3)})
    return sorted(ranked, key=lambda x: (-x["retrieval_score"], x["clause_id"]))[:top_k]


def validate_citation(clause_id: str, contract: str, evidence_ids: Iterable[str]) -> bool:
    return any(c["clause_id"] == clause_id for c in split_clauses(contract)) and f"ev-contract-{clause_id.lower()}" in set(evidence_ids)
