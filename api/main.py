from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response
from api.routes import router
import time
import logging

# ── Logging setup ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger("store-intelligence")

# ── Prometheus metrics ────────────────────────────────────────────────────────
REQUEST_COUNT   = Counter("api_requests_total", "Total API requests", ["endpoint", "method"])
REQUEST_LATENCY = Histogram("api_request_latency_seconds", "API latency", ["endpoint"])

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Store Intelligence API",
    description="Real-time retail analytics from CCTV — Purplle Brigade Bangalore",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def track_metrics(request, call_next):
    start  = time.time()
    response = await call_next(request)
    latency  = time.time() - start

    endpoint = request.url.path
    REQUEST_COUNT.labels(endpoint=endpoint, method=request.method).inc()
    REQUEST_LATENCY.labels(endpoint=endpoint).observe(latency)

    logger.info(f"{request.method} {endpoint} → {response.status_code} ({latency:.3f}s)")
    return response


@app.get("/prometheus", include_in_schema=False)
def prometheus_metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# Include all routes
app.include_router(router)