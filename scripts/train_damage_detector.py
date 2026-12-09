"""Train an Ultralytics YOLO detector from a licensed YOLO-format dataset YAML."""
import argparse
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("data_yaml", help="Path to a YOLO dataset YAML created from a licensed dataset")
p.add_argument("--base-model", default="yolo11n.pt")
p.add_argument("--epochs", type=int, default=50)
p.add_argument("--imgsz", type=int, default=640)
p.add_argument("--project", default="runs/damage")
a = p.parse_args()
try:
    from ultralytics import YOLO
except ImportError as exc:
    raise SystemExit("Install optional dependency: pip install ultralytics") from exc
if not Path(a.data_yaml).is_file():
    raise SystemExit(f"Dataset YAML not found: {a.data_yaml}")
model = YOLO(a.base_model)
model.train(data=a.data_yaml, epochs=a.epochs, imgsz=a.imgsz, project=a.project, name="vericlaim_damage")
print("Best weights:", Path(a.project) / "vericlaim_damage" / "weights" / "best.pt")
