"""Optional YOLO damage detector. Falls back safely when no trained weights exist."""
from __future__ import annotations
from pathlib import Path


def detect_vehicle_damage(image_path: str | Path, weights_path: str | Path = "models/damage_detector.pt", confidence: float = 0.25) -> dict:
    weights = Path(weights_path)
    if not weights.is_file():
        return {"available": False, "status": "model_not_installed", "detections": [],
                "message": "No trained damage-detector weights found. Send this image to human review; file validation is not damage recognition."}
    try:
        from ultralytics import YOLO
        model = YOLO(str(weights))
        prediction = model.predict(source=str(image_path), conf=confidence, verbose=False)[0]
        detections = []
        names = prediction.names
        if prediction.boxes is not None:
            for box in prediction.boxes:
                cls_id = int(box.cls.item())
                xyxy = [round(float(v), 2) for v in box.xyxy[0].tolist()]
                detections.append({"class": names.get(cls_id, str(cls_id)),
                                   "confidence": round(float(box.conf.item()), 4), "bbox_xyxy": xyxy})
        return {"available": True, "status": "inference_complete", "detections": detections,
                "weights": str(weights), "model_task": getattr(model, "task", "unknown")}
    except ImportError:
        return {"available": False, "status": "dependency_missing", "detections": [],
                "message": "Install optional dependency ultralytics to run the supplied model weights."}
    except Exception as exc:
        return {"available": False, "status": "inference_error", "detections": [], "message": str(exc)}
