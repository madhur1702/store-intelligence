import cv2
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

VIDEO_DIR = os.getenv("VIDEO_DIR", "./data/videos")
OUT_DIR   = "data/zone_setup"
Path(OUT_DIR).mkdir(parents=True, exist_ok=True)

video_files = sorted(Path(VIDEO_DIR).glob("*.mp4"))

for i, vpath in enumerate(video_files, start=1):
    cap = cv2.VideoCapture(str(vpath))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    # Extract frame from 1/3 into the video (more activity than frame 0)
    cap.set(cv2.CAP_PROP_POS_FRAMES, total // 3)
    ret, frame = cap.read()
    if ret:
        out_path = f"{OUT_DIR}/camera{i}_sample.jpg"
        cv2.imwrite(out_path, frame)
        print(f"Saved: {out_path}  ({frame.shape[1]}x{frame.shape[0]})")
    cap.release()

print("\nDone. Open data/zone_setup/ to view your frames.")