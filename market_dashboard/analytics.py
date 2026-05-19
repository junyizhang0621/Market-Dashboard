from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform


def price_matrix(prices: pd.DataFrame, value_col: str = "adj_close") -> pd.DataFrame:
    if prices.empty:
        return pd.DataFrame()
    matrix = prices.pivot_table(index="date", columns="ticker", values=value_col, aggfunc="last").sort_index()
    return matrix.dropna(axis=1, thresh=max(2, int(len(matrix) * 0.7))).ffill()


def daily_returns(prices: pd.DataFrame) -> pd.DataFrame:
    return price_matrix(prices).pct_change(fill_method=None).dropna(how="all")


def drawdowns(return_matrix: pd.DataFrame) -> pd.DataFrame:
    wealth = (1 + return_matrix.fillna(0)).cumprod()
    return wealth / wealth.cummax() - 1


def normalize_weights(holdings: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for index_key, group in holdings.groupby("index_key"):
        group = group.copy()
        total = group["weight"].sum()
        group["weight"] = group["weight"] / total if total else 0
        frames.append(group)
    return pd.concat(frames, ignore_index=True) if frames else holdings.copy()


def portfolio_returns(returns: pd.DataFrame, holdings: pd.DataFrame) -> pd.DataFrame:
    rows = []
    holdings = normalize_weights(holdings)
    for index_key, group in holdings.groupby("index_key"):
        weights = group.set_index("ticker")["weight"]
        common = returns.columns.intersection(weights.index)
        if len(common) == 0:
            continue
        series = returns[common].mul(weights.loc[common], axis=1).sum(axis=1)
        rows.append(pd.DataFrame({"date": series.index, "index_key": index_key, "portfolio_return": series.values}))
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(columns=["date", "index_key", "portfolio_return"])


def risk_contribution(returns: pd.DataFrame, holdings: pd.DataFrame, window: int = 252) -> pd.DataFrame:
    rows = []
    holdings = normalize_weights(holdings)
    sample = returns.tail(window)
    for index_key, group in holdings.groupby("index_key"):
        weights = group.set_index("ticker")["weight"]
        common = sample.columns.intersection(weights.index)
        if len(common) < 2:
            continue
        cov = sample[common].cov().fillna(0)
        w = weights.loc[common].astype(float).to_numpy()
        port_var = float(w.T @ cov.to_numpy() @ w)
        if port_var <= 0:
            continue
        mctr = cov.to_numpy() @ w
        total_rc = w * mctr / port_var
        meta = group.set_index("ticker").loc[common]
        for ticker, mctr_i, rc_i in zip(common, mctr, total_rc):
            rows.append(
                {
                    "index_key": index_key,
                    "ticker": ticker,
                    "name": meta.loc[ticker, "name"],
                    "sector": meta.loc[ticker, "sector"],
                    "weight": float(weights.loc[ticker]),
                    "mctr": float(mctr_i),
                    "risk_contribution": float(rc_i),
                }
            )
    return pd.DataFrame(rows)


def effective_number_of_bets(risk_frame: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for index_key, group in risk_frame.groupby("index_key"):
        rc = group["risk_contribution"].clip(lower=0)
        total = rc.sum()
        if total <= 0:
            enb = np.nan
        else:
            p = rc / total
            enb = 1 / float((p**2).sum())
        rows.append({"index_key": index_key, "effective_number_of_bets": enb})
    return pd.DataFrame(rows)


def correlation_clusters(returns: pd.DataFrame, holdings: pd.DataFrame, max_clusters: int = 8) -> pd.DataFrame:
    rows = []
    for index_key, group in holdings.groupby("index_key"):
        tickers = returns.columns.intersection(group["ticker"])
        if len(tickers) < 3:
            continue
        corr = returns[tickers].tail(252).corr().fillna(0).clip(-0.99, 0.99)
        distance = np.array(np.sqrt((1 - corr) / 2), copy=True)
        np.fill_diagonal(distance, 0)
        condensed = squareform(distance, checks=False)
        labels = fcluster(linkage(condensed, method="average"), t=min(max_clusters, len(tickers)), criterion="maxclust")
        meta = group.set_index("ticker")
        for ticker, cluster in zip(tickers, labels):
            rows.append(
                {
                    "index_key": index_key,
                    "ticker": ticker,
                    "cluster": int(cluster),
                    "sector": meta.loc[ticker, "sector"] if ticker in meta.index else "Unknown",
                    "weight": float(meta.loc[ticker, "weight"]) if ticker in meta.index else 0,
                }
            )
    return pd.DataFrame(rows)


def breadth_metrics(prices: pd.DataFrame) -> pd.DataFrame:
    matrix = price_matrix(prices)
    returns = matrix.pct_change(fill_method=None)
    latest = matrix.index.max() if not matrix.empty else pd.NaT
    rows = []
    if matrix.empty:
        return pd.DataFrame()
    latest_prices = matrix.loc[latest]
    latest_returns = returns.loc[latest]
    for window in [20, 50, 200]:
        ma = matrix.rolling(window).mean().loc[latest]
        rows.append(
            {
                "metric": f"pct_above_{window}dma",
                "value": float((latest_prices > ma).mean()),
                "date": latest,
            }
        )
    rows.extend(
        [
            {"metric": "advancers", "value": int((latest_returns > 0).sum()), "date": latest},
            {"metric": "decliners", "value": int((latest_returns < 0).sum()), "date": latest},
            {"metric": "unchanged", "value": int((latest_returns == 0).sum()), "date": latest},
            {"metric": "avg_drawdown", "value": float(drawdowns(returns).loc[latest].mean()), "date": latest},
        ]
    )
    return pd.DataFrame(rows)


def stress_scenarios(holdings: pd.DataFrame, risk_frame: pd.DataFrame) -> pd.DataFrame:
    shocks = {
        "market_selloff": {"default": -0.05},
        "tech_semis_drawdown": {"default": -0.02, "Information Technology": -0.08, "Communication Services": -0.04},
        "rate_sensitive_selloff": {"default": -0.015, "Real Estate": -0.06, "Utilities": -0.04, "Financials": -0.03},
        "risk_off_correlation_spike": {"default": -0.04},
    }
    rows = []
    rc_lookup = risk_frame.set_index(["index_key", "ticker"])["risk_contribution"] if not risk_frame.empty else pd.Series(dtype=float)
    for scenario, sector_shocks in shocks.items():
        for index_key, group in holdings.groupby("index_key"):
            impact = 0.0
            for row in group.itertuples(index=False):
                shock = sector_shocks.get(row.sector, sector_shocks["default"])
                impact += float(row.weight) * shock
            rows.append({"scenario": scenario, "index_key": index_key, "estimated_return": impact})
            for row in group.itertuples(index=False):
                shock = sector_shocks.get(row.sector, sector_shocks["default"])
                rows.append(
                    {
                        "scenario": scenario,
                        "index_key": index_key,
                        "ticker": row.ticker,
                        "sector": row.sector,
                        "estimated_return": float(row.weight) * shock,
                        "risk_contribution": float(rc_lookup.get((index_key, row.ticker), np.nan)),
                    }
                )
    return pd.DataFrame(rows)
