"""Streamlit page: analytics over logged arbitrage opportunities.

Reads data/arbitrage_log.csv (produced by the scanner page) and surfaces
which pair/route combinations show a persistent edge.
"""
from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Arbitrage Analytics", page_icon=":bar_chart:", layout="wide")

st.title(":bar_chart: Arbitrage Log Analytics")
st.caption("Find which pairs and routes actually show a persistent edge.")

LOG_PATH = Path(__file__).parent.parent / "data" / "arbitrage_log.csv"

if not LOG_PATH.exists():
    st.warning(
        f"No log file found at `{LOG_PATH}`. Run the scanner page with "
        "**Log opportunities to CSV** enabled first."
    )
    st.stop()


@st.cache_data(ttl=30)
def load_log(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    df = df.dropna(subset=["timestamp"])
    df["route"] = df["buy_exchange"] + " → " + df["sell_exchange"]
    df["hour_utc"] = df["timestamp"].dt.hour
    df["date"] = df["timestamp"].dt.date
    return df


df = load_log(LOG_PATH)

if df.empty:
    st.info("Log is empty.")
    st.stop()

# --- Filters --------------------------------------------------------------
with st.sidebar:
    st.header("Filters")
    min_ts, max_ts = df["timestamp"].min(), df["timestamp"].max()
    date_range = st.date_input(
        "Date range",
        value=(min_ts.date(), max_ts.date()),
        min_value=min_ts.date(),
        max_value=max_ts.date(),
    )
    symbols = st.multiselect("Symbols", sorted(df["symbol"].unique()))
    routes = st.multiselect("Routes", sorted(df["route"].unique()))
    min_net = st.number_input("Min net spread %", value=0.0, step=0.05, format="%.2f")

mask = pd.Series(True, index=df.index)
if isinstance(date_range, tuple) and len(date_range) == 2:
    start, end = date_range
    mask &= (df["timestamp"].dt.date >= start) & (df["timestamp"].dt.date <= end)
if symbols:
    mask &= df["symbol"].isin(symbols)
if routes:
    mask &= df["route"].isin(routes)
mask &= df["net_spread_pct"] >= min_net

f = df[mask]

# --- Headline metrics -----------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total opportunities", f"{len(f):,}")
c2.metric("Unique pairs", f["symbol"].nunique())
c3.metric("Unique routes", f["route"].nunique())
c4.metric(
    "Median net spread",
    f"{f['net_spread_pct'].median():.3f}%" if len(f) else "—",
)

if f.empty:
    st.info("No rows match the current filters.")
    st.stop()

# --- Per-pair leaderboard -------------------------------------------------
st.subheader("Pairs ranked by edge")
pair_stats = (
    f.groupby("symbol")
    .agg(
        count=("net_spread_pct", "size"),
        median_net_pct=("net_spread_pct", "median"),
        p90_net_pct=("net_spread_pct", lambda s: s.quantile(0.9)),
        max_net_pct=("net_spread_pct", "max"),
        avg_size_base=("max_size_base", "mean"),
        avg_profit_quote=("est_profit_quote", "mean"),
    )
    .sort_values("median_net_pct", ascending=False)
    .reset_index()
)
st.dataframe(
    pair_stats.style.format({
        "median_net_pct": "{:.3f}",
        "p90_net_pct": "{:.3f}",
        "max_net_pct": "{:.3f}",
        "avg_size_base": "{:.4f}",
        "avg_profit_quote": "{:.4f}",
    }),
    use_container_width=True,
)

# --- Per-route leaderboard ------------------------------------------------
st.subheader("Routes ranked by edge")
route_stats = (
    f.groupby("route")
    .agg(
        count=("net_spread_pct", "size"),
        median_net_pct=("net_spread_pct", "median"),
        p90_net_pct=("net_spread_pct", lambda s: s.quantile(0.9)),
        total_profit_quote=("est_profit_quote", "sum"),
    )
    .sort_values("total_profit_quote", ascending=False)
    .reset_index()
)
st.dataframe(
    route_stats.style.format({
        "median_net_pct": "{:.3f}",
        "p90_net_pct": "{:.3f}",
        "total_profit_quote": "{:.2f}",
    }),
    use_container_width=True,
)

# --- Time-of-day pattern --------------------------------------------------
st.subheader("Time-of-day pattern (UTC)")
hourly = (
    f.groupby("hour_utc")
    .agg(count=("net_spread_pct", "size"), median_net_pct=("net_spread_pct", "median"))
    .reindex(range(24), fill_value=0)
)
col_a, col_b = st.columns(2)
with col_a:
    st.caption("Opportunities per hour")
    st.bar_chart(hourly["count"])
with col_b:
    st.caption("Median net spread % per hour")
    st.bar_chart(hourly["median_net_pct"])

# --- Spread distribution --------------------------------------------------
st.subheader("Net spread distribution")
bins = pd.cut(
    f["net_spread_pct"],
    bins=[-1, 0.1, 0.2, 0.3, 0.5, 1.0, 2.0, 5.0, 100],
    labels=["<0.1", "0.1–0.2", "0.2–0.3", "0.3–0.5", "0.5–1", "1–2", "2–5", ">5"],
)
st.bar_chart(bins.value_counts().sort_index())

# --- Daily trend ----------------------------------------------------------
st.subheader("Daily count and median net spread")
daily = (
    f.groupby("date")
    .agg(count=("net_spread_pct", "size"), median_net_pct=("net_spread_pct", "median"))
)
st.line_chart(daily)

with st.expander("Raw filtered rows"):
    st.dataframe(f.sort_values("timestamp", ascending=False).head(500), use_container_width=True)
