import pandas as pd

from market_dashboard.macro_analytics import (
    correlation_long,
    curve_factor_history,
    latest_macro_moves,
    macro_change_history,
    macro_volatility_history,
    rate_spreads,
    treasury_curve_snapshots,
)


def sample_macro_prices():
    dates = pd.date_range("2025-01-01", periods=260, freq="B")
    rows = []
    for key, label, symbol, start in [
        ("sp500", "S&P 500 (SPY)", "SPY", 100),
        ("nasdaq", "Nasdaq-100 (QQQ)", "QQQ", 120),
        ("gold", "Gold Futures", "GC=F", 200),
    ]:
        for i, day in enumerate(dates):
            value = start + i * 0.5
            rows.append(
                {
                    "date": day,
                    "ticker": symbol,
                    "open": value,
                    "high": value,
                    "low": value,
                    "close": value,
                    "adj_close": value,
                    "volume": 1000,
                    "key": key,
                    "label": label,
                    "category": "Equities" if key != "gold" else "Commodities",
                    "source": "yfinance",
                    "symbol": symbol,
                    "unit": "price",
                    "description": label,
                }
            )
    return pd.DataFrame(rows)


def sample_macro_rates():
    dates = pd.date_range("2025-01-01", periods=260, freq="B")
    specs = [
        ("us3m", "3M Treasury", "DGS3MO", 4.2, 0.25),
        ("us2y", "2Y Treasury", "DGS2", 4.0, 2),
        ("us5y", "5Y Treasury", "DGS5", 4.1, 5),
        ("us10y", "10Y Treasury", "DGS10", 4.4, 10),
        ("us30y", "30Y Treasury", "DGS30", 4.6, 30),
        ("sofr", "SOFR", "SOFR", 4.3, None),
    ]
    rows = []
    for key, label, symbol, start, tenor in specs:
        for i, day in enumerate(dates):
            rows.append(
                {
                    "date": day,
                    "key": key,
                    "label": label,
                    "category": "Rates",
                    "source": "FRED",
                    "symbol": symbol,
                    "unit": "percent",
                    "value": start + i * 0.001,
                    "description": label,
                    "tenor_years": tenor,
                }
            )
    return pd.DataFrame(rows)


def test_latest_macro_moves_uses_return_and_basis_point_units():
    moves = latest_macro_moves(sample_macro_prices(), sample_macro_rates())
    assert {"sp500", "us10y", "sofr"}.issubset(set(moves["key"]))
    assert moves[moves["key"] == "sp500"].iloc[0]["change_unit"] == "return_pct"
    assert moves[moves["key"] == "us10y"].iloc[0]["change_unit"] == "basis_points"


def test_macro_change_history_and_correlations_are_computed():
    changes = macro_change_history(sample_macro_prices(), sample_macro_rates())
    vol = macro_volatility_history(sample_macro_prices(), sample_macro_rates())
    assert not changes.empty
    assert not vol.empty
    assert {"return_vol_annualized", "bp_vol_daily"}.issubset(set(vol["volatility_unit"]))
    correlations = correlation_long(sample_macro_prices(), sample_macro_rates(), windows=[21])
    assert not correlations.empty
    assert correlations["correlation"].between(-1, 1).all()
    assert "Rate Level" in set(correlations["row_label"])
    assert "10Y Treasury" not in set(correlations["row_label"])


def test_treasury_curve_and_spreads_are_computed():
    rates = sample_macro_rates()
    curve = treasury_curve_snapshots(rates)
    spreads = rate_spreads(rates)
    factors = curve_factor_history(rates)
    assert {"Latest", "Yesterday"}.issubset(set(curve["snapshot"]))
    assert {"10Y-2Y", "10Y-3M", "SOFR-3M"}.issubset(set(spreads["spread"]))
    assert {"rate_level", "slope_10y_3m", "curve_curvature_2s5s10s", "sofr"}.issubset(set(factors["key"]))
