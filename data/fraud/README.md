# Experimental tabular fraud dataset

Download the **Vehicle Claim Fraud Detection** dataset from Kaggle:
https://www.kaggle.com/datasets/shivamb/vehicle-claim-fraud-detection

Place the CSV named `fraud_oracle.csv` in this folder. Do not commit the raw dataset unless its current license and the competition rules explicitly permit redistribution.

Train the offline experiment from the repository root:

```bash
python scripts/train_kaggle_fraud_model.py
```

The script writes `models/fraud_model.joblib` and `results/kaggle-fraud-metrics.json`. The model is experimental and is **not used for live VeriClaim claims** because its Kaggle columns (for example `Make`, `AccidentArea`, `Fault`, `PolicyType`) do not match the current VeriClaim claim fields. The runtime therefore retains the explainable rule-based fraud indicator until a validated feature adapter and representative labelled data are available.
