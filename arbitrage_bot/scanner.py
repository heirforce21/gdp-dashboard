"""CEX-CEX cryptocurrency arbitrage scanner.

Uses ccxt's public REST endpoints (no API keys needed) to fetch order book
tops from multiple exchanges and identify cross-exchange spread opportunities.

Trading is intentionally NOT wired up yet — this module only tracks and
reports opportunities. When a profitable strategy is identified, plug
credentials into `ArbitrageScanner.execute` (currently a stub).
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Iterable

import ccxt


# Default per-exchange taker fees (fraction). Override via constructor if you
# have a VIP/maker tier. These are conservative defaults as of 2024-2025.
DEFAULT_FEES: dict[str, float] = {
    "binance": 0.001,
    "kraken": 0.0026,
    "coinbase": 0.006,
    "kucoin": 0.001,
    "bitfinex": 0.002,
    "okx": 0.001,
    "bybit": 0.001,
    "gateio": 0.002,
}


@dataclass
class Opportunity:
    symbol: str
    buy_exchange: str
    sell_exchange: str
    buy_price: float          # ask on buy venue
    sell_price: float         # bid on sell venue
    gross_spread_pct: float   # before fees
    net_spread_pct: float     # after taker fees on both legs
    max_size_base: float      # min(top-of-book sizes)
    est_profit_quote: float   # net_spread * notional
    timestamp: str

    def to_dict(self) -> dict:
        return asdict(self)


class ArbitrageScanner:
    """Scan multiple exchanges for cross-venue arbitrage on shared symbols."""

    def __init__(
        self,
        exchanges: Iterable[str],
        symbols: Iterable[str],
        fees: dict[str, float] | None = None,
        min_net_spread_pct: float = 0.1,
        request_timeout_ms: int = 10_000,
    ) -> None:
        self.symbols = list(symbols)
        self.min_net_spread_pct = min_net_spread_pct
        self.fees = {**DEFAULT_FEES, **(fees or {})}
        self.exchanges: dict[str, ccxt.Exchange] = {}
        for name in exchanges:
            if not hasattr(ccxt, name):
                raise ValueError(f"Unknown ccxt exchange: {name}")
            klass = getattr(ccxt, name)
            self.exchanges[name] = klass({
                "enableRateLimit": True,
                "timeout": request_timeout_ms,
            })

    def _fetch_top(self, ex_name: str, symbol: str) -> tuple[float, float, float, float] | None:
        """Return (bid, bid_size, ask, ask_size) or None on failure / missing market."""
        ex = self.exchanges[ex_name]
        try:
            # Lazy-load markets once per exchange.
            if not ex.markets:
                ex.load_markets()
            if symbol not in ex.markets:
                return None
            ob = ex.fetch_order_book(symbol, limit=5)
            if not ob.get("bids") or not ob.get("asks"):
                return None
            bid, bid_size = ob["bids"][0][0], ob["bids"][0][1]
            ask, ask_size = ob["asks"][0][0], ob["asks"][0][1]
            return float(bid), float(bid_size), float(ask), float(ask_size)
        except Exception:
            return None

    def scan(self) -> list[Opportunity]:
        """Single pass: fetch books and return opportunities above the threshold."""
        opportunities: list[Opportunity] = []
        now = datetime.now(timezone.utc).isoformat()

        for symbol in self.symbols:
            books: dict[str, tuple[float, float, float, float]] = {}
            for ex_name in self.exchanges:
                top = self._fetch_top(ex_name, symbol)
                if top is not None:
                    books[ex_name] = top

            names = list(books.keys())
            for i in range(len(names)):
                for j in range(len(names)):
                    if i == j:
                        continue
                    buy_ex, sell_ex = names[i], names[j]
                    _, _, buy_ask, buy_ask_sz = books[buy_ex]
                    sell_bid, sell_bid_sz, _, _ = books[sell_ex]
                    if buy_ask <= 0 or sell_bid <= 0:
                        continue
                    gross = (sell_bid - buy_ask) / buy_ask * 100.0
                    fee_pct = (self.fees.get(buy_ex, 0.002) + self.fees.get(sell_ex, 0.002)) * 100.0
                    net = gross - fee_pct
                    if net < self.min_net_spread_pct:
                        continue
                    size = min(buy_ask_sz, sell_bid_sz)
                    profit = size * (sell_bid - buy_ask) - size * (
                        buy_ask * self.fees.get(buy_ex, 0.002)
                        + sell_bid * self.fees.get(sell_ex, 0.002)
                    )
                    opportunities.append(Opportunity(
                        symbol=symbol,
                        buy_exchange=buy_ex,
                        sell_exchange=sell_ex,
                        buy_price=buy_ask,
                        sell_price=sell_bid,
                        gross_spread_pct=gross,
                        net_spread_pct=net,
                        max_size_base=size,
                        est_profit_quote=profit,
                        timestamp=now,
                    ))

        opportunities.sort(key=lambda o: o.net_spread_pct, reverse=True)
        return opportunities

    def execute(self, opp: Opportunity, size_base: float) -> dict:
        """Stub for live trading. Wire in API keys + safety checks before using.

        Required before going live:
          - Authenticated ccxt clients (apiKey/secret per exchange)
          - Pre-funded balances on both venues (no on-chain transfer in the loop)
          - Latency check + re-quote right before sending orders
          - Position/risk limits and a kill switch
        """
        raise NotImplementedError(
            "Live execution is disabled. Track opportunities first, then enable "
            "after validating a strategy."
        )
