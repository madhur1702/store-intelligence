import cv2
import numpy as np
from pathlib import Path
from pipeline.zones import CAMERA_ZONES

COLORS = {
    "entry_exit":  (0, 255, 0),    # green
    "browse":      (255, 165, 0),  # orange
    "checkout":    (0, 0, 255),    # red
    "staff_area":  (128, 0, 128),  # purple
}

OUT_DIR = Path("data/zone_setup")

for cam_id, zones in CAMERA_ZONES.items():
    img_path = OUT_DIR / f"camera{cam_id}_sample.jpg"
    if not img_path.exists():
        continue

    frame = cv2.imread(str(img_path))
    h, w = frame.shape[:2]

    for zone in zones:
        pts = np.array([
            (int(x * w), int(y * h)) for x, y in zone.polygon
        ], dtype=np.int32)

        color = COLORS.get(zone.zone_type, (200, 200, 200))

        # Draw filled polygon (semi-transparent)
        overlay = frame.copy()
        cv2.fillPoly(overlay, [pts], color)
        cv2.addWeighted(overlay, 0.25, frame, 0.75, 0, frame)

        # Draw border
        cv2.polylines(frame, [pts], True, color, 2)

        # Draw zone name label
        cx = int(np.mean([p[0] for p in pts]))
        cy = int(np.mean([p[1] for p in pts]))
        cv2.putText(frame, zone.name, (cx - 60, cy),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

    out_path = OUT_DIR / f"camera{cam_id}_zones.jpg"
    cv2.imwrite(str(out_path), frame)
    print(f"Saved: {out_path}")

print("\nOpen data/zone_setup/ to review zone overlays.")