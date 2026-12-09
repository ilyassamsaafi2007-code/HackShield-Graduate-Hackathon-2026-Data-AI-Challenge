# Fraud ML training data contract

`fraud-training-template.csv` is a **schema example only**, not a training dataset and not evidence of model performance. It contains two illustrative rows and must not be used to claim accuracy.

To train, provide a licensed and documented labelled CSV with enough independent records in both classes. Required columns:

- `estimate_mismatch_ratio`: absolute relative difference between declared and extracted estimate amount.
- `quote_before_incident`: 0/1.
- `incident_amount_log`: log1p of declared amount.
- `has_image`, `has_estimate`, `policy_active`: 0/1.
- `image_damage_count`, `damage_area_ratio`: vision-derived features; use 0 only when detector was actually run and found none; use missing values when unavailable.
- `incident_type`: categorical event type.
- `fraud_label`: 0 = non-fraud, 1 = confirmed fraud according to the source's documented label definition.

Train from the project root:

```bash
python scripts/train_fraud_model.py /path/to/licensed_labelled_claims.csv
```

The script creates `models/fraud_model.joblib` and prints a held-out test report, confusion matrix and ROC-AUC. Check class imbalance, data leakage, label quality, calibration and temporal/generalization performance before using results. Do not train on the two-row template.
