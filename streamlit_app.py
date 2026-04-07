"""Twitter Stock Tracker.

Track Twitter/X users who post about stocks, and measure the performance
of each ticker from the moment they posted about it.
"""

from datetime import timedelta
from pathlib import Path

import pandas as pd
import streamlit as st
import yfinance as yf

st.set_page_config(
    page_title="Twitter Stock Tracker",
    page_icon=":bird:",
    layout="wide",
)

DATA_FILE = Path(__file__).parent / "data" / "stock_posts.csv"


@st.cache_data
def load_posts() -> pd.DataFrame:
    df = pd.read_csv(DATA_FILE, parse_dates=["posted_at"])
    return df.sort_values("posted_at", ascending=False).reset_index(drop=True)


@st.cache_data(ttl="1h")
def fetch_history(ticker: str, start, end) -> pd.DataFrame:
    try:
        df = yf.download(
            ticker,
            start=start,
            end=end,
            progress=False,
            auto_adjust=True,
        )
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return df
    except Exception as exc:
        st.warning(f"Failed to fetch {ticker}: {exc}")
        return pd.DataFrame()


def price_on_or_after(hist: pd.DataFrame, when: pd.Timestamp):
    if hist.empty:
        return None
    when = pd.Timestamp(when).tz_localize(None).normalize()
    idx = hist.index.tz_localize(None) if hist.index.tz is not None else hist.index
    mask = idx >= when
    if not mask.any():
        return None
    return float(hist.loc[hist.index[mask][0], "Close"])


def compute_performance(posts: pd.DataFrame, horizon_days: int) -> pd.DataFrame:
    rows = []
    today = pd.Timestamp.utcnow().normalize().tz_localize(None)
    for ticker, group in posts.groupby("ticker"):
        start = group["posted_at"].min() - timedelta(days=2)
        end = min(today, group["posted_at"].max() + timedelta(days=horizon_days + 5))
        hist = fetch_history(ticker, start.date(), end.date())
        for _, row in group.iterrows():
            entry = price_on_or_after(hist, row["posted_at"])
            target_date = row["posted_at"] + timedelta(days=horizon_days)
            exit_price = price_on_or_after(hist, target_date)
            latest = float(hist["Close"].iloc[-1]) if not hist.empty else None
            pct_horizon = (
                (exit_price / entry - 1) * 100
                if entry and exit_price
                else None
            )
            pct_to_date = (
                (latest / entry - 1) * 100 if entry and latest else None
            )
            rows.append(
                {
                    "username": row["username"],
                    "posted_at": row["posted_at"],
                    "ticker": ticker,
                    "sentiment": row.get("sentiment", ""),
                    "tweet": row.get("tweet", ""),
                    "entry_price": entry,
                    f"price_{horizon_days}d": exit_price,
                    f"return_{horizon_days}d_%": pct_horizon,
                    "latest_price": latest,
                    "return_to_date_%": pct_to_date,
                }
            )
    return pd.DataFrame(rows).sort_values("posted_at", ascending=False)


# ------------------------------------------------------------------ UI

st.title(":bird: Twitter Stock Tracker")
st.caption(
    "Track stock calls made by Twitter/X users and see how the tickers "
    "performed from the moment each post went out."
)

posts = load_posts()

with st.sidebar:
    st.header("Filters")
    users = sorted(posts["username"].unique())
    selected_users = st.multiselect("Users", users, default=users)
    tickers = sorted(posts["ticker"].unique())
    selected_tickers = st.multiselect("Tickers", tickers, default=tickers)
    horizon = st.selectbox(
        "Performance horizon (days)", [1, 7, 30, 90, 180], index=2
    )

    st.divider()
    st.subheader("Add a post")
    with st.form("add_post", clear_on_submit=True):
        new_user = st.text_input("Username (without @)")
        new_ticker = st.text_input("Ticker").upper()
        new_date = st.date_input("Date")
        new_time = st.time_input("Time")
        new_sentiment = st.selectbox(
            "Sentiment", ["bullish", "bearish", "neutral"]
        )
        new_tweet = st.text_area("Tweet text")
        if st.form_submit_button("Save"):
            if new_user and new_ticker:
                ts = pd.Timestamp.combine(new_date, new_time)
                new_row = pd.DataFrame(
                    [
                        {
                            "username": new_user,
                            "posted_at": ts,
                            "ticker": new_ticker,
                            "sentiment": new_sentiment,
                            "tweet": new_tweet,
                        }
                    ]
                )
                updated = pd.concat([posts, new_row], ignore_index=True)
                updated.to_csv(DATA_FILE, index=False)
                load_posts.clear()
                st.success(f"Added {new_user} / {new_ticker}")
                st.rerun()
            else:
                st.error("Username and ticker required")

filtered = posts[
    posts["username"].isin(selected_users)
    & posts["ticker"].isin(selected_tickers)
]

if filtered.empty:
    st.info("No posts match your filters.")
    st.stop()

with st.spinner("Fetching market data..."):
    perf = compute_performance(filtered, horizon)

st.header("Posts & performance")
st.dataframe(
    perf,
    use_container_width=True,
    hide_index=True,
    column_config={
        "posted_at": st.column_config.DatetimeColumn("Posted", format="YYYY-MM-DD HH:mm"),
        "entry_price": st.column_config.NumberColumn("Entry $", format="%.2f"),
        f"price_{horizon}d": st.column_config.NumberColumn(
            f"Price +{horizon}d $", format="%.2f"
        ),
        f"return_{horizon}d_%": st.column_config.NumberColumn(
            f"Return {horizon}d %", format="%.2f%%"
        ),
        "latest_price": st.column_config.NumberColumn("Latest $", format="%.2f"),
        "return_to_date_%": st.column_config.NumberColumn(
            "Return to date %", format="%.2f%%"
        ),
    },
)

st.header("Leaderboard by user")
ret_col = f"return_{horizon}d_%"
board = (
    perf.dropna(subset=[ret_col])
    .groupby("username")
    .agg(
        posts=("ticker", "count"),
        avg_return=(ret_col, "mean"),
        best=(ret_col, "max"),
        worst=(ret_col, "min"),
        hit_rate=(ret_col, lambda s: (s > 0).mean() * 100),
    )
    .sort_values("avg_return", ascending=False)
    .reset_index()
)
st.dataframe(
    board,
    use_container_width=True,
    hide_index=True,
    column_config={
        "avg_return": st.column_config.NumberColumn(
            f"Avg {horizon}d return %", format="%.2f%%"
        ),
        "best": st.column_config.NumberColumn("Best %", format="%.2f%%"),
        "worst": st.column_config.NumberColumn("Worst %", format="%.2f%%"),
        "hit_rate": st.column_config.NumberColumn("Hit rate %", format="%.1f%%"),
    },
)

st.header("Price chart")
chart_ticker = st.selectbox("Ticker to chart", sorted(filtered["ticker"].unique()))
ticker_posts = filtered[filtered["ticker"] == chart_ticker]
start = ticker_posts["posted_at"].min() - timedelta(days=10)
end = pd.Timestamp.utcnow().normalize().tz_localize(None)
hist = fetch_history(chart_ticker, start.date(), end.date())
if not hist.empty:
    st.line_chart(hist["Close"])
    st.caption("Post timestamps:")
    st.write(
        ticker_posts[["username", "posted_at", "sentiment", "tweet"]].reset_index(
            drop=True
        )
    )
else:
    st.info("No price data available.")
