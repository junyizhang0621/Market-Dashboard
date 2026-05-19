from __future__ import annotations

import json

import pandas as pd
import plotly.express as px
import streamlit as st

from market_dashboard.storage import LocalStore


st.set_page_config(page_title="Macro Cross-Asset Dashboard", layout="wide")

LOOKBACKS = ["3D", "5D", "1M", "MTD", "YTD", "1Y", "3Y", "5Y", "10Y", "Max"]


@st.cache_data(show_spinner=False)
def load_data() -> tuple[pd.DataFrame, dict]:
    store = LocalStore()
    data = store.read_frame(store.macro_analytics_path())
    metadata = {}
    if store.macro_metadata_path().exists():
        metadata = json.loads(store.macro_metadata_path().read_text(encoding="utf-8"))
    return data, metadata


def table(data: pd.DataFrame, name: str) -> pd.DataFrame:
    if data.empty or "_table" not in data:
        return pd.DataFrame()
    return data[data["_table"] == name].drop(columns=["_table"]).dropna(axis=1, how="all")


def fmt_move(value: float, unit: str) -> str:
    if pd.isna(value):
        return "n/a"
    if unit == "return_pct":
        return f"{value:.2%}"
    return f"{value:+.1f} bp"


def fmt_level(value: float, unit: str) -> str:
    if pd.isna(value):
        return "n/a"
    if unit == "percent":
        return f"{value:.2f}%"
    return f"{value:,.2f}"


def fmt_vol(value: float, change_unit: str) -> str:
    if pd.isna(value):
        return "n/a"
    if change_unit == "return_pct":
        return f"{value:.2%}"
    return f"{value:.1f} bp"


def latest_timestamp(metadata: dict, *frames: pd.DataFrame) -> pd.Timestamp:
    if metadata.get("latest_date"):
        return pd.Timestamp(metadata["latest_date"])
    dates = []
    for frame in frames:
        if not frame.empty and "date" in frame:
            dates.append(pd.to_datetime(frame["date"]).max())
    return max(dates) if dates else pd.Timestamp.today().normalize()


def lookback_start(anchor: pd.Timestamp, label: str) -> pd.Timestamp | None:
    if label == "3D":
        return anchor - pd.Timedelta(days=3)
    if label == "5D":
        return anchor - pd.Timedelta(days=5)
    if label == "1M":
        return anchor - pd.DateOffset(months=1)
    if label == "MTD":
        return pd.Timestamp(year=anchor.year, month=anchor.month, day=1)
    if label == "YTD":
        return pd.Timestamp(year=anchor.year, month=1, day=1)
    if label == "1Y":
        return anchor - pd.DateOffset(years=1)
    if label == "3Y":
        return anchor - pd.DateOffset(years=3)
    if label == "5Y":
        return anchor - pd.DateOffset(years=5)
    if label == "10Y":
        return anchor - pd.DateOffset(years=10)
    return None


def filter_lookback(frame: pd.DataFrame, label: str, anchor: pd.Timestamp) -> pd.DataFrame:
    if frame.empty or "date" not in frame:
        return frame
    start = lookback_start(anchor, label)
    if start is None:
        return frame
    out = frame[pd.to_datetime(frame["date"]) >= start].copy()
    return out if not out.empty else frame


def normalize_by_key(frame: pd.DataFrame, value_col: str, output_col: str) -> pd.DataFrame:
    if frame.empty:
        return frame
    out = frame.copy()
    def zscore(series: pd.Series) -> pd.Series:
        std = series.std()
        if pd.isna(std) or std == 0:
            return series * 0
        return (series - series.mean()) / std
    out[output_col] = out.groupby("key")[value_col].transform(zscore)
    return out


def signed_style(value: object) -> str:
    text = str(value)
    if text.startswith("+") or (not text.startswith("-") and text not in {"n/a", ""} and text != "0.00%"):
        if "bp" in text:
            return "background-color: #4a3418; color: #ffd18a"
        return "background-color: #123d2a; color: #9bf2bd"
    if text.startswith("-"):
        if "bp" in text:
            return "background-color: #18364a; color: #9ed4ff"
        return "background-color: #4a1f24; color: #ffb3bd"
    return ""


def signed_numeric_style(value: object) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    if pd.isna(number):
        return ""
    if number > 0:
        return "background-color: #123d2a; color: #9bf2bd"
    if number < 0:
        return "background-color: #4a1f24; color: #ffb3bd"
    return "background-color: #222833; color: #d7dde8"


def category_style(value: object) -> str:
    palette = {
        "Equities": "background-color: #20334d; color: #b9d7ff",
        "Commodities": "background-color: #3f3420; color: #ffe0a6",
        "Crypto": "background-color: #34264a; color: #ddc8ff",
        "Rates": "background-color: #1f3a34; color: #b9f2df",
    }
    return palette.get(str(value), "")


def styled_table(frame: pd.DataFrame, signed_cols: list[str] | None = None, category_cols: list[str] | None = None, precision: int = 2):
    if frame.empty:
        return frame
    signed_cols = [col for col in (signed_cols or []) if col in frame.columns]
    category_cols = [col for col in (category_cols or []) if col in frame.columns]
    style = frame.style.hide(axis="index")
    if signed_cols:
        style = style.map(signed_numeric_style, subset=signed_cols)
    for col in category_cols:
        style = style.map(category_style, subset=[col])
    numeric_cols = frame.select_dtypes(include="number").columns
    if len(numeric_cols) > 0:
        style = style.format({col: f"{{:.{precision}f}}" for col in numeric_cols})
    return style


def styled_moves_table(moves: pd.DataFrame):
    display = moves.copy()
    if display.empty:
        return display
    display["Current"] = display.apply(lambda row: fmt_level(row["level"], row["unit"]), axis=1)
    for source_col, label in [
        ("move_1d", "1D"),
        ("move_5d", "5D"),
        ("move_mtd", "MTD"),
        ("move_1m", "1M"),
        ("move_3m", "3M"),
        ("move_1y", "1Y"),
        ("move_ytd", "YTD"),
    ]:
        display[label] = display.apply(lambda row: fmt_move(row[source_col], row["change_unit"]) if source_col in display else "n/a", axis=1)
    display["21D Vol"] = display.apply(lambda row: fmt_vol(row["vol_21d"], row["change_unit"]) if "vol_21d" in display else "n/a", axis=1)
    display["1D Z"] = display["zscore_1d"].map(lambda value: "n/a" if pd.isna(value) else f"{value:+.2f}") if "zscore_1d" in display else "n/a"
    columns = ["label", "category", "source", "symbol", "1D", "5D", "MTD", "1M", "3M", "1Y", "YTD", "21D Vol", "1D Z", "Current"]
    display = display[columns].rename(columns={"label": "Asset", "category": "Category", "source": "Source", "symbol": "Symbol"})
    display = display.sort_values(["Category", "Asset"])
    return display.style.hide(axis="index").map(signed_style, subset=["1D", "5D", "MTD", "1M", "3M", "1Y", "YTD", "1D Z"])


data, metadata = load_data()

st.title("Macro Cross-Asset Dashboard")
if data.empty:
    st.warning("No macro analytics found. Run `python -m market_dashboard refresh` then `python -m market_dashboard compute`.")
    st.stop()

levels = table(data, "macro_levels")
moves = table(data, "macro_moves")
changes = table(data, "macro_changes")
volatility = table(data, "macro_volatility")
correlations = table(data, "correlations")
rolling_correlations = table(data, "rolling_correlations")
curve = table(data, "treasury_curve")
curve_factors = table(data, "curve_factors")
curve_change = table(data, "treasury_curve_change")
spreads = table(data, "rate_spreads")
drawdowns = table(data, "drawdowns")
source_summary = table(data, "source_summary")
anchor_date = latest_timestamp(metadata, levels, changes)

st.caption(f"Latest available data: {metadata.get('latest_date', 'unknown')} | Earliest stored data: {metadata.get('earliest_date', 'unknown')}")

tabs = st.tabs(["Overview", "Correlation", "Rates Curve", "Asset Detail", "Data Health"])

with tabs[0]:
    st.markdown("Daily cross-asset monitor. Price assets show returns; rates show basis-point changes.")
    ordered_keys = ["sp500", "nasdaq", "us10y", "sofr", "gold", "silver", "oil", "bitcoin"]
    metric_rows = moves.set_index("key").reindex([key for key in ordered_keys if key in set(moves["key"])])
    cols = st.columns(4)
    for i, row in enumerate(metric_rows.itertuples()):
        cols[i % 4].metric(
            row.label,
            fmt_move(row.move_1d, row.change_unit),
            f"21D vol {fmt_vol(row.vol_21d, row.change_unit)}",
            help=f"Source: {row.source} / {row.symbol}",
        )

    if not moves.empty:
        st.dataframe(styled_moves_table(moves), use_container_width=True)

    overview_lookback = st.radio("Return and volatility lookback", LOOKBACKS, index=4, horizontal=True, key="overview_lookback")
    price_levels = levels[levels["unit"] == "price"].copy()
    if not price_levels.empty:
        price_levels = filter_lookback(price_levels, overview_lookback, anchor_date)
        price_levels["cumulative_return"] = price_levels.groupby("key")["level"].transform(lambda s: s / s.iloc[0] - 1)
        left, right = st.columns(2)
        left.plotly_chart(
            px.line(price_levels, x="date", y="cumulative_return", color="label", markers=True, title=f"Cumulative Return ({overview_lookback})"),
            use_container_width=True,
        )
        price_vol = volatility[(volatility["volatility_unit"] == "return_vol_annualized") & (volatility["window"] == 21)].copy()
        price_vol = filter_lookback(price_vol, overview_lookback, anchor_date)
        if not price_vol.empty:
            right.plotly_chart(
                px.line(price_vol, x="date", y="volatility", color="label", markers=True, title=f"21D Annualized Volatility ({overview_lookback})"),
                use_container_width=True,
            )

    if not moves.empty:
        z = moves.dropna(subset=["zscore_1d"]).copy()
        if not z.empty:
            z["abs_zscore"] = z["zscore_1d"].abs()
            st.plotly_chart(
                px.bar(z.sort_values("abs_zscore", ascending=False), x="label", y="zscore_1d", color="category", title="Latest Daily Move Z-Score"),
                use_container_width=True,
            )

with tabs[1]:
    st.markdown("Correlations use daily returns for price assets and daily basis-point changes for curve factors. Raw Treasury tenors are summarized into level, slope, curvature, and SOFR.")
    windows = sorted(correlations["window"].dropna().unique()) if not correlations.empty else []
    selected_window = st.selectbox("Window", windows, index=min(1, len(windows) - 1) if windows else 0) if windows else None
    if selected_window is not None:
        heat = correlations[correlations["window"] == selected_window].pivot(index="row_label", columns="col_label", values="correlation")
        heat_fig = px.imshow(
            heat,
            zmin=-1,
            zmax=1,
            color_continuous_scale="RdBu_r",
            title=f"{int(selected_window)}-Day Cross-Asset Correlation",
            height=760,
            text_auto=".2f",
        )
        heat_fig.update_layout(font=dict(size=13), margin=dict(l=90, r=40, t=80, b=90))
        heat_fig.update_xaxes(tickangle=40)
        st.plotly_chart(
            heat_fig,
            use_container_width=True,
        )
    if not rolling_correlations.empty:
        rolling_lookback = st.radio("Rolling correlation lookback", LOOKBACKS, index=6, horizontal=True, key="rolling_corr_lookback")
        pair = st.selectbox("Rolling pair", sorted(rolling_correlations["pair"].unique()))
        pair_data = rolling_correlations[rolling_correlations["pair"] == pair]
        pair_data = filter_lookback(pair_data, rolling_lookback, anchor_date)
        st.plotly_chart(
            px.line(pair_data, x="date", y="correlation", color="window", title=f"Rolling Correlation: {pair}"),
            use_container_width=True,
        )

with tabs[2]:
    st.markdown("Treasury yields are FRED percent levels. For macro comparison, use curve factors: level, slope, curvature, and SOFR.")
    factor_lookback = st.radio("Curve factor lookback", LOOKBACKS, index=4, horizontal=True, key="curve_factor_lookback")
    if not curve_factors.empty:
        factor_data = filter_lookback(curve_factors, factor_lookback, anchor_date)
        factor_data = normalize_by_key(factor_data, "level", "normalized_level")
        st.plotly_chart(
            px.line(factor_data, x="date", y="normalized_level", color="label", markers=True, title=f"Normalized Curve Factors, Z-Score ({factor_lookback})"),
            use_container_width=True,
        )
        latest_factors = curve_factors.sort_values("date").groupby("key").tail(1).sort_values("label")
        st.dataframe(
            styled_table(latest_factors[["date", "label", "level", "change_bp", "description"]], signed_cols=["change_bp"]),
            use_container_width=True,
        )

    if not curve.empty:
        st.plotly_chart(
            px.line(curve, x="tenor_years", y="yield_percent", color="snapshot", markers=True, title="Treasury Curve: Latest vs Yesterday and History"),
            use_container_width=True,
        )
    if not curve_change.empty:
        curve_change_display = curve_change.sort_values("tenor_years")
        st.dataframe(
            styled_table(
                curve_change_display[["label", "latest_date", "latest_yield", "yesterday_date", "yesterday_yield", "change_bp"]],
                signed_cols=["change_bp"],
            ),
            use_container_width=True,
        )
    if not spreads.empty:
        spread_lookback = st.radio("Spread lookback", LOOKBACKS, index=4, horizontal=True, key="spread_lookback")
        spread_data = filter_lookback(spreads, spread_lookback, anchor_date)
        latest_spreads = spreads.sort_values("date").groupby("spread").tail(1).sort_values("spread")
        st.dataframe(
            styled_table(
                latest_spreads[["date", "spread", "value_bp", "change_1d_bp", "description"]],
                signed_cols=["value_bp", "change_1d_bp"],
            ),
            use_container_width=True,
        )
        st.plotly_chart(px.line(spread_data, x="date", y="value_bp", color="spread", title=f"Rate Spreads ({spread_lookback})"), use_container_width=True)

with tabs[3]:
    if levels.empty:
        st.info("No asset levels available.")
    else:
        asset_labels = levels[["key", "label"]].drop_duplicates().sort_values("label")
        label_to_key = dict(zip(asset_labels["label"], asset_labels["key"]))
        label = st.selectbox("Asset", list(label_to_key))
        asset_lookback = st.radio("Asset detail lookback", LOOKBACKS, index=4, horizontal=True, key="asset_lookback")
        key = label_to_key[label]
        asset_levels = filter_lookback(levels[levels["key"] == key].sort_values("date"), asset_lookback, anchor_date)
        asset_changes = filter_lookback(changes[changes["key"] == key].sort_values("date"), asset_lookback, anchor_date)
        asset_vol = filter_lookback(volatility[(volatility["key"] == key) & (volatility["window"] == 21)].sort_values("date"), asset_lookback, anchor_date)
        left, right = st.columns(2)
        if not asset_levels.empty and asset_levels.iloc[0]["unit"] == "price":
            asset_levels["cumulative_return"] = asset_levels["level"] / asset_levels["level"].iloc[0] - 1
            left.plotly_chart(px.line(asset_levels, x="date", y="cumulative_return", markers=True, title=f"{label} Cumulative Return ({asset_lookback})"), use_container_width=True)
        else:
            left.plotly_chart(px.bar(asset_changes, x="date", y="daily_change", title=f"{label} Daily Change ({asset_lookback})"), use_container_width=True)
        if not asset_vol.empty:
            right.plotly_chart(px.line(asset_vol, x="date", y="volatility", color="window", markers=True, title=f"{label} 21D Volatility ({asset_lookback})"), use_container_width=True)
        else:
            right.info("No volatility observations are available for this lookback.")
        if key in set(drawdowns["key"]):
            dd = filter_lookback(drawdowns[drawdowns["key"] == key], asset_lookback, anchor_date)
            st.plotly_chart(px.line(dd, x="date", y="drawdown", title=f"{label} Drawdown ({asset_lookback})"), use_container_width=True)

with tabs[4]:
    st.markdown("Data lineage: yfinance market prices and FRED rates are saved locally as Parquet, then transformed into dashboard analytics.")
    st.subheader("Run Metadata")
    st.json(metadata)
    st.subheader("Source Summary")
    st.dataframe(
        styled_table(source_summary.sort_values(["category", "label"]), category_cols=["category"], precision=0),
        use_container_width=True,
    )
    st.subheader("Saved Files")
    st.write(metadata.get("files", {}))
    st.subheader("Deferred")
    st.write("Stress testing is intentionally parked for a future iteration after the macro data model and scenario definitions are clearer.")
