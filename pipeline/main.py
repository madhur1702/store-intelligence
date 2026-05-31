import os
import cv2
import time
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv

from pipeline.detector import PersonDetector
from pipeline.tracker import GlobalTracker
from pipeline.zones import ZoneMapper
from pipeline.events import EventStore, StoreEvent

load_dotenv()

VIDEO_DIR = os.getenv("VIDEO_DIR", "./data/videos")
DB_PATH   = os.getenv("DB_PATH",   "./data/events/events.db")

# Seconds a track must be gone before we emit "person_exited"
EXIT_PATIENCE = 2.0

def process_video(video_path: str, camera_id: int,
                  detector: PersonDetector,
                  event_store: EventStore):

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"[ERROR] Cannot open {video_path}")
        return

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    print(f"\n[Camera {camera_id}] {Path(video_path).name} — {w}x{h} @ {fps:.1f}fps, {total} frames")

    tracker    = GlobalTracker(fps=fps)
    zone_mapper = ZoneMapper(frame_width=w, frame_height=h, camera_id=camera_id)

    frame_num  = 0
    last_seen: dict[int, float] = {}   # track_id → last frame timestamp

    # Track which zones each global_id has visited (for dwell)
    zone_entry_time: dict[str, dict[str, float]] = {}  # global_id → {zone → entry_time}
    prev_zones: dict[str, str] = {}                     # global_id → last zone

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame_num += 1
        # Skip every other frame for speed (still accurate enough)
        if frame_num % 2 != 0:
            continue

        timestamp = frame_num / fps   # seconds into video
        ts_iso = datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()

        detections = detector.detect(frame, frame_num, camera_id)
        current_ids = set()

        for det in detections:
            is_new_track = det.track_id not in last_seen   # True only on first appearance
            session = tracker.update(det.track_id, det.centroid, camera_id, timestamp)
            current_ids.add(det.track_id)
            last_seen[det.track_id] = timestamp

            zone = zone_mapper.get_zone(det.centroid)

            # ── Emit person_entered only on first ever frame for this track ──
            if is_new_track:
                event_store.save(StoreEvent(
                    event_type="person_entered",
                    global_id=session.global_id,
                    track_id=det.track_id,
                    camera_id=camera_id,
                    timestamp=timestamp,
                    timestamp_iso=ts_iso,
                    zone=zone,
                    is_reentry=session.is_reentry,
                    is_staff=session.is_staff,
                    frame_num=frame_num,
                ))

            # ── Emit zone_visited on zone change ──
            last_zone = prev_zones.get(session.global_id)
            if zone and zone != last_zone:
                # Close out dwell on previous zone
                if last_zone and session.global_id in zone_entry_time:
                    entry_t = zone_entry_time[session.global_id].get(last_zone)
                    if entry_t:
                        dwell = timestamp - entry_t
                        event_store.save(StoreEvent(
                            event_type="dwell_complete",
                            global_id=session.global_id,
                            track_id=det.track_id,
                            camera_id=camera_id,
                            timestamp=timestamp,
                            timestamp_iso=ts_iso,
                            zone=last_zone,
                            is_reentry=session.is_reentry,
                            is_staff=session.is_staff,
                            dwell_seconds=round(dwell, 2),
                            frame_num=frame_num,
                        ))

                # Record new zone entry
                zone_entry_time.setdefault(session.global_id, {})[zone] = timestamp
                prev_zones[session.global_id] = zone

                event_store.save(StoreEvent(
                    event_type="zone_visited",
                    global_id=session.global_id,
                    track_id=det.track_id,
                    camera_id=camera_id,
                    timestamp=timestamp,
                    timestamp_iso=ts_iso,
                    zone=zone,
                    is_reentry=session.is_reentry,
                    is_staff=session.is_staff,
                    frame_num=frame_num,
                ))

        # ── Detect exits: track IDs not seen for EXIT_PATIENCE seconds ──
        gone_ids = [tid for tid, last_t in last_seen.items()
                    if (timestamp - last_t) > EXIT_PATIENCE
                    and tid in tracker.active]

        for tid in gone_ids:
            session = tracker.active.get(tid)
            if session:
                event_store.save(StoreEvent(
                    event_type="person_exited",
                    global_id=session.global_id,
                    track_id=tid,
                    camera_id=camera_id,
                    timestamp=timestamp,
                    timestamp_iso=ts_iso,
                    zone=prev_zones.get(session.global_id),
                    is_reentry=session.is_reentry,
                    is_staff=session.is_staff,
                    frame_num=frame_num,
                ))
                tracker.mark_lost(tid)

        if frame_num % 500 == 0:
            pct = (frame_num / total * 100) if total else 0
            print(f"  [Camera {camera_id}] {frame_num}/{total} frames ({pct:.0f}%) — "
                  f"active tracks: {len(tracker.active)}")

    cap.release()
    print(f"[Camera {camera_id}] Done. Active sessions: {len(tracker.global_sessions)}")


def main():
    print("=== Store Intelligence Pipeline ===")
    detector    = PersonDetector(model_path="yolov8n.pt", confidence=0.4)
    event_store = EventStore(db_path=DB_PATH)

    video_dir = Path(VIDEO_DIR)
    video_files = sorted(video_dir.glob("*.mp4"))

    if not video_files:
        print(f"[ERROR] No .mp4 files found in {VIDEO_DIR}")
        return

    for i, video_path in enumerate(video_files, start=1):
        process_video(
            video_path=str(video_path),
            camera_id=i,
            detector=detector,
            event_store=event_store,
        )

    all_events = event_store.all_events()
    print(f"\n=== Pipeline complete. Total events stored: {len(all_events)} ===")
    by_type = {}
    for e in all_events:
        by_type[e["event_type"]] = by_type.get(e["event_type"], 0) + 1
    for k, v in by_type.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()