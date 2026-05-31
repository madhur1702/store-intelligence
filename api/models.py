from pydantic import BaseModel
from typing import List, Optional, Any, Dict

class VisitorStats(BaseModel):
    unique_visitors: int
    reentries: int
    total_entry_events: int
    total_sessions: int
    count_source: str

class ConversionStats(BaseModel):
    unique_visitors: int
    unique_buyers: int
    conversion_rate_pct: float
    total_invoices: int
    total_gmv: float
    total_nmv: float
    avg_basket_value: float

class DwellZone(BaseModel):
    zone: str
    avg_seconds: float
    visits: int

class DwellStats(BaseModel):
    avg_dwell_seconds: float
    avg_dwell_minutes: float
    by_zone: List[DwellZone]

class ZoneTraffic(BaseModel):
    zone: str
    unique_visitors: int

class PeakHour(BaseModel):
    hour: int
    visitors: int
    hour_label: str

class Anomaly(BaseModel):
    type: str
    severity: Optional[str] = None
    camera_id: Optional[int] = None
    timestamp: Optional[float] = None
    description: str

class HeatmapPoint(BaseModel):
    camera_id: int
    zone: str
    visit_count: int

class FunnelStage(BaseModel):
    stage: str
    count: int
    pct_of_entered: float

class MetricsResponse(BaseModel):
    store: str
    date: str
    visitors: VisitorStats
    conversion: ConversionStats
    dwell: DwellStats
    zone_traffic: List[ZoneTraffic]
    peak_hours: List[PeakHour]
    anomalies: List[Anomaly]
    heatmap: List[HeatmapPoint]
    funnel: List[FunnelStage]

class HealthResponse(BaseModel):
    status: str
    events_in_db: int
    pos_records: int
    message: str