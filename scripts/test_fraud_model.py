
from pathlib import Path
import pandas as pd
import joblib

ROOT = Path(__file__).resolve().parents[1]

DATA_PATH = ROOT / "vericlaim" / "data" / "fraud" / "fraud_oracle.csv"
MODEL_PATH = ROOT / "models" / "fraud_model.joblib"

df = pd.read_csv(DATA_PATH)
bundle = joblib.load(MODEL_PATH)

target = "FraudFound_P"

drop_columns = [
    target,
    "PolicyNumber",
    "RepNumber",
    "PoliceReportFiled",
    "WitnessPresent",
    "NumberOfSuppliments",
    "AddressChange_Claim"
]

X = df.drop(columns=drop_columns, errors="ignore")

# Select 10 examples
samples = X.iloc[:10]
actual = df[target].iloc[:10]

probabilities = bundle["model"].predict_proba(samples)[:, 1]

results = pd.DataFrame({
    "Actual": actual.values,
    "Fraud_Probability": probabilities.round(3),
    "Prediction": (probabilities >= 0.50).astype(int)
})

print(results)
