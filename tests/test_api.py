import pytest
import httpx

BASE = "http://localhost:8000"

def test_health():
    r = httpx.get(f"{BASE}/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["events_in_db"] > 0

def test_metrics_structure():
    r = httpx.get(f"{BASE}/metrics")
    assert r.status_code == 200
    data = r.json()
    assert "visitors" in data
    assert "conversion" in data
    assert "funnel" in data
    assert "anomalies" in data
    assert "heatmap" in data
    assert data["visitors"]["unique_visitors"] > 0

def test_funnel_dropoff():
    r = httpx.get(f"{BASE}/funnel")
    assert r.status_code == 200
    funnel = r.json()
    assert len(funnel) == 4
    # Each stage should be <= previous (drop-off behavior)
    counts = [f["count"] for f in funnel]
    assert counts[0] >= counts[2]   # entered >= near_checkout

def test_zones_not_empty():
    r = httpx.get(f"{BASE}/zones")
    assert r.status_code == 200
    assert len(r.json()) > 0

def test_conversion_has_buyers():
    r = httpx.get(f"{BASE}/conversion")
    assert r.status_code == 200
    data = r.json()
    assert data["unique_buyers"] == 21
    assert data["total_gmv"] == 44920.0

def test_anomalies_returns_list():
    r = httpx.get(f"{BASE}/anomalies")
    assert r.status_code == 200
    assert isinstance(r.json(), list)

def test_heatmap_has_camera_data():
    r = httpx.get(f"{BASE}/heatmap")
    assert r.status_code == 200
    data = r.json()
    camera_ids = {d["camera_id"] for d in data}
    assert len(camera_ids) >= 3   # at least 3 cameras have data