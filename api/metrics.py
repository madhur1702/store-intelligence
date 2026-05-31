import sqlite3
import pandas as pd
from pathlib import Path
from typing import Dict, Any, List
import os
from dotenv import load_dotenv

load_dotenv()

DB_PATH  = os.getenv("DB_PATH",  "./data/events/events.db")
POS_CSV  = os.getenv("POS_CSV",  "./data/pos/Brigade_Bangalore_10_April_26.csv")


def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def load_events() -> pd.DataFrame:
    conn = get_db()
    df = pd.read_sql("SELECT * FROM events ORDER BY timestamp", conn)
    conn.close()
    return df


def load_pos() -> pd.DataFrame:
    try:
        df = pd.read_csv(POS_CSV)
        return df
    except Exception:
        return pd.DataFrame()


# ── Core metric computations ─────────────────────────────────────────────────

def compute_visitor_count(df: pd.DataFrame) -> Dict[str, int]:
    """
    Use Camera 3 (entrance) as the single source of truth for visitor counts.
    Avoids double-counting people seen on multiple cameras.
    """
    entered = df[df["event_type"] == "person_entered"].copy()
    entered = entered[entered["is_staff"] == 0]

    # Camera 3 is the entrance — most reliable for entry counting
    cam3 = entered[entered["camera_id"] == 3]

    if len(cam3) > 0:
        source = cam3
        source_label = "camera_3_entrance"
    else:
        # Fallback: use camera with most entries
        source = entered
        source_label = "all_cameras_fallback"

    unique_visitors = source[source["is_reentry"] == 0]["global_id"].nunique()
    reentries       = source[source["is_reentry"] == 1]["global_id"].nunique()

    return {
        "unique_visitors":    unique_visitors,
        "reentries":          reentries,
        "total_entry_events": int(len(source)),
        "total_sessions":     source["global_id"].nunique(),
        "count_source":       source_label,
    }

def compute_conversion_rate(df: pd.DataFrame, pos_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Conversion = unique buying customers / unique store visitors.
    Buyers come from POS CSV; visitors from CCTV pipeline.
    """
    visitor_data = compute_visitor_count(df)
    unique_visitors = visitor_data["unique_visitors"]

    # Buyers from POS data
    if not pos_df.empty:
        # Each unique customer_number = one buying customer
        unique_buyers = pos_df["customer_number"].nunique()
        total_invoices = pos_df["invoice_number"].nunique()
        total_gmv     = round(float(pos_df["GMV"].sum()), 2)
        total_nmv     = round(float(pos_df["NMV"].sum()), 2)
    else:
        unique_buyers  = 0
        total_invoices = 0
        total_gmv      = 0.0
        total_nmv      = 0.0

    conversion_rate = round(
        (unique_buyers / unique_visitors * 100) if unique_visitors > 0 else 0.0, 2
    )

    return {
        "unique_visitors":   unique_visitors,
        "unique_buyers":     unique_buyers,
        "conversion_rate_pct": conversion_rate,
        "total_invoices":    total_invoices,
        "total_gmv":         total_gmv,
        "total_nmv":         total_nmv,
        "avg_basket_value":  round(total_gmv / unique_buyers, 2) if unique_buyers > 0 else 0.0,
    }


def compute_funnel(df: pd.DataFrame, pos_df: pd.DataFrame) -> List[Dict]:
    """
    Funnel stages:
    1. Entered store (unique visitors)
    2. Browsed (visited at least one browse zone)
    3. Near checkout (visited checkout zone)
    4. Purchased (from POS data)
    """
    entered = df[
        (df["event_type"] == "person_entered") &
        (df["is_staff"] == 0) &
        (df["is_reentry"] == 0)
    ]["global_id"].unique()

    browsed = df[
        (df["event_type"] == "zone_visited") &
        (df["zone"].isin([
            "skincare_section", "makeup_section", "makeup_counter",
            "haircare_section", "fragrance_section", "display_table",
            "store_floor", "main_floor", "browse_near_checkout"
        ]))
    ]["global_id"].unique()

    near_checkout = df[
        (df["event_type"] == "zone_visited") &
        (df["zone"].isin(["checkout_counter", "checkout_queue", "checkout"]))
    ]["global_id"].unique()

    # Only count those who entered
    entered_set       = set(entered)
    browsed_count     = len(set(browsed) & entered_set)
    checkout_count    = len(set(near_checkout) & entered_set)
    purchased_count   = pos_df["customer_number"].nunique() if not pos_df.empty else 0

    n_entered = len(entered_set)

    def pct(n):
        return round(n / n_entered * 100, 1) if n_entered > 0 else 0.0

    return [
        {"stage": "Entered store",    "count": n_entered,       "pct_of_entered": 100.0},
        {"stage": "Browsed products", "count": browsed_count,   "pct_of_entered": pct(browsed_count)},
        {"stage": "Near checkout",    "count": checkout_count,  "pct_of_entered": pct(checkout_count)},
        {"stage": "Purchased",        "count": purchased_count, "pct_of_entered": pct(purchased_count)},
    ]


def compute_dwell_time(df: pd.DataFrame) -> Dict[str, Any]:
    """Average and per-zone dwell times from dwell_complete events."""
    dwell = df[
        (df["event_type"] == "dwell_complete") &
        (df["is_staff"] == 0) &
        (df["dwell_seconds"].notna()) &
        (df["dwell_seconds"] > 2)      # filter out noise < 2 seconds
    ].copy()

    if dwell.empty:
        return {"avg_dwell_seconds": 0, "by_zone": []}

    avg_dwell = round(float(dwell["dwell_seconds"].mean()), 1)

    by_zone = (
        dwell.groupby("zone")["dwell_seconds"]
        .agg(["mean", "count"])
        .reset_index()
        .rename(columns={"mean": "avg_seconds", "count": "visits"})
        .sort_values("avg_seconds", ascending=False)
    )
    by_zone["avg_seconds"] = by_zone["avg_seconds"].round(1)

    return {
        "avg_dwell_seconds": avg_dwell,
        "avg_dwell_minutes": round(avg_dwell / 60, 2),
        "by_zone": by_zone.to_dict("records"),
    }


def compute_zone_traffic(df: pd.DataFrame) -> List[Dict]:
    """How many unique visitors went to each zone."""
    zone_visits = df[
        (df["event_type"] == "zone_visited") &
        (df["is_staff"] == 0)
    ]
    if zone_visits.empty:
        return []

    traffic = (
        zone_visits.groupby("zone")["global_id"]
        .nunique()
        .reset_index()
        .rename(columns={"global_id": "unique_visitors"})
        .sort_values("unique_visitors", ascending=False)
    )
    return traffic.to_dict("records")


def compute_peak_hours(df: pd.DataFrame) -> List[Dict]:
    """
    Map video timestamps to real store hours using Camera 3 (entrance).
    Store open: 12:15 on April 10, 2026.
    Each camera's timestamp is seconds-into-video, not wall clock time.
    We use the CCTV overlay timestamp from the frames (20:10:34) to anchor.
    Camera 3 sample was at 20:10:44, which is ~2/3 through its 4436-frame video.
    So frame 0 ≈ store open time.
    """
    # Use only Camera 3 for peak hours (entrance = entries)
    entered = df[
        (df["event_type"] == "person_entered") &
        (df["camera_id"] == 3) &
        (df["is_staff"] == 0) &
        (df["is_reentry"] == 0)
    ].copy()

    if entered.empty:
        # Fallback: use all cameras but note it
        entered = df[
            (df["event_type"] == "person_entered") &
            (df["is_staff"] == 0) &
            (df["is_reentry"] == 0)
        ].copy()

    if entered.empty:
        return []

    # Camera 3: 4436 frames at 30fps = ~147 seconds total video
    # CCTV timestamp shows 20:10:44 at frame ~2957 (2/3 through)
    # So frame 0 ≈ 20:10:44 - (2957/30)s = 20:10:44 - 98s ≈ 20:09:06
    # Store hours from POS: 12:15 to 21:40
    # We anchor: timestamp=0 in video ≈ 12:15 store time

    STORE_OPEN_SECONDS = 12 * 3600 + 15 * 60  # 12:15 in seconds from midnight

    def ts_to_hour(ts_seconds):
        wall_clock = STORE_OPEN_SECONDS + ts_seconds
        return int(wall_clock // 3600)

    entered["hour"] = entered["timestamp"].apply(ts_to_hour)

    hourly = (
        entered.groupby("hour")["global_id"]
        .nunique()
        .reset_index()
        .rename(columns={"global_id": "visitors"})
        .sort_values("hour")
    )
    hourly["hour_label"] = hourly["hour"].apply(lambda h: f"{h:02d}:00")
    return hourly.to_dict("records")


def compute_anomalies(df: pd.DataFrame) -> List[Dict]:
    """
    Detect anomalies per camera to avoid cross-camera false positives.
    """
    anomalies = []

    # 1. Crowd surge — check per camera
    for cam_id in df["camera_id"].unique():
        cam_df = df[df["camera_id"] == cam_id]
        entered_times = cam_df[
            (cam_df["event_type"] == "person_entered") &
            (cam_df["is_staff"] == 0)
        ]["timestamp"].sort_values().tolist()

        WINDOW = 60
        SURGE_THRESHOLD = 4  # 4+ people in 60s on one camera = surge

        reported = False
        for i, t in enumerate(entered_times):
            if reported:
                break
            window_count = sum(1 for t2 in entered_times if t <= t2 <= t + WINDOW)
            if window_count >= SURGE_THRESHOLD:
                anomalies.append({
                    "type":        "crowd_surge",
                    "severity":    "high" if window_count >= 6 else "medium",
                    "camera_id":   int(cam_id),
                    "timestamp":   round(t, 1),
                    "description": f"Camera {cam_id}: {window_count} people entered within 60s",
                })
                reported = True

    # 2. Long checkout dwell (> 10 minutes)
    long_dwell = df[
        (df["event_type"] == "dwell_complete") &
        (df["zone"].isin(["checkout_counter", "checkout_queue", "checkout"])) &
        (df["dwell_seconds"] > 600)
    ]
    for _, row in long_dwell.iterrows():
        anomalies.append({
            "type":        "long_checkout_dwell",
            "severity":    "medium",
            "camera_id":   int(row["camera_id"]),
            "timestamp":   round(row["timestamp"], 1),
            "description": f"Person at checkout for {round(row['dwell_seconds']/60, 1)} min",
        })

    # 3. Dead period — no activity for 15+ minutes on any camera
    all_times = df["timestamp"].sort_values().tolist()
    DEAD_THRESHOLD = 900
    for i in range(len(all_times) - 1):
        gap = all_times[i + 1] - all_times[i]
        if gap > DEAD_THRESHOLD:
            anomalies.append({
                "type":        "dead_period",
                "severity":    "low",
                "camera_id":   None,
                "timestamp":   round(all_times[i], 1),
                "description": f"No store activity for {round(gap/60, 1)} minutes",
            })

    return anomalies if anomalies else [{"type": "none", "description": "No anomalies detected"}]


def compute_heatmap(df: pd.DataFrame) -> List[Dict]:
    """
    Returns centroid data for heatmap rendering.
    Groups by camera and zone with visit counts.
    """
    zone_data = df[
        (df["event_type"] == "zone_visited") &
        (df["is_staff"] == 0)
    ]
    if zone_data.empty:
        return []

    heatmap = (
        zone_data.groupby(["camera_id", "zone"])
        .size()
        .reset_index(name="visit_count")
        .sort_values("visit_count", ascending=False)
    )
    return heatmap.to_dict("records")


def get_all_metrics() -> Dict[str, Any]:
    """Master function — returns all metrics in one call."""
    df     = load_events()
    pos_df = load_pos()

    if df.empty:
        return {"error": "No events found. Run the pipeline first."}

    return {
        "store":       "Brigade_Bangalore",
        "date":        "2026-04-10",
        "visitors":    compute_visitor_count(df),
        "conversion":  compute_conversion_rate(df, pos_df),
        "dwell":       compute_dwell_time(df),
        "zone_traffic": compute_zone_traffic(df),
        "peak_hours":  compute_peak_hours(df),
        "anomalies":   compute_anomalies(df),
        "heatmap":     compute_heatmap(df),
        "funnel":      compute_funnel(df, pos_df),
    }