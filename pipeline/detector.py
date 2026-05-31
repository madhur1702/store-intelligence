import cv2
import numpy as np
from ultralytics import YOLO
from dataclasses import dataclass
from typing import List, Tuple

@dataclass
class Detection:
    track_id: int
    bbox: Tuple[float, float, float, float]  # x1, y1, x2, y2
    confidence: float
    centroid: Tuple[float, float]
    frame_num: int
    camera_id: int

class PersonDetector:
    def __init__(self, model_path: str = "yolov8n.pt", confidence: float = 0.4):
        self.model = YOLO(model_path)
        self.confidence = confidence
        print(f"[Detector] Loaded model: {model_path}")

    def detect(self, frame: np.ndarray, frame_num: int, camera_id: int) -> List[Detection]:
        results = self.model.track(
            frame,
            persist=True,
            classes=[0],           # class 0 = person only
            conf=self.confidence,
            tracker="bytetrack.yaml",
            verbose=False
        )

        detections = []
        if results[0].boxes is None:
            return detections

        boxes = results[0].boxes
        for box in boxes:
            if box.id is None:
                continue

            track_id = int(box.id.item())
            x1, y1, x2, y2 = box.xyxy[0].tolist()
            conf = float(box.conf.item())
            cx = (x1 + x2) / 2
            cy = (y1 + y2) / 2

            detections.append(Detection(
                track_id=track_id,
                bbox=(x1, y1, x2, y2),
                confidence=conf,
                centroid=(cx, cy),
                frame_num=frame_num,
                camera_id=camera_id
            ))

        return detections