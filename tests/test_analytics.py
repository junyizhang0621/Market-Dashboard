import pandas as pd

from market_dashboard.analytics import (
    breadth_metrics,
    daily_returns,
    effective_number_of_bets,
    normalize_weights,
    risk_contribution,
)


def sample_prices():
    dates = pd.date_range("2024-01-01", periods=260, freq="B")
    rows = []
    for ticker, start in [("AAA", 100), ("BBB", 50), ("CCC", 30)]:
        for i, day in enumerate(dates):
            rows.append({"date": day, "ticker": ticker, "adj_close": start + i * (1 + len(ticker) / 10), "close": start + i})
    return pd.DataFrame(rows)


def sample_holdings():
    return pd.DataFrame(
        [
            {"index_key": "idx", "ticker": "AAA", "name": "AAA", "sector": "Tech", "weight": 60},
            {"index_key": "idx", "ticker": "BBB", "name": "BBB", "sector": "Health", "weight": 30},
            {"index_key": "idx", "ticker": "CCC", "name": "CCC", "sector": "Finance", "weight": 10},
        ]
    )


def test_normalize_weights_sums_to_one():
    normalized = normalize_weights(sample_holdings())
    assert round(normalized["weight"].sum(), 6) == 1


def test_daily_returns_and_breadth_are_computed():
    returns = daily_returns(sample_prices())
    assert {"AAA", "BBB", "CCC"}.issubset(returns.columns)
    breadth = breadth_metrics(sample_prices())
    assert "pct_above_20dma" in set(breadth["metric"])


def test_risk_contribution_and_enb_are_computed():
    returns = daily_returns(sample_prices())
    risk = risk_contribution(returns, sample_holdings())
    assert not risk.empty
    assert round(risk["risk_contribution"].sum(), 6) == 1
    enb = effective_number_of_bets(risk)
    assert enb.loc[0, "effective_number_of_bets"] > 0
