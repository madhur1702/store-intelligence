from fastapi import APIRouter, HTTPException
from api.metrics import (
    get_all_metrics, load_events, load_pos,
    compute_visitor_count, compute_conversion_rate,
    compute_funnel, compute_dwell_time, compute_zone_traffic,
    compute_peak_hours, compute_anomalies, compute_heatmap,
)
from api.models import (
    MetricsResponse, HealthResponse, FunnelStage,
    Anomaly, HeatmapPoint, ZoneTraffic, PeakHour,
)
from typing import List, Dict, Any

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health_check():
    try:
        df     = load_events()
        pos_df = load_pos()
        return HealthResponse(
            status="ok",
            events_in_db=len(df),
            pos_records=len(pos_df),
            message="Pipeline data available" if len(df) > 0 else "No events yet — run pipeline first",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics", response_model=MetricsResponse)
def get_metrics():
    """
    Master endpoint — returns all store intelligence metrics.
    Includes visitor counts, conversion rate, dwell time,
    zone traffic, peak hours, anomalies, heatmap, and funnel.
    """
    try:
        data = get_all_metrics()
        if "error" in data:
            raise HTTPException(status_code=503, detail=data["error"])
        return data
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/funnel", response_model=List[FunnelStage])
def get_funnel():
    """
    Customer journey funnel:
    Entered → Browsed → Near checkout → Purchased
    """
    try:
        df     = load_events()
        pos_df = load_pos()
        if df.empty:
            raise HTTPException(status_code=503, detail="No events in database")
        return compute_funnel(df, pos_df)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/zones", response_model=List[ZoneTraffic])
def get_zones():
    """Zone-level traffic — unique visitors per zone."""
    try:
        df = load_events()
        if df.empty:
            raise HTTPException(status_code=503, detail="No events in database")
        return compute_zone_traffic(df)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/anomalies", response_model=List[Anomaly])
def get_anomalies():
    """
    Detected anomalies: crowd surges, long checkout dwell, dead periods.
    """
    try:
        df = load_events()
        if df.empty:
            raise HTTPException(status_code=503, detail="No events in database")
        return compute_anomalies(df)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/heatmap", response_model=List[HeatmapPoint])
def get_heatmap():
    """Visit counts per camera per zone — use for heatmap rendering."""
    try:
        df = load_events()
        if df.empty:
            raise HTTPException(status_code=503, detail="No events in database")
        return compute_heatmap(df)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/conversion")
def get_conversion() -> Dict[str, Any]:
    """Conversion rate and POS summary."""
    try:
        df     = load_events()
        pos_df = load_pos()
        if df.empty:
            raise HTTPException(status_code=503, detail="No events in database")
        return compute_conversion_rate(df, pos_df)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/dwell")
def get_dwell() -> Dict[str, Any]:
    """Average dwell time overall and per zone."""
    try:
        df = load_events()
        if df.empty:
            raise HTTPException(status_code=503, detail="No events in database")
        return compute_dwell_time(df)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/peak-hours", response_model=List[PeakHour])
def get_peak_hours():
    """Visitor count per hour of store operating day."""
    try:
        df = load_events()
        if df.empty:
            raise HTTPException(status_code=503, detail="No events in database")
        return compute_peak_hours(df)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))