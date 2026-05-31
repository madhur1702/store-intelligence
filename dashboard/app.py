import streamlit as st
import httpx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import os

API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(
    page_title="Store Intelligence — Brigade Bangalore",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Helpers ───────────────────────────────────────────────────────────────────

@st.cache_data(ttl=30)  # refresh every 30 seconds
def fetch(endpoint: str):
    try:
        r = httpx.get(f"{API_URL}{endpoint}", timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"API error on {endpoint}: {e}")
        return None


def metric_card(label, value, delta=None, prefix="", suffix=""):
    formatted = f"{prefix}{value}{suffix}"
    st.metric(label=label, value=formatted, delta=delta)


# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.image("https://upload.wikimedia.org/wikipedia/commons/thumb/4/4e/Purplle_logo.svg/320px-Purplle_logo.svg.png", width=160)
    st.markdown("### Store Intelligence")
    st.markdown("**Store:** Brigade Bangalore")
    st.markdown("**Date:** April 10, 2026")
    st.markdown("**Cameras:** 5 (4 active)")
    st.divider()

    auto_refresh = st.toggle("Auto refresh (30s)", value=False)
    if auto_refresh:
        import time
        time.sleep(30)
        st.rerun()

    if st.button("🔄 Refresh now"):
        st.cache_data.clear()
        st.rerun()

    st.divider()
    health = fetch("/health")
    if health:
        status_color = "🟢" if health["status"] == "ok" else "🔴"
        st.markdown(f"{status_color} **API:** {health['status'].upper()}")
        st.markdown(f"📊 Events in DB: **{health['events_in_db']:,}**")
        st.markdown(f"🧾 POS records: **{health['pos_records']:,}**")


# ── Load data ─────────────────────────────────────────────────────────────────

metrics   = fetch("/metrics")
funnel    = fetch("/funnel")
zones     = fetch("/zones")
anomalies = fetch("/anomalies")
heatmap   = fetch("/heatmap")

if not metrics:
    st.error("Could not load metrics. Make sure the API is running and the pipeline has been executed.")
    st.stop()


# ── Page header ───────────────────────────────────────────────────────────────

st.title("🛍️ Store Intelligence Dashboard")
st.caption(f"Brigade Bangalore · April 10, 2026 · Last updated: {datetime.now().strftime('%H:%M:%S')}")
st.divider()


# ── Row 1: KPI cards ──────────────────────────────────────────────────────────

c = metrics["conversion"]
v = metrics["visitors"]
d = metrics["dwell"]

col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    st.metric("👥 Visitors (CCTV)", v["unique_visitors"],
              help="Unique people detected by entrance camera during video coverage window")
with col2:
    st.metric("🛒 Buyers (Full day)", c["unique_buyers"],
              help="Unique customers from POS data — covers full store operating hours")
with col3:
    st.metric("📈 Conversion Rate", f"{c['conversion_rate_pct']}%",
              help="⚠️ POS covers full day; CCTV covers partial window. Expect >100% until full-day video is available.")
with col4:
    st.metric("💰 Total GMV", f"₹{c['total_gmv']:,.0f}")
with col5:
    st.metric("⏱️ Avg Dwell", f"{d['avg_dwell_seconds']:.0f}s")
    
    
    st.info(
    "ℹ️ **Note on conversion rate:** CCTV videos cover approximately 2.5 hours of store activity. "
    "POS data covers the full operating day (12:15 – 21:40). "
    "Conversion rate will exceed 100% until full-day video coverage is available. "
    "The system is designed to compute true conversion when video coverage matches store hours.",
    icon="ℹ️"
)
st.divider()


# ── Row 2: Funnel + Zone traffic ──────────────────────────────────────────────

col_left, col_right = st.columns([1, 1])

with col_left:
    st.subheader("Customer Journey Funnel")
    if funnel:
        df_funnel = pd.DataFrame(funnel)
        fig = go.Figure(go.Funnel(
            y=df_funnel["stage"],
            x=df_funnel["count"],
            textinfo="value+percent initial",
            marker=dict(color=["#6C3FC5", "#8B5CF6", "#A78BFA", "#C4B5FD"]),
        ))
        fig.update_layout(
            margin=dict(l=10, r=10, t=10, b=10),
            height=320,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(size=13),
        )
        st.plotly_chart(fig, use_container_width=True)

        # Funnel table
        df_funnel["drop_off"] = df_funnel["count"].diff(-1).fillna(0).astype(int)
        st.dataframe(
            df_funnel[["stage", "count", "pct_of_entered", "drop_off"]].rename(columns={
                "stage": "Stage",
                "count": "People",
                "pct_of_entered": "% of entered",
                "drop_off": "Drop-off"
            }),
            hide_index=True,
            use_container_width=True,
        )


with col_right:
    st.subheader("Zone Traffic")
    if zones:
        df_zones = pd.DataFrame(zones)
        fig = px.bar(
            df_zones,
            x="unique_visitors",
            y="zone",
            orientation="h",
            color="unique_visitors",
            color_continuous_scale=["#C4B5FD", "#6C3FC5"],
            labels={"unique_visitors": "Unique Visitors", "zone": "Zone"},
        )
        fig.update_layout(
            margin=dict(l=10, r=10, t=10, b=10),
            height=380,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            showlegend=False,
            coloraxis_showscale=False,
            yaxis=dict(autorange="reversed"),
        )
        st.plotly_chart(fig, use_container_width=True)

st.divider()


# ── Row 3: Dwell time + Heatmap ───────────────────────────────────────────────

col_left2, col_right2 = st.columns([1, 1])

with col_left2:
    st.subheader("Dwell Time by Zone")
    if d["by_zone"]:
        df_dwell = pd.DataFrame(d["by_zone"])
        fig = px.bar(
            df_dwell,
            x="avg_seconds",
            y="zone",
            orientation="h",
            color="avg_seconds",
            color_continuous_scale=["#FDE68A", "#F59E0B", "#B45309"],
            labels={"avg_seconds": "Avg seconds", "zone": "Zone"},
            text="avg_seconds",
        )
        fig.update_traces(texttemplate="%{text:.1f}s", textposition="outside")
        fig.update_layout(
            margin=dict(l=10, r=10, t=10, b=10),
            height=360,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            showlegend=False,
            coloraxis_showscale=False,
            yaxis=dict(autorange="reversed"),
        )
        st.plotly_chart(fig, use_container_width=True)


with col_right2:
    st.subheader("Zone Activity Heatmap")
    if heatmap:
        df_heat = pd.DataFrame(heatmap)
        df_heat["camera_label"] = df_heat["camera_id"].apply(lambda x: f"Cam {x}")
        fig = px.density_heatmap(
            df_heat,
            x="camera_label",
            y="zone",
            z="visit_count",
            color_continuous_scale="Purples",
            labels={"camera_label": "Camera", "zone": "Zone", "visit_count": "Visits"},
        )
        fig.update_layout(
            margin=dict(l=10, r=10, t=10, b=10),
            height=360,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig, use_container_width=True)

st.divider()


# ── Row 4: Anomalies + POS summary ───────────────────────────────────────────

col_a, col_b = st.columns([1, 1])

with col_a:
    st.subheader("⚠️ Anomalies Detected")
    if anomalies:
        for a in anomalies:
            if a["type"] == "none":
                st.success("No anomalies detected")
            elif a.get("severity") == "high":
                st.error(f"🔴 **{a['type'].replace('_',' ').title()}** — {a['description']}")
            elif a.get("severity") == "medium":
                st.warning(f"🟡 **{a['type'].replace('_',' ').title()}** — {a['description']}")
            else:
                st.info(f"🔵 **{a['type'].replace('_',' ').title()}** — {a['description']}")

with col_b:
    st.subheader("🧾 POS Summary")
    c2 = metrics["conversion"]

    pos_data = {
        "Metric": ["Total Invoices", "Unique Buyers", "Total GMV", "Total NMV", "Avg Basket Value"],
        "Value": [
            str(c2["total_invoices"]),
            str(c2["unique_buyers"]),
            f"₹{c2['total_gmv']:,.2f}",
            f"₹{c2['total_nmv']:,.2f}",
            f"₹{c2['avg_basket_value']:,.2f}",
        ]
    }
    st.dataframe(
        pd.DataFrame(pos_data),
        hide_index=True,
        use_container_width=True,
    )

    st.divider()
    st.subheader("📍 Camera Coverage")
    cam_data = {
        "Camera": ["Camera 1", "Camera 2", "Camera 3", "Camera 4", "Camera 5"],
        "Location": ["Skincare shelves", "Main floor wide", "Entrance door", "Stockroom", "POS counter"],
        "Status": ["✅ Active", "✅ Active", "✅ Active", "⚪ Staff only", "✅ Active"],
        "Sessions": [11, 23, 14, 0, 10],
    }
    st.dataframe(pd.DataFrame(cam_data), hide_index=True, use_container_width=True)