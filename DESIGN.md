# System Design — Store Intelligence System
**Purplle Tech Challenge 2026 | Brigade Bangalore**

## Overview
An end-to-end pipeline that processes raw CCTV footage from 5 cameras,
tracks people across zones, emits structured events, and exposes a
REST API with real-time business metrics including store conversion rate.

---

## Architecture

```
5 CCTV Videos (CAM 1-5)
        │
        ▼
┌─────────────────────────────┐
│   Detection Pipeline        │
│  YOLOv8n + ByteTrack        │
│  Zone Mapper (per camera)   │
│  Global Tracker (re-entry)  │
└────────────┬────────────────┘
             │ Structured Events (JSON → SQLite)
             ▼
┌─────────────────────────────┐
│   SQLite Event Store        │
│  person_entered             │
│  person_exited              │
│  zone_visited               │
│  dwell_complete             │
└────────────┬────────────────┘
             │
     ┌───────┴────────┐
     │                │
     ▼                ▼
┌─────────┐    ┌─────────────┐
│ POS CSV │    │  Analytics  │
│ Brigade │    │  Engine     │
│ Apr 10  │    │  metrics.py │
└────┬────┘    └──────┬──────┘
     └────────┬───────┘
              ▼
┌─────────────────────────────┐
│   FastAPI REST API          │
│  /metrics  /funnel          │
│  /zones    /anomalies       │
│  /heatmap  /dwell           │
│  /health   /prometheus      │
└────────────┬────────────────┘
             │
             ▼
┌─────────────────────────────┐
│   Streamlit Dashboard       │
│   Live charts + KPIs        │
└─────────────────────────────┘
```

---

## Component Breakdown

### 1. Detection Pipeline (`pipeline/`)
- **Model:** YOLOv8n — chosen for speed/accuracy balance on CPU
- **Tracker:** ByteTrack (built into Ultralytics) — handles occlusion well
- **Frame sampling:** Every 2nd frame — halves processing time with minimal accuracy loss
- **Re-entry handling:** 5-minute buffer window; proximity match on last centroid
- **Staff detection:** Camera 4 (stockroom) fully excluded; staff_area zones defined per camera

### 2. Zone System (`pipeline/zones.py`)
- Zones defined as normalized polygons (0.0–1.0 relative coords) per camera
- 5 zone types: `entry_exit`, `browse`, `checkout`, `staff_area`
- Priority resolution: entry_exit > checkout > browse
- Camera 3 is designated primary entrance camera for visitor counting

### Zone Mapping Source
Zones were defined using the **official Brigade Road store floor plan** (provided resource file).
The floor plan revealed:
- **Entrance:** Left side glass door
- **Back wall:** Skincare brands — EB Korean, The Face Shop, Good Vibes, DermDoc, Minimalist, Aqualogica, Lakme Skin
- **Front wall:** Makeup brands — Maybelline, Faces Canada, Lakme, Colorbar+Sugar, Swiss Beauty, Renee NY Bae
- **Center F.O.H:** Circular Makeup Unit + Fragrance/Nail display island
- **Right side:** Cash Counter (checkout) + PMU station + 55" LED Panel
- **Back:** Staff stockroom (Camera 4)

Zone polygons were calibrated visually against extracted sample frames from each camera.

### 3. Event Schema (`pipeline/events.py`)
Every detection produces structured events stored in SQLite:
```json
{
  "event_type": "person_entered",
  "global_id": "uuid-stable-across-reentries",
  "track_id": 42,
  "camera_id": 3,
  "timestamp": 145.2,
  "timestamp_iso": "2026-04-10T20:11:14Z",
  "zone": "entrance_door",
  "is_reentry": false,
  "is_staff": false,
  "dwell_seconds": null,
  "frame_num": 4356
}
```

### 4. Analytics Engine (`api/metrics.py`)
- **Visitor count:** Camera 3 (entrance) as single source of truth — avoids multi-camera double counting
- **Conversion rate:** CCTV unique visitors ÷ POS unique buyers × 100
- **Funnel:** 4-stage (Entered → Browsed → Near checkout → Purchased) using zone events + POS
- **Dwell time:** From dwell_complete events, noise filtered (< 2s excluded)
- **Anomaly detection:** Per-camera crowd surge, long checkout dwell, dead periods
- **Peak hours:** Video timestamps anchored to store open time (12:15)

### 5. REST API (`api/`)
- FastAPI with full Pydantic response models
- Prometheus metrics endpoint at `/prometheus`
- Structured request logging with latency tracking
- CORS enabled for dashboard
- Interactive docs at `/docs`

### 6. Dashboard (`dashboard/`)
- Streamlit with Plotly charts
- Funnel chart, zone traffic bar chart, dwell heatmap, anomaly alerts, POS summary
- Auto-refresh every 30 seconds
- Sidebar health check

---

## Database Schema

```sql
CREATE TABLE events (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type    TEXT,      -- person_entered | person_exited | zone_visited | dwell_complete
    global_id     TEXT,      -- stable UUID across re-entries
    track_id      INTEGER,   -- ByteTrack assigned ID (can change on re-entry)
    camera_id     INTEGER,
    timestamp     REAL,      -- seconds into video file
    timestamp_iso TEXT,
    zone          TEXT,      -- zone name from floor plan
    is_reentry    INTEGER,   -- 0 or 1
    is_staff      INTEGER,   -- 0 or 1
    dwell_seconds REAL,      -- populated only on dwell_complete events
    frame_num     INTEGER
);
```

---

## Deployment

```bash
# One command startup
docker compose up

# Endpoints
# API:        http://localhost:8000
# API Docs:   http://localhost:8000/docs
# Dashboard:  http://localhost:8501
# Prometheus: http://localhost:8000/prometheus
```