import argparse, json
from vericlaim.fraud_ml import train_fraud_model

p = argparse.ArgumentParser(description="Train VeriClaim fraud model from a licensed labelled CSV")
p.add_argument("csv", help="CSV with documented feature columns and fraud_label")
p.add_argument("--output", default="models/fraud_model.joblib")
a = p.parse_args()
print(json.dumps(train_fraud_model(a.csv, a.output), indent=2))
