# Training guide — vehicle damage detection

The repository does not redistribute any image dataset or trained weights. Obtain a dataset only after checking its licence and any required author approval. The challenge's `DATASETS.md` lists CarDD and VehiDE; CarDD requires following its licence process. Do not commit the dataset or trained weights unless redistribution is permitted.

The training script expects a YOLO-format dataset YAML, for example:

```yaml
path: /absolute/path/to/licensed_dataset
train: images/train
val: images/val
names:
  0: dent
  1: scratch
  2: crack
  3: broken_glass
  4: lamp_damage
  5: bumper_damage
```

Use the exact classes and labels supplied by the dataset; do not relabel or assume the sample class names above. Install the optional dependency and run:

```bash
pip install ultralytics
python scripts/train_damage_detector.py /path/to/data.yaml --epochs 50
```

Copy the resulting `best.pt` to `models/damage_detector.pt` (or configure a different path in code). Evaluate on a held-out test split and report per-class precision, recall, mAP50 and mAP50-95. Never report training metrics as test metrics.

Until weights exist, VeriClaim explicitly reports that semantic image recognition is unavailable and routes incomplete/ambiguous cases to human review.
