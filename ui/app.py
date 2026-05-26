"""Streamlit dashboard — Financial Sentiment Trajectory."""
import os

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
from plotly.subplots import make_subplots

API_BASE = os.getenv("API_BASE", "http://localhost:8000")

st.set_page_config(
    page_title="Financial Sentiment Engine",
    page_icon="📈",
    layout="wide",
)

# ── Header ─────────────────────────────────────────────────────────────────────
st.title("Financial Sentiment Engine")
st.caption("FinBERT (ProsusAI/finbert) · SEC EDGAR · 8-quarter trajectory")

# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("Company Lookup")
    ticker = st.text_input("Ticker symbol", value="AAPL", placeholder="AAPL, MSFT, TSLA…").upper().strip()

    if st.button("Fetch / Re-ingest SEC Filings", type="primary", use_container_width=True):
        with st.spinner(f"Queuing ingestion for {ticker}…"):
            try:
                resp = requests.post(f"{API_BASE}/company/{ticker}/ingest", timeout=10)
                if resp.ok:
                    st.success("Ingestion queued. Check back in ~2 minutes.")
                else:
                    st.error(resp.text)
            except requests.exceptions.ConnectionError:
                st.error("Cannot reach API on port 8000. Is `run_api.sh` running?")

    st.divider()

    # ── Inline text scorer ───────────────────────────────────────────────────
    st.header("Score Any Text")
    custom = st.text_area(
        "Financial text:",
        height=140,
        placeholder="Revenue rose 18% YoY driven by strong enterprise demand…",
    )
    if st.button("Score", use_container_width=True):
        if custom.strip():
            with st.spinner("Scoring…"):
                try:
                    r = requests.post(f"{API_BASE}/score", json={"text": custom}, timeout=60)
                    if r.ok:
                        d = r.json()
                        color = {"bullish": "normal", "bearish": "inverse", "neutral": "off"}
                        st.metric("Label", d["label"].upper())
                        st.metric("Confidence", f"{d['confidence']:.1%}")
                        c1, c2, c3 = st.columns(3)
                        c1.metric("Bullish", f"{d['bullish']:.1%}")
                        c2.metric("Neutral", f"{d['neutral']:.1%}")
                        c3.metric("Bearish", f"{d['bearish']:.1%}")
                        st.caption(f"Chunks analyzed: {d.get('chunks_analyzed', 1)}")
                    else:
                        st.error(r.text)
                except requests.exceptions.ConnectionError:
                    st.error("API unreachable.")
        else:
            st.warning("Enter some text first.")

# ── Main panel: trajectory chart ───────────────────────────────────────────────
st.header(f"Sentiment Trajectory — {ticker}")

try:
    resp = requests.get(f"{API_BASE}/company/{ticker}/sentiment", timeout=10)
except requests.exceptions.ConnectionError:
    st.error("Cannot connect to API on port 8000. Start it with `./run_api.sh`.")
    st.stop()

if resp.status_code == 404:
    st.info(f"No data yet for **{ticker}**. Click 'Fetch / Re-ingest SEC Filings' in the sidebar.")
    st.stop()

if not resp.ok:
    st.error(f"API error {resp.status_code}: {resp.text}")
    st.stop()

payload = resp.json()
df = pd.DataFrame(payload["data"]).sort_values("filed_date").reset_index(drop=True)

if df.empty:
    st.warning("No records returned.")
    st.stop()

# ── KPI row ────────────────────────────────────────────────────────────────────
latest = df.iloc[-1]
prev = df.iloc[-2] if len(df) > 1 else None

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Latest Period", latest["period"])
k2.metric("Sentiment", latest["label"].upper())
k3.metric(
    "Bullish",
    f"{latest['bullish']:.1%}",
    delta=f"{latest['bullish'] - prev['bullish']:+.1%}" if prev is not None else None,
)
k4.metric(
    "Bearish",
    f"{latest['bearish']:.1%}",
    delta=f"{latest['bearish'] - prev['bearish']:+.1%}" if prev is not None else None,
    delta_color="inverse",
)
k5.metric("Filing", latest["form_type"])

st.divider()

# ── Trajectory chart ───────────────────────────────────────────────────────────
COLORS = {"bullish": "#22c55e", "bearish": "#ef4444", "neutral": "#94a3b8"}

fig = make_subplots(
    rows=2,
    cols=1,
    shared_xaxes=True,
    subplot_titles=("Sentiment Scores", "Dominant Label (confidence)"),
    row_heights=[0.65, 0.35],
    vertical_spacing=0.08,
)

for sentiment in ("bullish", "neutral", "bearish"):
    fig.add_trace(
        go.Scatter(
            x=df["period"],
            y=df[sentiment],
            name=sentiment.capitalize(),
            mode="lines+markers",
            line=dict(color=COLORS[sentiment], width=2.5),
            marker=dict(size=7),
            hovertemplate=f"%{{y:.1%}}<extra>{sentiment}</extra>",
        ),
        row=1,
        col=1,
    )

bar_colors = [COLORS.get(lbl, "#94a3b8") for lbl in df["label"]]
fig.add_trace(
    go.Bar(
        x=df["period"],
        y=df["confidence"],
        marker_color=bar_colors,
        name="Confidence",
        hovertemplate="%{y:.1%}<extra>%{x}</extra>",
        showlegend=False,
    ),
    row=2,
    col=1,
)

fig.update_layout(
    height=540,
    hovermode="x unified",
    legend=dict(orientation="h", y=1.06, x=0),
    margin=dict(t=60, b=20),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
)
fig.update_yaxes(tickformat=".0%", row=1, col=1, gridcolor="rgba(128,128,128,0.15)")
fig.update_yaxes(tickformat=".0%", row=2, col=1, gridcolor="rgba(128,128,128,0.15)")
fig.update_xaxes(showgrid=False)

st.plotly_chart(fig, use_container_width=True)

# ── Raw data table ─────────────────────────────────────────────────────────────
with st.expander("Raw data"):
    display_cols = ["period", "form_type", "filed_date", "bullish", "bearish", "neutral", "label", "confidence", "chunks_analyzed"]
    fmt = {c: "{:.1%}" for c in ("bullish", "bearish", "neutral", "confidence")}
    st.dataframe(df[display_cols].style.format(fmt), use_container_width=True)
