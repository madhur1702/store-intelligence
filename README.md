# Store Intelligence System
**Purplle Tech Challenge 2026 — Round 2**

An end-to-end AI-powered store analytics system built from raw CCTV footage.

## Quick Start

```bash
# Clone the repo
git clone https://github.com/YOUR_USERNAME/store-intelligence.git
cd store-intelligence

# Add your video files to data/videos/
# Add POS CSV to data/pos/

# Run with Docker
docker compose up

# OR run locally
pip install -r requirements.txt
python -m pipeline.main         # process videos
uvicorn api.main:app --port 8000  # start API
streamlit run dashboard/app.py    # start dashboard
```

## API Endpoints

| Endpoint | Description |
|---|---|
| GET /health | System health check |
| GET /metrics | All store KPIs |
| GET /funnel | Customer journey funnel |
| GET /zones | Zone traffic |
| GET /anomalies | Detected anomalies |
| GET /heatmap | Zone activity heatmap |
| GET /conversion | Conversion rate |
| GET /dwell | Dwell time by zone |

## Results — Brigade Bangalore (April 10, 2026)

- 👥 Unique visitors detected: 14 (Camera 3 entrance)
- 🛒 Unique buyers (POS): 21
- 💰 Total GMV: ₹44,920
- ⏱️ Avg dwell time: 26 seconds
- 🏆 Top zone: makeup_section

## Architecture

- **Detection:** YOLOv8n + ByteTrack
- **Storage:** SQLite event store
- **API:** FastAPI + Pydantic
- **Dashboard:** Streamlit + Plotly
- **Deployment:** Docker Compose (3 services)

## Documentation

- [DESIGN.md](DESIGN.md) — System architecture
- [CHOICES.md](CHOICES.md) — Engineering trade-offs
