"""Streamlit page: CEX-CEX crypto arbitrage scanner."""
import time
from pathlib import Path

import pandas as pd
import streamlit as st

from arbitrage_bot import ArbitrageScanner

st.set_page_config(page_title="Arbitrage Bot", page_icon=":robot_face:", layout="wide")

st.title(":robot_face: CEX-CEX Crypto Arbitrage Scanner")
st.caption(
    "Tracks cross-exchange spreads using public order books. "
    "No API keys, no live orders — yet."
)

AVAILABLE_EXCHANGES = ["binance", "kraken", "coinbase", "kucoin", "bitfinex", "okx", "bybit", "gateio"]
DEFAULT_SYMBOLS = ["BTC/USDT", "ETH/USDT", "SOL/USDT", "XRP/USDT", "LTC/USDT"]
LOG_PATH = Path(__file__).parent.parent / "data" / "arbitrage_log.csv"

with st.sidebar:
    st.header("Settings")
    exchanges = st.multiselect(
        "Exchanges", AVAILABLE_EXCHANGES,
        default=["binance", "kraken", "kucoin", "okx"],
    )
    symbols_text = st.text_area("Symbols (one per line)", "\n".join(DEFAULT_SYMBOLS))
    symbols = [s.strip() for s in symbols_text.splitlines() if s.strip()]
    min_spread = st.number_input(
        "Min net spread %", min_value=0.0, value=0.10, step=0.05, format="%.2f",
    )
    auto_refresh = st.checkbox("Auto-refresh", value=False)
    refresh_seconds = st.slider("Refresh interval (s)", 5, 120, 15)
    log_results = st.checkbox("Log opportunities to CSV", value=True)
    scan_clicked = st.button("Scan now", type="primary")

placeholder = st.empty()


def run_scan() -> pd.DataFrame:
    if not exchanges or not symbols:
        st.warning("Select at least one exchange and one symbol.")
        return pd.DataFrame()
    scanner = ArbitrageScanner(
        exchanges=exchanges,
        symbols=symbols,
        min_net_spread_pct=min_spread,
    )
    with st.spinner("Fetching order books..."):
        opps = scanner.scan()
    if not opps:
        return pd.DataFrame()
    df = pd.DataFrame([o.to_dict() for o in opps])
    if log_results:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(LOG_PATH, mode="a", header=not LOG_PATH.exists(), index=False)
    return df


def render(df: pd.DataFrame) -> None:
    with placeholder.container():
        if df.empty:
            st.info("No opportunities above threshold on this pass.")
        else:
            top = df.iloc[0]
            c1, c2, c3 = st.columns(3)
            c1.metric("Best net spread", f"{top['net_spread_pct']:.3f}%")
            c2.metric("Pair", top["symbol"])
            c3.metric("Route", f"{top['buy_exchange']} → {top['sell_exchange']}")
            st.dataframe(
                df.style.format({
                    "buy_price": "{:.6f}",
                    "sell_price": "{:.6f}",
                    "gross_spread_pct": "{:.3f}",
                    "net_spread_pct": "{:.3f}",
                    "max_size_base": "{:.6f}",
                    "est_profit_quote": "{:.4f}",
                }),
                use_container_width=True,
            )

        if LOG_PATH.exists():
            with st.expander("Historical log"):
                hist = pd.read_csv(LOG_PATH)
                st.write(f"{len(hist)} opportunities logged")
                st.dataframe(hist.tail(200), use_container_width=True)


if scan_clicked or auto_refresh:
    df = run_scan()
    render(df)
    if auto_refresh:
        time.sleep(refresh_seconds)
        st.rerun()
else:
    placeholder.info("Configure settings in the sidebar and click **Scan now**.")
