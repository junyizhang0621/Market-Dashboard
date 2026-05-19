from __future__ import annotations

from datetime import date
from urllib.parse import urlencode

import pandas as pd

from .config import MACRO_RATE_SERIES, UNIVERSES, MacroSeriesConfig, UniverseConfig


SEED_HOLDINGS = {
    "spy": [
        ("NVDA", "NVIDIA Corp", "Information Technology", 8.0),
        ("AAPL", "Apple Inc", "Information Technology", 6.7),
        ("MSFT", "Microsoft Corp", "Information Technology", 4.9),
        ("AMZN", "Amazon.com Inc", "Consumer Discretionary", 4.2),
        ("GOOGL", "Alphabet Inc Class A", "Communication Services", 3.7),
        ("META", "Meta Platforms Inc", "Communication Services", 2.3),
        ("BRK-B", "Berkshire Hathaway Inc", "Financials", 1.8),
        ("LLY", "Eli Lilly and Co", "Health Care", 1.6),
        ("AVGO", "Broadcom Inc", "Information Technology", 3.2),
        ("JPM", "JPMorgan Chase & Co", "Financials", 1.4),
    ],
    "qqq": [
        ("NVDA", "NVIDIA Corp", "Information Technology", 9.0),
        ("AAPL", "Apple Inc", "Information Technology", 8.0),
        ("MSFT", "Microsoft Corp", "Information Technology", 7.5),
        ("AVGO", "Broadcom Inc", "Information Technology", 5.0),
        ("AMZN", "Amazon.com Inc", "Consumer Discretionary", 5.0),
        ("META", "Meta Platforms Inc", "Communication Services", 4.0),
        ("GOOGL", "Alphabet Inc Class A", "Communication Services", 3.0),
        ("GOOG", "Alphabet Inc Class C", "Communication Services", 3.0),
        ("TSLA", "Tesla Inc", "Consumer Discretionary", 3.0),
        ("COST", "Costco Wholesale Corp", "Consumer Staples", 2.5),
    ],
}


def yahoo_symbol(ticker: str) -> str:
    return ticker.replace(".", "-")


class HoldingsProvider:
    def get_holdings(self, universe_key: str) -> pd.DataFrame:
        config = UNIVERSES[universe_key]
        if config.holdings_file.exists():
            frame = pd.read_csv(config.holdings_file)
        else:
            frame = self._seed_holdings(config)
        return normalize_holdings(frame, config)

    def _seed_holdings(self, config: UniverseConfig) -> pd.DataFrame:
        rows = SEED_HOLDINGS[config.key]
        return pd.DataFrame(rows, columns=["ticker", "name", "sector", "weight"])


class YFinancePriceProvider:
    def get_daily_prices(self, tickers: list[str], start: date, end: date) -> pd.DataFrame:
        import yfinance as yf

        symbols = [yahoo_symbol(ticker) for ticker in sorted(set(tickers))]
        if not symbols:
            return pd.DataFrame(columns=["date", "ticker", "open", "high", "low", "close", "adj_close", "volume"])

        raw = yf.download(
            symbols,
            start=start.isoformat(),
            end=end.isoformat(),
            auto_adjust=False,
            group_by="ticker",
            progress=False,
            threads=True,
        )
        return normalize_yfinance_prices(raw, symbols)


class FredRateProvider:
    def get_daily_rates(self, series: list[MacroSeriesConfig], start: date, end: date) -> pd.DataFrame:
        rows = []
        for config in series:
            query = urlencode({"id": config.symbol})
            url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?{query}"
            raw = pd.read_csv(url)
            raw = raw.rename(columns={"observation_date": "date", config.symbol: "value"})
            if "date" not in raw or "value" not in raw:
                continue
            raw["date"] = pd.to_datetime(raw["date"]).dt.normalize()
            raw["value"] = pd.to_numeric(raw["value"], errors="coerce")
            raw = raw[(raw["date"] >= pd.Timestamp(start)) & (raw["date"] <= pd.Timestamp(end))]
            raw = raw.dropna(subset=["value"]).copy()
            raw["key"] = config.key
            raw["label"] = config.label
            raw["category"] = config.category
            raw["source"] = config.source
            raw["symbol"] = config.symbol
            raw["unit"] = config.unit
            raw["description"] = config.description
            raw["tenor_years"] = config.tenor_years
            rows.append(raw[["date", "key", "label", "category", "source", "symbol", "unit", "value", "description", "tenor_years"]])
        if not rows:
            return pd.DataFrame(columns=["date", "key", "label", "category", "source", "symbol", "unit", "value", "description", "tenor_years"])
        return pd.concat(rows, ignore_index=True)


def normalize_holdings(frame: pd.DataFrame, config: UniverseConfig) -> pd.DataFrame:
    rename = {column: column.strip().lower().replace(" ", "_") for column in frame.columns}
    frame = frame.rename(columns=rename).copy()
    ticker_col = first_present(frame, ["ticker", "symbol", "holding_ticker"])
    name_col = first_present(frame, ["name", "company", "holding_name"])
    sector_col = first_present(frame, ["sector", "gics_sector"])
    weight_col = first_present(frame, ["weight", "weight_%", "weight_percent", "%_weight"])

    out = pd.DataFrame(index=frame.index)
    out["index_key"] = config.key
    out["index_name"] = config.label
    out["proxy_ticker"] = config.proxy_ticker
    out["ticker"] = frame[ticker_col].astype(str).str.strip().map(yahoo_symbol)
    out["name"] = frame[name_col].astype(str).str.strip() if name_col else out["ticker"]
    out["sector"] = frame[sector_col].astype(str).str.strip() if sector_col else "Unknown"
    weights = pd.to_numeric(frame[weight_col].astype(str).str.replace("%", "", regex=False), errors="coerce")
    if weights.max(skipna=True) and weights.max(skipna=True) > 1:
        weights = weights / 100
    out["weight"] = weights.fillna(0)
    total = out["weight"].sum()
    if total > 0:
        out["weight"] = out["weight"] / total
    out["source_date"] = pd.Timestamp.today().normalize()
    return out.dropna(subset=["ticker"]).drop_duplicates(["index_key", "ticker"])


def first_present(frame: pd.DataFrame, names: list[str]) -> str | None:
    for name in names:
        if name in frame.columns:
            return name
    return None


def normalize_yfinance_prices(raw: pd.DataFrame, symbols: list[str]) -> pd.DataFrame:
    if raw.empty:
        return pd.DataFrame(columns=["date", "ticker", "open", "high", "low", "close", "adj_close", "volume"])

    rows = []
    multi = isinstance(raw.columns, pd.MultiIndex)
    for symbol in symbols:
        if multi and symbol in raw.columns.get_level_values(0):
            data = raw[symbol].copy()
        elif not multi and len(symbols) == 1:
            data = raw.copy()
        else:
            continue
        data = data.rename(columns={c: str(c).lower().replace(" ", "_") for c in data.columns})
        if "close" not in data:
            continue
        data = data.reset_index().rename(columns={"Date": "date", "index": "date"})
        data["ticker"] = symbol
        data["adj_close"] = data.get("adj_close", data["close"])
        for col in ["open", "high", "low", "close", "adj_close", "volume"]:
            if col not in data:
                data[col] = pd.NA
        rows.append(data[["date", "ticker", "open", "high", "low", "close", "adj_close", "volume"]])
    if not rows:
        return pd.DataFrame(columns=["date", "ticker", "open", "high", "low", "close", "adj_close", "volume"])
    out = pd.concat(rows, ignore_index=True)
    out["date"] = pd.to_datetime(out["date"]).dt.tz_localize(None).dt.normalize()
    return out.dropna(subset=["adj_close"])
