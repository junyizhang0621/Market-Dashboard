from __future__ import annotations

import numpy as np
import pandas as pd

from .config import MACRO_PRICE_ASSETS, MACRO_RATE_SERIES, MACRO_SERIES


WINDOWS = [21, 63, 126, 252]
PAIR_WINDOWS = [21, 63, 126]
KEY_PAIRS = [
    ("sp500", "nasdaq"),
    ("sp500", "gold"),
    ("sp500", "rate_level"),
    ("sp500", "slope_10y_3m"),
    ("nasdaq", "bitcoin"),
    ("gold", "rate_level"),
    ("oil", "rate_level"),
]

CURVE_FACTOR_META = {
    "rate_level": {
        "label": "Rate Level",
        "category": "Rates",
        "source": "Derived from FRED",
        "symbol": "AVG(2Y,5Y,10Y,30Y)",
        "unit": "percent",
        "description": "Average broad Treasury yield level across 2Y, 5Y, 10Y, and 30Y.",
    },
    "slope_10y_3m": {
        "label": "10Y-3M Slope",
        "category": "Rates",
        "source": "Derived from FRED",
        "symbol": "DGS10-DGS3MO",
        "unit": "percent",
        "description": "Long rate minus 3-month Treasury rate; a common macro term-spread measure.",
    },
    "slope_10y_2y": {
        "label": "10Y-2Y Slope",
        "category": "Rates",
        "source": "Derived from FRED",
        "symbol": "DGS10-DGS2",
        "unit": "percent",
        "description": "Classic 2s10s Treasury curve slope.",
    },
    "curve_curvature_2s5s10s": {
        "label": "2s5s10s Curvature",
        "category": "Rates",
        "source": "Derived from FRED",
        "symbol": "2*DGS5-DGS2-DGS10",
        "unit": "percent",
        "description": "Belly-versus-wings curve shape proxy using 2Y, 5Y, and 10Y yields.",
    },
    "sofr": {
        "label": "SOFR",
        "category": "Rates",
        "source": "FRED",
        "symbol": "SOFR",
        "unit": "percent",
        "description": "Secured Overnight Financing Rate.",
    },
}


def series_label(key: str) -> str:
    if key in MACRO_SERIES:
        return MACRO_SERIES[key].label
    if key in CURVE_FACTOR_META:
        return CURVE_FACTOR_META[key]["label"]
    return key


def series_category(key: str) -> str:
    if key in MACRO_SERIES:
        return MACRO_SERIES[key].category
    if key in CURVE_FACTOR_META:
        return CURVE_FACTOR_META[key]["category"]
    return "Unknown"


def price_matrix(prices: pd.DataFrame) -> pd.DataFrame:
    if prices.empty:
        return pd.DataFrame()
    return prices.pivot_table(index="date", columns="key", values="adj_close", aggfunc="last").sort_index().ffill()


def rate_matrix(rates: pd.DataFrame) -> pd.DataFrame:
    if rates.empty:
        return pd.DataFrame()
    return rates.pivot_table(index="date", columns="key", values="value", aggfunc="last").sort_index().ffill()


def curve_factor_matrix(rates: pd.DataFrame) -> pd.DataFrame:
    matrix = rate_matrix(rates)
    if matrix.empty:
        return pd.DataFrame()
    factors = pd.DataFrame(index=matrix.index)
    level_cols = [col for col in ["us2y", "us5y", "us10y", "us30y"] if col in matrix]
    if level_cols:
        factors["rate_level"] = matrix[level_cols].mean(axis=1)
    if {"us10y", "us3m"}.issubset(matrix.columns):
        factors["slope_10y_3m"] = matrix["us10y"] - matrix["us3m"]
    if {"us10y", "us2y"}.issubset(matrix.columns):
        factors["slope_10y_2y"] = matrix["us10y"] - matrix["us2y"]
    if {"us2y", "us5y", "us10y"}.issubset(matrix.columns):
        factors["curve_curvature_2s5s10s"] = 2 * matrix["us5y"] - matrix["us2y"] - matrix["us10y"]
    if "sofr" in matrix:
        factors["sofr"] = matrix["sofr"]
    return factors.dropna(how="all")


def macro_levels(prices: pd.DataFrame, rates: pd.DataFrame) -> pd.DataFrame:
    price_levels = prices.rename(columns={"adj_close": "level"})[
        ["date", "key", "label", "category", "source", "symbol", "unit", "level", "description"]
    ].copy() if not prices.empty else pd.DataFrame()
    rate_levels = rates.rename(columns={"value": "level"})[
        ["date", "key", "label", "category", "source", "symbol", "unit", "level", "description"]
    ].copy() if not rates.empty else pd.DataFrame()
    if price_levels.empty and rate_levels.empty:
        return pd.DataFrame()
    return pd.concat([price_levels, rate_levels], ignore_index=True).sort_values(["key", "date"])


def macro_change_matrix(prices: pd.DataFrame, rates: pd.DataFrame) -> pd.DataFrame:
    price_returns = price_matrix(prices).pct_change(fill_method=None)
    rate_changes = rate_matrix(rates).diff() * 100
    return pd.concat([price_returns, rate_changes], axis=1).sort_index()


def macro_correlation_change_matrix(prices: pd.DataFrame, rates: pd.DataFrame) -> pd.DataFrame:
    price_returns = price_matrix(prices).pct_change(fill_method=None)
    curve_factor_changes = curve_factor_matrix(rates).diff() * 100
    return pd.concat([price_returns, curve_factor_changes], axis=1).sort_index()


def curve_factor_history(rates: pd.DataFrame) -> pd.DataFrame:
    factors = curve_factor_matrix(rates)
    if factors.empty:
        return pd.DataFrame()
    out = factors.reset_index().melt(id_vars="date", var_name="key", value_name="level").dropna(subset=["level"])
    out["label"] = out["key"].map(lambda key: CURVE_FACTOR_META[key]["label"])
    out["category"] = out["key"].map(lambda key: CURVE_FACTOR_META[key]["category"])
    out["source"] = out["key"].map(lambda key: CURVE_FACTOR_META[key]["source"])
    out["symbol"] = out["key"].map(lambda key: CURVE_FACTOR_META[key]["symbol"])
    out["unit"] = out["key"].map(lambda key: CURVE_FACTOR_META[key]["unit"])
    out["description"] = out["key"].map(lambda key: CURVE_FACTOR_META[key]["description"])
    out["change_bp"] = out.sort_values("date").groupby("key")["level"].diff() * 100
    return out


def macro_change_history(prices: pd.DataFrame, rates: pd.DataFrame) -> pd.DataFrame:
    changes = macro_change_matrix(prices, rates)
    if changes.empty:
        return pd.DataFrame()
    out = changes.reset_index().melt(id_vars="date", var_name="key", value_name="daily_change")
    out["label"] = out["key"].map(series_label)
    out["category"] = out["key"].map(series_category)
    out["change_unit"] = out["key"].map(lambda key: "return_pct" if key in MACRO_PRICE_ASSETS else "basis_points")
    return out.dropna(subset=["daily_change"])


def macro_volatility_history(prices: pd.DataFrame, rates: pd.DataFrame, windows: list[int] | None = None) -> pd.DataFrame:
    windows = windows or [21, 63]
    changes = macro_change_matrix(prices, rates)
    rows = []
    for key in changes.columns:
        unit = "return_vol_annualized" if key in MACRO_PRICE_ASSETS else "bp_vol_daily"
        series = changes[key].dropna()
        for window in windows:
            vol = series.rolling(window).std()
            if key in MACRO_PRICE_ASSETS:
                vol = vol * np.sqrt(252)
            rows.append(
                pd.DataFrame(
                    {
                        "date": vol.index,
                        "key": key,
                        "label": series_label(key),
                        "category": series_category(key),
                        "window": window,
                        "volatility": vol.values,
                        "volatility_unit": unit,
                    }
                )
            )
    if not rows:
        return pd.DataFrame()
    return pd.concat(rows, ignore_index=True).dropna(subset=["volatility"])


def latest_macro_moves(prices: pd.DataFrame, rates: pd.DataFrame) -> pd.DataFrame:
    rows = []
    pm = price_matrix(prices)
    rm = rate_matrix(rates)
    for key, series in pm.items():
        rows.append(_latest_move_row(key, series.dropna(), "return_pct"))
    for key, series in rm.items():
        rows.append(_latest_move_row(key, series.dropna(), "basis_points"))
    return pd.DataFrame([row for row in rows if row])


def _latest_move_row(key: str, series: pd.Series, change_unit: str) -> dict:
    if len(series) < 2:
        return {}
    config = MACRO_SERIES[key]
    latest_date = series.index[-1]
    if change_unit == "return_pct":
        changes = series.pct_change(fill_method=None)
        move = lambda periods: _pct_move(series, periods)
        mtd_move = _mtd_pct_move(series)
        ytd_move = _ytd_pct_move(series)
        vol_21d = float(changes.tail(21).std() * np.sqrt(252))
        zscore = _zscore(changes.tail(252))
    else:
        changes = series.diff() * 100
        move = lambda periods: _bp_move(series, periods)
        mtd_move = _mtd_bp_move(series)
        ytd_move = _ytd_bp_move(series)
        vol_21d = float(changes.tail(21).std())
        zscore = _zscore(changes.tail(252))
    return {
        "date": latest_date,
        "key": key,
        "label": config.label,
        "category": config.category,
        "source": config.source,
        "symbol": config.symbol,
        "unit": config.unit,
        "level": float(series.iloc[-1]),
        "change_unit": change_unit,
        "move_1d": move(1),
        "move_5d": move(5),
        "move_mtd": mtd_move,
        "move_1m": move(21),
        "move_3m": move(63),
        "move_1y": move(252),
        "move_ytd": ytd_move,
        "vol_21d": vol_21d,
        "zscore_1d": zscore,
    }


def _pct_move(series: pd.Series, periods: int) -> float:
    if len(series) <= periods:
        return np.nan
    return float(series.iloc[-1] / series.iloc[-1 - periods] - 1)


def _bp_move(series: pd.Series, periods: int) -> float:
    if len(series) <= periods:
        return np.nan
    return float((series.iloc[-1] - series.iloc[-1 - periods]) * 100)


def _ytd_pct_move(series: pd.Series) -> float:
    year_start = pd.Timestamp(year=series.index[-1].year, month=1, day=1)
    ytd = series[series.index >= year_start]
    if len(ytd) < 2:
        return np.nan
    return float(series.iloc[-1] / ytd.iloc[0] - 1)


def _mtd_pct_move(series: pd.Series) -> float:
    month_start = pd.Timestamp(year=series.index[-1].year, month=series.index[-1].month, day=1)
    mtd = series[series.index >= month_start]
    if len(mtd) < 2:
        return np.nan
    return float(series.iloc[-1] / mtd.iloc[0] - 1)


def _ytd_bp_move(series: pd.Series) -> float:
    year_start = pd.Timestamp(year=series.index[-1].year, month=1, day=1)
    ytd = series[series.index >= year_start]
    if len(ytd) < 2:
        return np.nan
    return float((series.iloc[-1] - ytd.iloc[0]) * 100)


def _mtd_bp_move(series: pd.Series) -> float:
    month_start = pd.Timestamp(year=series.index[-1].year, month=series.index[-1].month, day=1)
    mtd = series[series.index >= month_start]
    if len(mtd) < 2:
        return np.nan
    return float((series.iloc[-1] - mtd.iloc[0]) * 100)


def _zscore(series: pd.Series) -> float:
    clean = series.dropna()
    if len(clean) < 20 or clean.std() == 0:
        return np.nan
    return float((clean.iloc[-1] - clean.mean()) / clean.std())


def correlation_long(prices: pd.DataFrame, rates: pd.DataFrame, windows: list[int] | None = None) -> pd.DataFrame:
    windows = windows or WINDOWS
    changes = macro_correlation_change_matrix(prices, rates)
    rows = []
    for window in windows:
        if len(changes) < window:
            continue
        corr = changes.tail(window).corr()
        for row_key in corr.index:
            for col_key in corr.columns:
                value = corr.loc[row_key, col_key]
                if pd.isna(value):
                    continue
                rows.append(
                    {
                        "window": window,
                        "row_key": row_key,
                        "row_label": series_label(row_key),
                        "col_key": col_key,
                        "col_label": series_label(col_key),
                        "correlation": float(value),
                    }
                )
    return pd.DataFrame(rows)


def rolling_pair_correlations(prices: pd.DataFrame, rates: pd.DataFrame, pairs: list[tuple[str, str]] | None = None) -> pd.DataFrame:
    changes = macro_correlation_change_matrix(prices, rates)
    pairs = pairs or KEY_PAIRS
    rows = []
    for left, right in pairs:
        if left not in changes or right not in changes:
            continue
        for window in PAIR_WINDOWS:
            corr = changes[left].rolling(window).corr(changes[right])
            pair_label = f"{series_label(left)} vs {series_label(right)}"
            rows.append(
                pd.DataFrame(
                    {
                        "date": corr.index,
                        "pair": pair_label,
                        "left_key": left,
                        "right_key": right,
                        "window": window,
                        "correlation": corr.values,
                    }
                )
            )
    if not rows:
        return pd.DataFrame()
    return pd.concat(rows, ignore_index=True).dropna(subset=["correlation"])


def treasury_curve_snapshots(rates: pd.DataFrame) -> pd.DataFrame:
    matrix = rate_matrix(rates)
    curve_keys = ["us3m", "us2y", "us5y", "us10y", "us30y"]
    available = [key for key in curve_keys if key in matrix]
    if not available:
        return pd.DataFrame()
    matrix = matrix[available].dropna(how="all")
    positions = [("Latest", -1), ("Yesterday", -2), ("1W Ago", -6), ("1M Ago", -22)]
    rows = []
    for label, pos in positions:
        if len(matrix) < abs(pos):
            continue
        day = matrix.index[pos]
        for key in available:
            config = MACRO_RATE_SERIES[key]
            rows.append(
                {
                    "snapshot": label,
                    "date": day,
                    "key": key,
                    "label": config.label,
                    "tenor_years": config.tenor_years,
                    "yield_percent": float(matrix.loc[day, key]),
                }
            )
    return pd.DataFrame(rows)


def treasury_curve_daily_change(rates: pd.DataFrame) -> pd.DataFrame:
    matrix = rate_matrix(rates)
    curve_keys = ["us3m", "us2y", "us5y", "us10y", "us30y"]
    available = [key for key in curve_keys if key in matrix]
    if len(matrix) < 2 or not available:
        return pd.DataFrame()
    matrix = matrix[available].dropna(how="all")
    latest = matrix.iloc[-1]
    yesterday = matrix.iloc[-2]
    rows = []
    for key in available:
        config = MACRO_RATE_SERIES[key]
        rows.append(
            {
                "key": key,
                "label": config.label,
                "tenor_years": config.tenor_years,
                "latest_date": matrix.index[-1],
                "yesterday_date": matrix.index[-2],
                "latest_yield": float(latest[key]),
                "yesterday_yield": float(yesterday[key]),
                "change_bp": float((latest[key] - yesterday[key]) * 100),
            }
        )
    return pd.DataFrame(rows)


def rate_spreads(rates: pd.DataFrame) -> pd.DataFrame:
    matrix = rate_matrix(rates)
    spread_defs = {
        "10Y-2Y": ("us10y", "us2y", "Classic curve inversion/steepness spread."),
        "10Y-3M": ("us10y", "us3m", "Long rate minus front-end Treasury bill rate."),
        "30Y-5Y": ("us30y", "us5y", "Long-end curve slope."),
        "SOFR-3M": ("sofr", "us3m", "Overnight financing rate versus 3-month Treasury."),
    }
    rows = []
    for label, (left, right, description) in spread_defs.items():
        if left not in matrix or right not in matrix:
            continue
        spread = (matrix[left] - matrix[right]) * 100
        frame = pd.DataFrame(
            {
                "date": spread.index,
                "spread": label,
                "value_bp": spread.values,
                "description": description,
            }
        )
        rows.append(frame)
    if not rows:
        return pd.DataFrame()
    out = pd.concat(rows, ignore_index=True).dropna(subset=["value_bp"])
    out["change_1d_bp"] = out.groupby("spread")["value_bp"].diff()
    return out


def price_drawdowns(prices: pd.DataFrame) -> pd.DataFrame:
    matrix = price_matrix(prices)
    if matrix.empty:
        return pd.DataFrame()
    drawdowns = matrix / matrix.cummax() - 1
    out = drawdowns.reset_index().melt(id_vars="date", var_name="key", value_name="drawdown")
    out["label"] = out["key"].map(lambda key: MACRO_SERIES[key].label if key in MACRO_SERIES else key)
    return out.dropna(subset=["drawdown"])


def source_summary(prices: pd.DataFrame, rates: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for path, frame, value_col in [
        ("data/processed/macro_prices.parquet", prices, "adj_close"),
        ("data/processed/macro_rates.parquet", rates, "value"),
    ]:
        if frame.empty:
            continue
        summary = (
            frame.dropna(subset=[value_col])
            .groupby(["key", "label", "category", "source", "symbol", "unit"], as_index=False)
            .agg(earliest_date=("date", "min"), latest_date=("date", "max"), observations=("date", "count"))
        )
        summary["saved_file"] = path
        frames.append(summary)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
