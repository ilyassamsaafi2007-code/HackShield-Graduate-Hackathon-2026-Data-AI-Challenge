import json
from pathlib import Path
from vericlaim.engine import run_all_cases

ROOT = Path(__file__).resolve().parent
results = run_all_cases()
(ROOT / "results").mkdir(exist_ok=True)
(ROOT / "results" / "all-decisions.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
(ROOT / "results" / "example-decision.json").write_text(json.dumps(results[0], ensure_ascii=False, indent=2), encoding="utf-8")
for item in results:
    print(f"{item['claim_id']}: decision={item['decision']} | route={item['route']} | fraud={item.get('fraud_risk')} ({item.get('fraud_score')})")
print(f"Saved {len(results)} decisions in results/all-decisions.json")
