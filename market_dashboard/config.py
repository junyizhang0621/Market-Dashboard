from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"


@dataclass(frozen=True)
class UniverseConfig:
    key: str
    label: str
    proxy_ticker: str
    holdings_file: Path


@dataclass(frozen=True)
class MacroSeriesConfig:
    key: str
    label: str
    category: str
    source: str
    symbol: str
    unit: str
    description: str
    tenor_years: float | None = None


UNIVERSES = {
    "spy": UniverseConfig(
        key="spy",
        label="S&P 500 Proxy",
        proxy_ticker="SPY",
        holdings_file=DATA_DIR / "inputs" / "spy_holdings.csv",
    ),
    "qqq": UniverseConfig(
        key="qqq",
        label="Nasdaq-100 Proxy",
        proxy_ticker="QQQ",
        holdings_file=DATA_DIR / "inputs" / "qqq_holdings.csv",
    ),
}

DEFAULT_LOOKBACK_YEARS = 3
DEFAULT_MACRO_LOOKBACK_YEARS = 10
RISK_WINDOWS = [21, 63, 126, 252]

MACRO_PRICE_ASSETS = {
    "sp500": MacroSeriesConfig(
        key="sp500",
        label="S&P 500 (SPY)",
        category="Equities",
        source="yfinance",
        symbol="SPY",
        unit="price",
        description="S&P 500 ETF proxy.",
    ),
    "nasdaq": MacroSeriesConfig(
        key="nasdaq",
        label="Nasdaq-100 (QQQ)",
        category="Equities",
        source="yfinance",
        symbol="QQQ",
        unit="price",
        description="Nasdaq-100 ETF proxy.",
    ),
    "gold": MacroSeriesConfig(
        key="gold",
        label="Gold Futures",
        category="Commodities",
        source="yfinance",
        symbol="GC=F",
        unit="price",
        description="COMEX gold front-month futures proxy.",
    ),
    "silver": MacroSeriesConfig(
        key="silver",
        label="Silver Futures",
        category="Commodities",
        source="yfinance",
        symbol="SI=F",
        unit="price",
        description="COMEX silver front-month futures proxy.",
    ),
    "oil": MacroSeriesConfig(
        key="oil",
        label="WTI Crude Futures",
        category="Commodities",
        source="yfinance",
        symbol="CL=F",
        unit="price",
        description="NYMEX WTI crude front-month futures proxy.",
    ),
    "bitcoin": MacroSeriesConfig(
        key="bitcoin",
        label="Bitcoin",
        category="Crypto",
        source="yfinance",
        symbol="BTC-USD",
        unit="price",
        description="Bitcoin in US dollars.",
    ),
}

MACRO_RATE_SERIES = {
    "us3m": MacroSeriesConfig(
        key="us3m",
        label="3M Treasury",
        category="Rates",
        source="FRED",
        symbol="DGS3MO",
        unit="percent",
        description="3-month Treasury constant maturity rate.",
        tenor_years=0.25,
    ),
    "us2y": MacroSeriesConfig(
        key="us2y",
        label="2Y Treasury",
        category="Rates",
        source="FRED",
        symbol="DGS2",
        unit="percent",
        description="2-year Treasury constant maturity rate.",
        tenor_years=2,
    ),
    "us5y": MacroSeriesConfig(
        key="us5y",
        label="5Y Treasury",
        category="Rates",
        source="FRED",
        symbol="DGS5",
        unit="percent",
        description="5-year Treasury constant maturity rate.",
        tenor_years=5,
    ),
    "us10y": MacroSeriesConfig(
        key="us10y",
        label="10Y Treasury",
        category="Rates",
        source="FRED",
        symbol="DGS10",
        unit="percent",
        description="10-year Treasury constant maturity rate.",
        tenor_years=10,
    ),
    "us30y": MacroSeriesConfig(
        key="us30y",
        label="30Y Treasury",
        category="Rates",
        source="FRED",
        symbol="DGS30",
        unit="percent",
        description="30-year Treasury constant maturity rate.",
        tenor_years=30,
    ),
    "sofr": MacroSeriesConfig(
        key="sofr",
        label="SOFR",
        category="Rates",
        source="FRED",
        symbol="SOFR",
        unit="percent",
        description="Secured Overnight Financing Rate.",
    ),
}

MACRO_SERIES = {**MACRO_PRICE_ASSETS, **MACRO_RATE_SERIES}
