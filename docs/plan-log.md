# Plan Log

## v1 - Daily Index Risk Dashboard

Date: 2026-05-19

### Goal

Build a local Streamlit dashboard for end-of-day monitoring of S&P 500 and Nasdaq-100 proxy portfolios, using SPY and QQQ holdings as practical index-weight proxies.

### Decisions

- Start with daily after-close data, not live streaming.
- Use SPY and QQQ proxy holdings for v1.
- Use free/low-cost data first, with a provider interface that can later support Alpha Vantage, Tiingo, Polygon, FMP, Nasdaq Data Link, or broker feeds.
- Store data locally under `data/`.
- Keep the plan log as Markdown at `docs/plan-log.md`.

### v1 Milestones

- Scaffold Python package, CLI, Streamlit app, docs, and tests.
- Implement local holdings fallback plus `yfinance` daily adjusted price provider.
- Compute concentration, risk contribution, effective number of bets, clustering, breadth, drawdown, and stress scenarios.
- Render Overview, Concentration, Stress, Factors/Breadth, and Data Health views.

### Open Questions

- Whether to replace proxy ETF holdings with licensed official index constituent data.
- Which paid provider should become the production source if free EOD data is too brittle.
- Whether future versions should add scheduled background refresh or cloud hosting.

### Future Versions

- v1.1: Add official provider adapters and richer holdings ingestion.
- v1.2: Add scheduled local refresh and email/Slack alerts.
- v2: Add intraday snapshots or WebSocket streaming.

## v2 - Macro Cross-Asset Dashboard

Date: 2026-05-19

### Goal

Pivot the dashboard from index constituent concentration to macro cross-asset monitoring across equities, Treasury rates, SOFR, commodities, and Bitcoin.

### Decisions

- Use SPY and QQQ as equity-market proxies, not holdings portfolios.
- Treat SOFR as the requested short-rate series.
- Use yfinance for market prices and FRED for Treasury/SOFR rates.
- Store macro data separately from v1 portfolio data.
- Defer stress testing until macro scenario definitions are clearer.

### v2 Milestones

- Add macro asset registry for equities, rates, gold, silver, oil, and Bitcoin.
- Add FRED rate ingestion and macro refresh/compute commands.
- Add macro analytics for daily moves, rolling correlations, Treasury curve snapshots, rate spreads, drawdowns, and data health.
- Replace the default Streamlit dashboard with Overview, Correlation, Rates Curve, Asset Detail, and Data Health pages.

### Open Questions

- Whether commodity proxies should stay futures (`GC=F`, `SI=F`, `CL=F`) or switch to ETF proxies (`GLD`, `SLV`, `USO`) for cleaner dashboard alignment.
- Whether to add the US Dollar Index, credit spreads, VIX, inflation breakevens, or Fed funds futures in v2.1.
- Which stress scenarios should be defined once the macro data model is stable.

## v2.1 - Macro UI and Curve-Factor Comparison

Date: 2026-05-19

### Goal

Make the macro dashboard easier to scan and compare across asset classes by improving table coloring, adding lookback controls, enlarging correlation views, and replacing raw Treasury-tenor correlation with compact curve factors.

### Decisions

- Use a 10-year default macro refresh lookback.
- Color price moves green/red and rate moves amber/blue to distinguish return direction from yield direction.
- Add lookback controls for overview charts, asset detail, rolling correlations, curve factors, and rate spreads.
- Compare rates to macro assets through `Rate Level`, `10Y-3M Slope`, `10Y-2Y Slope`, `2s5s10s Curvature`, and `SOFR`.
- Keep the full Treasury curve chart on the Rates Curve page for shape inspection, not as the main correlation input.

### Research Notes

- Federal Reserve materials describe the yield curve as a term-structure relationship that is closely watched for policy-rate and macro-outlook information.
- Fed recession-probability research commonly uses term-spread measures such as `10Y-3M`.
- Fed factor-model research supports using level, slope, and curvature information rather than treating every tenor as a separate macro asset.

### v2.1 Milestones

- Add derived curve-factor analytics.
- Add colored Overview table.
- Add chart lookback toggles.
- Enlarge the correlation heatmap.
- Add rate-spread lookback filtering.

### v2.1 Follow-Up Adjustments

- Move lookback controls next to the charts they affect.
- Shift overview and asset-detail charts from absolute levels toward cumulative returns, daily changes, and rolling volatility.
- Normalize curve-factor charts with z-scores for direct comparison.
- Label the one-day Treasury curve comparison as `Yesterday` and add a direct latest-vs-yesterday table.
- Fix Treasury/SOFR volatility by calculating rolling volatility on each rate series' own observation calendar instead of the combined cross-asset calendar.
- Add color styling to non-overview tables so signed rate, spread, and curve-factor changes are easier to scan.
