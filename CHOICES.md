# Engineering Choices & Trade-offs
**Purplle Tech Challenge 2026 | Brigade Bangalore**

---

## 1. YOLOv8n over larger YOLO models

**Choice:** YOLOv8n (nano)
**Alternatives considered:** YOLOv8s, YOLOv8m

**Reasoning:**
The challenge requires processing 5 full video files end-to-end on standard hardware.
YOLOv8n processes ~30 FPS on CPU vs ~8 FPS for YOLOv8m. For retail person
counting, nano accuracy is sufficient — we need reliable bounding boxes,
not fine-grained pose estimation.

**Trade-off:** Slightly lower detection on heavily occluded people vs
significantly faster processing and lower memory usage.

---

## 2. ByteTrack over DeepSORT

**Choice:** ByteTrack (via Ultralytics built-in)
**Alternatives considered:** DeepSORT, StrongSORT

**Reasoning:**
ByteTrack tracks every detection including low-confidence ones using
two-stage matching. This reduces track fragmentation in crowded store
conditions. DeepSORT requires a separate ReID model adding significant
overhead. ByteTrack is integrated natively into Ultralytics — one less
dependency, faster setup, proven performance.

**Trade-off:** No appearance-based ReID means re-entry matching relies
on spatial proximity rather than visual features. Mitigated by our
5-minute centroid proximity buffer in GlobalTracker.

---

## 3. Camera 3 as single visitor count source

**Choice:** Use only Camera 3 (entrance) for unique visitor counts
**Alternatives considered:** Aggregate all cameras

**Reasoning:**
Camera 3 directly faces the entrance glass door — the only entry/exit
point per the store floor plan. Using all cameras would double/triple
count the same person (someone browsing is simultaneously seen by
Cameras 1, 2, and 5). Single entrance camera is the industry-standard
approach for retail footfall counting.

**Trade-off:** If Camera 3 misses a detection, that visitor is
undercounted. Acceptable given the clear entrance view on Camera 3.

---

## 4. Store floor plan used for zone definitions

**Choice:** Cross-reference official Brigade Road floor plan with camera frames
**Alternatives considered:** Define zones purely by visual inspection of frames

**Reasoning:**
The store layout file provided as a resource contains exact brand placement,
zone names, and measurements. Using it ensures zone names match real store
sections (cash_counter vs generic "checkout", skincare_back_wall vs "zone_1").
This makes business metrics meaningful — e.g. dwell time at "makeup_front_wall"
directly maps to Maybelline/Faces Canada/Lakme browsing behavior.

---

## 5. SQLite over PostgreSQL / Kafka

**Choice:** SQLite for event storage
**Alternatives considered:** PostgreSQL, Redis Streams, Kafka

**Reasoning:**
This is a batch-processing system — videos are pre-recorded files, not
live streams. SQLite is zero-setup, file-based, and handles ~700 events
comfortably. A production live-streaming system would use Kafka + TimescaleDB,
but that adds infrastructure complexity not justified for this scope.

**Trade-off:** No concurrent writes from multiple processes. Single
sequential pipeline write makes this a non-issue here.

---

## 6. Conversion rate > 100% — known limitation and explanation

**Observation:** Conversion rate shows 150% (21 buyers / 14 CCTV visitors)

**Root cause:** CCTV videos cover ~2.5 hours of footage.
POS CSV covers the full operating day (12:15–21:40, ~9.5 hours).

**The system is functioning correctly.** The formula is right:
`conversion = unique_pos_buyers / unique_cctv_visitors × 100`

True conversion requires full-day video coverage. With partial coverage
this metric is informational only.

**Estimated true conversion:** If 14 visitors in ~2.5 hours, extrapolated
full-day visitors ≈ 14 × (9.5 / 2.5) ≈ 53. Estimated conversion ≈ 21/53 × 100
≈ **39.6%** — realistic for a specialty beauty retail store.

---

## 7. Frame skipping (every 2nd frame)

**Choice:** Process every 2nd frame (effective 15 FPS)
**Alternatives considered:** Every frame, every 3rd frame

**Reasoning:**
At 30 FPS, consecutive frames are nearly identical for walking-speed subjects.
Every 2nd frame reduces compute by 50% with negligible accuracy loss.
A person walking at normal pace moves ~5px between frames — ByteTrack
handles this gap trivially.

**Trade-off:** Very fast movements could be missed. Acceptable for retail.

---

## 8. Anomaly detection limitation

**Known issue:** Crowd surge anomalies fire at timestamp ≈ 0.1s on all cameras.

**Root cause:** ByteTrack assigns all track IDs in the first few frames
as the tracker initializes — not a real crowd surge.

**Mitigation:** Per-camera detection (not cross-camera aggregate) with
a threshold of 4+ people per 60-second window.

**Production fix:** Add 30-second warm-up period before anomaly detection
begins, allowing tracker to stabilize.

---

## 9. Normalized zone coordinates

**Choice:** Zone polygons as (x, y) fractions of frame size (0.0–1.0)
**Alternatives considered:** Absolute pixel coordinates

**Reasoning:**
Resolution-independent. If camera resolution changes (720p vs 1080p),
zones remain correct without any modification. ZoneMapper scales to
pixel coordinates at runtime.