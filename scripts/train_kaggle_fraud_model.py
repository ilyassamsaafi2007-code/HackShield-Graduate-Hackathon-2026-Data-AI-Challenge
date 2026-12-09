"""Train an experimental Random Forest on Kaggle's Vehicle Claim Fraud CSV.

This model is for offline experimentation only. Its feature schema does not
match VeriClaim's live claim schema and is not used by the runtime engine.
"""
from pathlib import Path
import json
import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix, roc_auc_score, average_precision_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "fraud" / "fraud_oracle.csv"
LEGACY_DATA_PATH = ROOT / "vericlaim" / "data" / "fraud" / "fraud_oracle.csv"
if not DATA_PATH.is_file() and LEGACY_DATA_PATH.is_file():
    DATA_PATH = LEGACY_DATA_PATH
MODEL_PATH = ROOT / "models" / "fraud_model.joblib"
METRICS_PATH = ROOT / "results" / "kaggle-fraud-metrics.json"
TARGET = "FraudFound_P"

if not DATA_PATH.is_file():
    raise FileNotFoundError(f"Dataset not found: {DATA_PATH}\nDownload it from Kaggle and place it in data/fraud/fraud_oracle.csv")

df = pd.read_csv(DATA_PATH)
if TARGET not in df.columns:
    raise ValueError(f"Target column {TARGET!r} not found")

df[TARGET] = pd.to_numeric(df[TARGET], errors="coerce")
df = df.dropna(subset=[TARGET])
df[TARGET] = df[TARGET].astype(int)

excluded = [TARGET, "PolicyNumber", "RepNumber", "PoliceReportFiled", "WitnessPresent", "NumberOfSuppliments", "AddressChange_Claim"]
X = df.drop(columns=excluded, errors="ignore")
y = df[TARGET]

numeric = X.select_dtypes(include="number").columns.tolist()
categorical = X.select_dtypes(exclude="number").columns.tolist()
preprocess = ColumnTransformer([
    ("numeric", SimpleImputer(strategy="median"), numeric),
    ("categorical", Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(handle_unknown="ignore")),
    ]), categorical),
])
model = Pipeline([
    ("preprocessing", preprocess),
    ("classifier", RandomForestClassifier(
        n_estimators=300, max_depth=15, min_samples_split=5,
        class_weight="balanced", random_state=42, n_jobs=-1,
    )),
])
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, stratify=y
)
model.fit(X_train, y_train)
pred = model.predict(X_test)
prob = model.predict_proba(X_test)[:, 1]
metrics = {
    "dataset": "Kaggle Vehicle Claim Fraud Detection (Vehicle_Claim dataset)",
    "rows": int(len(df)), "train_rows": int(len(X_train)), "test_rows": int(len(X_test)),
    "classification_report": classification_report(y_test, pred, output_dict=True, zero_division=0),
    "confusion_matrix": confusion_matrix(y_test, pred).tolist(),
    "roc_auc": float(roc_auc_score(y_test, prob)),
    "pr_auc_average_precision": float(average_precision_score(y_test, prob)),
    "features": X.columns.tolist(), "target": TARGET, "random_state": 42,
    "runtime_integration": "disabled: Kaggle feature schema differs from VeriClaim claim schema",
}
MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
joblib.dump({"model": model, "features": X.columns.tolist(), "threshold": 0.50, "metrics": metrics}, MODEL_PATH)
METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
print(json.dumps(metrics, indent=2))
print(f"Model saved: {MODEL_PATH}")
print(f"Metrics saved: {METRICS_PATH}")
