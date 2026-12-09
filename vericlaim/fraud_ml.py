"""Optional fraud-model inference with strict feature-schema compatibility.

The Kaggle Vehicle Claim Fraud dataset uses a different schema from VeriClaim's
claim EvidenceStore. Its model is therefore not applied to live claims until an
explicit, validated feature adapter exists. The deterministic heuristic in
engine.py remains the runtime fallback.
"""
from __future__ import annotations
from pathlib import Path
import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import classification_report, confusion_matrix, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.ensemble import RandomForestClassifier

NUMERIC = ["estimate_mismatch_ratio", "quote_before_incident", "incident_amount_log", "has_image", "has_estimate", "policy_active", "image_damage_count", "damage_area_ratio"]
CATEGORICAL = ["incident_type"]
FEATURES = NUMERIC + CATEGORICAL
TARGET = "fraud_label"


def train_fraud_model(csv_path: str | Path, output_path: str | Path = "models/fraud_model.joblib") -> dict:
    """Train the original VeriClaim-schema model from an authorized labelled CSV."""
    df = pd.read_csv(csv_path)
    missing = [c for c in FEATURES + [TARGET] if c not in df.columns]
    if missing:
        raise ValueError(f"CSV missing required columns: {missing}")
    df = df[FEATURES + [TARGET]].dropna(subset=[TARGET])
    if df[TARGET].nunique() != 2 or df[TARGET].value_counts().min() < 2:
        raise ValueError("Need labelled examples from both classes, with at least 2 rows per class.")
    X, y = df[FEATURES], df[TARGET].astype(int)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.25, random_state=42, stratify=y)
    pre = ColumnTransformer([
        ("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), NUMERIC),
        ("cat", Pipeline([("impute", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), CATEGORICAL)
    ])
    estimator = Pipeline([("preprocess", pre), ("classifier", RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=42, min_samples_leaf=2))])
    estimator.fit(X_train, y_train)
    pred = estimator.predict(X_test)
    prob = estimator.predict_proba(X_test)[:, 1]
    metrics = {"rows": int(len(df)), "train_rows": int(len(X_train)), "test_rows": int(len(X_test)),
               "classification_report": classification_report(y_test, pred, output_dict=True, zero_division=0),
               "confusion_matrix": confusion_matrix(y_test, pred).tolist(),
               "roc_auc": float(roc_auc_score(y_test, prob)) if y_test.nunique() == 2 else None,
               "features": FEATURES, "random_state": 42}
    out = Path(output_path)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"pipeline": estimator, "features": FEATURES, "metrics": metrics}, out)
    return metrics

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL_PATH = ROOT / "models" / "fraud_model.joblib"


def predict_fraud(features: dict, model_path: str | Path = DEFAULT_MODEL_PATH) -> dict | None:
    """Predict only when every model feature is explicitly available.

    Returns None on missing/incompatible features so callers retain the
    explainable rule-based score instead of generating an imputed guess.
    Supports both project-template bundles (pipeline) and Kaggle bundles (model).
    """
    path = Path(model_path)
    if not path.is_absolute():
        path = ROOT / path
    if not path.is_file():
        return None

    bundle = joblib.load(path)
    expected = bundle.get("features", [])
    if not expected or any(name not in features or features[name] is None for name in expected):
        return None

    estimator = bundle.get("model", bundle.get("pipeline"))
    if estimator is None:
        return None

    row = pd.DataFrame([{name: features[name] for name in expected}])
    probability = float(estimator.predict_proba(row)[0, 1])
    return {
        "model_available": True,
        "fraud_probability": round(probability, 4),
        "model_type": "RandomForestClassifier",
        "model_path": str(path),
    }
