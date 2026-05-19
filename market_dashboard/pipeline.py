from __future__ import annotations

import json
from datetime import date, timedelta

import pandas as pd

from .analytics import (
    breadth_metrics,
    correlation_clusters,
    daily_returns,
    drawdowns,
    effective_number_of_bets,
    portfolio_returns,
    risk_contribution,
    stress_scenarios,
)
from .config import DEFAULT_LOOKBACK_YEARS, DEFAULT_MACRO_LOOKBACK_YEARS, MACRO_PRICE_ASSETS, MACRO_RATE_SERIES, UNIVERSES
from .macro_analytics import (
    correlation_long,
    curve_factor_history,
    latest_macro_moves,
    macro_change_history,
    macro_levels,
    macro_volatility_history,
    price_drawdowns,
    rate_spreads,
    rolling_pair_correlations,
    source_summary,
    treasury_curve_daily_change,
    treasury_curve_snapshots,
)
from .providers import FredRateProvider, HoldingsProvider, YFinancePriceProvider
from .storage import LocalStore


def refresh(universe: str = "all", lookback_years: int = DEFAULT_LOOKBACK_YEARS, store: LocalStore | None = None) -> dict:
    store = store or LocalStore()
    universe_keys = list(UNIVERSES) if universe == "all" else [universe]
    holdings_provider = HoldingsProvider()
    holdings = pd.concat([holdings_provider.get_holdings(key) for key in universe_keys], ignore_index=True)
    store.write_frame(store.holdings_path(), holdings)

    tickers = sorted(set(holdings["ticker"]).union({UNIVERSES[key].proxy_ticker for key in universe_keys}))
    end = date.today() + timedelta(days=1)
    start = date.today() - timedelta(days=365 * lookback_years)
    prices = YFinancePriceProvider().get_daily_prices(tickers, start, end)
    store.write_frame(store.prices_path(), prices)
    store.log(f"refresh universe={universe} holdings={len(holdings)} prices={len(prices)}")
    return {"holdings_rows": len(holdings), "price_rows": len(prices), "tickers": len(tickers)}


def compute(as_of: str = "latest", store: LocalStore | None = None) -> dict:
    store = store or LocalStore()
    holdings = store.read_frame(store.holdings_path())
    prices = store.read_frame(store.prices_path())
    if holdings.empty or prices.empty:
        raise RuntimeError("Missing holdings or prices. Run refresh first.")

    returns = daily_returns(prices)
    port_returns = portfolio_returns(returns, holdings)
    risk = risk_contribution(returns, holdings)
    enb = effective_number_of_bets(risk)
    clusters = correlation_clusters(returns, holdings)
    breadth = breadth_metrics(prices)
    stress = stress_scenarios(holdings, risk)
    dds = drawdowns(returns)

    analytics = {
        "holdings": holdings,
        "prices": prices,
        "portfolio_returns": port_returns,
        "risk": risk,
        "effective_bets": enb,
        "clusters": clusters,
        "breadth": breadth,
        "stress": stress,
        "drawdowns": dds.reset_index().melt(id_vars="date", var_name="ticker", value_name="drawdown") if not dds.empty else pd.DataFrame(),
    }
    combined = []
    for name, frame in analytics.items():
        frame = frame.copy()
        frame["_table"] = name
        combined.append(frame.astype({"_table": "string"}))
    latest = pd.concat(combined, ignore_index=True, sort=False)
    store.write_frame(store.analytics_path(), latest)

    metadata = {
        "as_of": as_of,
        "latest_price_date": str(pd.to_datetime(prices["date"]).max().date()),
        "holdings_rows": int(len(holdings)),
        "price_rows": int(len(prices)),
        "computed_tables": sorted(analytics),
    }
    store.metadata_path().write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    store.log(f"compute as_of={as_of} tables={len(analytics)}")
    return metadata


def refresh_macro(lookback_years: int = DEFAULT_MACRO_LOOKBACK_YEARS, store: LocalStore | None = None) -> dict:
    store = store or LocalStore()
    end = date.today() + timedelta(days=1)
    start = date.today() - timedelta(days=365 * lookback_years)

    price_configs = list(MACRO_PRICE_ASSETS.values())
    prices = YFinancePriceProvider().get_daily_prices([config.symbol for config in price_configs], start, end)
    price_meta = pd.DataFrame(
        [
            {
                "key": config.key,
                "label": config.label,
                "category": config.category,
                "source": config.source,
                "symbol": config.symbol,
                "unit": config.unit,
                "description": config.description,
            }
            for config in price_configs
        ]
    )
    if not prices.empty:
        prices = prices.merge(price_meta, left_on="ticker", right_on="symbol", how="left")
        prices = prices.dropna(subset=["key"])

    rates = FredRateProvider().get_daily_rates(list(MACRO_RATE_SERIES.values()), start, end)

    store.write_frame(store.macro_prices_path(), prices)
    store.write_frame(store.macro_rates_path(), rates)
    store.log(f"macro_refresh prices={len(prices)} rates={len(rates)}")
    return {
        "price_rows": int(len(prices)),
        "rate_rows": int(len(rates)),
        "price_series": int(prices["key"].nunique()) if not prices.empty else 0,
        "rate_series": int(rates["key"].nunique()) if not rates.empty else 0,
    }


def compute_macro(as_of: str = "latest", store: LocalStore | None = None) -> dict:
    store = store or LocalStore()
    prices = store.read_frame(store.macro_prices_path())
    rates = store.read_frame(store.macro_rates_path())
    if prices.empty and rates.empty:
        raise RuntimeError("Missing macro prices and rates. Run refresh first.")

    analytics = {
        "macro_levels": macro_levels(prices, rates),
        "macro_moves": latest_macro_moves(prices, rates),
        "macro_changes": macro_change_history(prices, rates),
        "macro_volatility": macro_volatility_history(prices, rates),
        "curve_factors": curve_factor_history(rates),
        "correlations": correlation_long(prices, rates),
        "rolling_correlations": rolling_pair_correlations(prices, rates),
        "treasury_curve": treasury_curve_snapshots(rates),
        "treasury_curve_change": treasury_curve_daily_change(rates),
        "rate_spreads": rate_spreads(rates),
        "drawdowns": price_drawdowns(prices),
        "source_summary": source_summary(prices, rates),
    }

    combined = []
    for name, frame in analytics.items():
        if frame.empty:
            continue
        frame = frame.copy()
        frame["_table"] = name
        combined.append(frame.astype({"_table": "string"}))
    if not combined:
        raise RuntimeError("Macro analytics produced no tables.")
    latest = pd.concat(combined, ignore_index=True, sort=False)
    store.write_frame(store.macro_analytics_path(), latest)

    summary = analytics["source_summary"]
    latest_dates = pd.to_datetime(summary["latest_date"]) if not summary.empty else pd.Series(dtype="datetime64[ns]")
    earliest_dates = pd.to_datetime(summary["earliest_date"]) if not summary.empty else pd.Series(dtype="datetime64[ns]")
    metadata = {
        "as_of": as_of,
        "dashboard": "macro",
        "earliest_date": str(earliest_dates.min().date()) if not earliest_dates.empty else None,
        "latest_date": str(latest_dates.max().date()) if not latest_dates.empty else None,
        "price_rows": int(len(prices)),
        "rate_rows": int(len(rates)),
        "series_count": int(summary["key"].nunique()) if not summary.empty else 0,
        "computed_tables": sorted(analytics),
        "files": {
            "prices": str(store.macro_prices_path()),
            "rates": str(store.macro_rates_path()),
            "analytics": str(store.macro_analytics_path()),
            "metadata": str(store.macro_metadata_path()),
        },
        "stress_testing": "Deferred to a future iteration.",
    }
    store.macro_metadata_path().write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    store.log(f"macro_compute as_of={as_of} tables={len(analytics)}")
    return metadata
