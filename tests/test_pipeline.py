from pathlib import Path

import pandas as pd

from market_dashboard.pipeline import compute
from market_dashboard.storage import LocalStore


def test_compute_with_fixture_store(tmp_path: Path):
    store = LocalStore(tmp_path)
    holdings = pd.DataFrame(
        [
            {"index_key": "spy", "index_name": "S&P", "proxy_ticker": "SPY", "ticker": "AAA", "name": "AAA", "sector": "Information Technology", "weight": 0.6},
            {"index_key": "spy", "index_name": "S&P", "proxy_ticker": "SPY", "ticker": "BBB", "name": "BBB", "sector": "Financials", "weight": 0.4},
        ]
    )
    dates = pd.date_range("2024-01-01", periods=260, freq="B")
    prices = pd.DataFrame(
        [
            {"date": day, "ticker": ticker, "open": value, "high": value, "low": value, "close": value, "adj_close": value, "volume": 1000}
            for ticker, base in [("AAA", 100), ("BBB", 50)]
            for value, day in [(base + i, day) for i, day in enumerate(dates)]
        ]
    )
    store.write_frame(store.holdings_path(), holdings)
    store.write_frame(store.prices_path(), prices)
    metadata = compute(store=store)
    assert metadata["holdings_rows"] == 2
    assert store.analytics_path().exists()
