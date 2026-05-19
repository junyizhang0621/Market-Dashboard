# Macro Cross-Asset Dashboard

Local end-of-day monitoring for equities, rates, commodities, and crypto. The dashboard focuses on macro price movement, Treasury curve changes, SOFR, and cross-asset correlations.

This is a research dashboard, not trading advice. It uses free/low-cost daily data by default and keeps the provider layer replaceable for future paid APIs.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Run

Refresh macro prices and rates:

```powershell
python -m market_dashboard refresh
```

The default macro refresh uses a 10-year lookback. You can override it:

```powershell
python -m market_dashboard refresh --lookback-years 5
```

Compute analytics:

```powershell
python -m market_dashboard compute --date latest
```

Launch the dashboard:

```powershell
python -m market_dashboard app
```

## Data

The app stores local data under `data/`:

- `data/inputs/`: optional legacy portfolio holdings CSV files.
- `data/raw/`: raw or downloaded market data.
- `data/processed/`: normalized holdings and price parquet files.
- `data/analytics/`: dashboard-ready analytics.
- `data/logs/`: run logs.

Macro files:

- `data/processed/macro_prices.parquet`: yfinance daily OHLCV for SPY, QQQ, gold, silver, oil, and Bitcoin proxies.
- `data/processed/macro_rates.parquet`: FRED daily Treasury and SOFR rates.
- `data/analytics/macro_latest.parquet`: dashboard-ready macro analytics.
- `data/analytics/macro_metadata.json`: source, row count, date range, and file metadata.

## Macro Analytics

The main correlation view compares price assets with compact rate factors instead of every Treasury tenor:

- `Rate Level`: average of 2Y, 5Y, 10Y, and 30Y yields.
- `10Y-3M Slope`: long rate minus 3-month Treasury rate.
- `10Y-2Y Slope`: classic 2s10s curve slope.
- `2s5s10s Curvature`: belly-versus-wings curve shape.
- `SOFR`: overnight secured financing rate.

Dashboard charts include lookback toggles such as `3D`, `MTD`, `YTD`, `3Y`, `5Y`, `10Y`, and `Max`. The main views emphasize cumulative return, daily changes, and rolling volatility over absolute price levels. Curve factors are normalized as z-scores in the Rates Curve page so level, slope, curvature, and SOFR can be compared on one chart.

Legacy optional holdings CSV files:

- `data/inputs/spy_holdings.csv`
- `data/inputs/qqq_holdings.csv`

Expected columns are flexible, but these names work best: `ticker`, `name`, `sector`, `weight`. If local holdings files are absent, v1 uses a small built-in seed universe so the pipeline and dashboard still run.

## Plan Log

The living implementation log is in `docs/plan-log.md`.

## Legacy Portfolio Mode

The v1 portfolio prototype is still available:

```powershell
python -m market_dashboard refresh --mode portfolio --universe all
python -m market_dashboard compute --mode portfolio --date latest
```
