"""Interactive cross-market linkage and transparent scenario stress-testing page."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from crop_engine.data import DataValidationError, normalize_price_data
from crop_engine.market_linkage import (
    build_market_linkage_scorecard,
    build_market_pair_history,
)
from crop_engine.sample_data import generate_demo_data
from crop_engine.scenarios import SCENARIO_PROFILES, simulate_price_scenarios
from crop_engine.service import run_forecast

st.set_page_config(page_title="CROP | Decision Intelligence Lab", layout="wide")
st.title("Advanced Decision Intelligence Lab")
st.caption(
    "Compare market co-movement and test transparent price-shock assumptions. "
    "These diagnostics are descriptive and do not establish causality or market opportunities."
)

with st.sidebar:
    st.subheader("Decision lab inputs")
    source = st.radio("Dataset", ("Synthetic demonstration", "Upload verified CSV"))
    upload = None
    if source == "Upload verified CSV":
        upload = st.file_uploader("Commodity-price CSV", type=("csv",))

if source == "Upload verified CSV" and upload is None:
    st.info("Upload a CSV to start the decision lab.")
    st.stop()

try:
    if source == "Synthetic demonstration":
        prices = normalize_price_data(generate_demo_data())
        st.warning("Synthetic demonstration data only. These values are not actual mandi prices.")
    else:
        if upload is not None and upload.size > 25 * 1024 * 1024:
            raise DataValidationError("The uploaded file exceeds the 25 MB limit.")
        prices = normalize_price_data(pd.read_csv(upload))
except (DataValidationError, pd.errors.ParserError, UnicodeError, ValueError) as exc:
    st.error(f"Dataset could not be loaded: {exc}")
    st.stop()

commodities = sorted(prices["commodity"].unique().tolist())
with st.sidebar:
    commodity = st.selectbox("Commodity", commodities)
    commodity_rows = prices.loc[prices["commodity"].eq(commodity)]
    units = sorted(commodity_rows["unit"].unique().tolist())
    unit = st.selectbox("Comparable price unit", units)
    markets = sorted(commodity_rows.loc[commodity_rows["unit"].eq(unit), "market"].unique())
    if len(markets) < 2:
        st.error("At least two markets with this commodity and unit are required.")
        st.stop()
    market_a = st.selectbox("Market A / forecast market", markets, index=0)
    alternatives = [market for market in markets if market != market_a]
    market_b = st.selectbox("Market B", alternatives, index=0)
    frequency_label = st.selectbox("Frequency", ("Monthly", "Weekly", "Daily", "Quarterly"))
    frequency = {
        "Monthly": "MS",
        "Weekly": "W-SUN",
        "Daily": "D",
        "Quarterly": "QS",
    }[frequency_label]
    linkage_window = st.slider("Rolling correlation window", 2, 24, 6)
    max_lag = st.slider("Maximum lead / lag", 0, 12, 3)

st.divider()
linkage_tab, scenario_tab = st.tabs(["Market linkage", "Scenario stress test"])

with linkage_tab:
    st.subheader("Pairwise market linkage")
    st.write(
        f"All pairs are restricted to **{commodity}** and **{unit}**. "
        "Only dates with observed prices in both markets are retained; "
        "missing periods are not filled."
    )
    try:
        scorecard = build_market_linkage_scorecard(
            prices,
            commodity,
            unit,
            frequency=frequency,
            window=linkage_window,
            max_lag=max_lag,
        )
        history = build_market_pair_history(
            prices,
            commodity,
            unit,
            market_a,
            market_b,
            frequency=frequency,
            window=linkage_window,
        )
        st.dataframe(scorecard, use_container_width=True, hide_index=True)
        st.download_button(
            "Download linkage scorecard CSV",
            data=scorecard.to_csv(index=False).encode("utf-8"),
            file_name=f"{commodity.lower()}_market_linkages.csv".replace(" ", "_"),
            mime="text/csv",
        )
        metrics = st.columns(4)
        pair = scorecard.loc[
            scorecard["market_a"].eq(market_a) & scorecard["market_b"].eq(market_b)
        ]
        if pair.empty:
            pair = scorecard.loc[
                scorecard["market_a"].eq(market_b) & scorecard["market_b"].eq(market_a)
            ]
        if not pair.empty:
            chosen = pair.iloc[0]
            metrics[0].metric("Return correlation", f"{chosen['return_correlation']:.3f}")
            metrics[1].metric("Price correlation", f"{chosen['price_correlation']:.3f}")
            metrics[2].metric("Latest relative spread", f"{chosen['relative_spread_pct']:+.2f}%")
            metrics[3].metric(
                "Lead / lag signal",
                str(chosen["lead_lag_direction"]),
                f"{int(chosen['strongest_lead_lag_observations'])} aligned return pairs",
            )
        st.markdown(f"#### {market_a} vs {market_b}")
        price_chart = go.Figure()
        price_chart.add_trace(
            go.Scatter(x=history["date"], y=history["market_a_price"], name=market_a, mode="lines")
        )
        price_chart.add_trace(
            go.Scatter(x=history["date"], y=history["market_b_price"], name=market_b, mode="lines")
        )
        price_chart.update_layout(
            height=360,
            yaxis_title=f"Price ({unit})",
            hovermode="x unified",
            template="plotly_white",
            margin={"l": 8, "r": 8, "t": 20, "b": 8},
        )
        st.plotly_chart(price_chart, use_container_width=True)
        spread_chart = go.Figure()
        spread_chart.add_trace(
            go.Scatter(
                x=history["date"],
                y=history["relative_spread_pct"],
                name="Relative spread",
                mode="lines",
            )
        )
        spread_chart.update_layout(
            height=280,
            yaxis_title=f"({market_a} / {market_b} - 1) × 100 (%)",
            template="plotly_white",
            margin={"l": 8, "r": 8, "t": 20, "b": 8},
        )
        st.plotly_chart(spread_chart, use_container_width=True)
        correlation_chart = go.Figure()
        correlation_chart.add_trace(
            go.Scatter(
                x=history["date"],
                y=history["rolling_return_correlation"],
                name="Rolling return correlation",
                mode="lines",
            )
        )
        correlation_chart.update_layout(
            height=280,
            yaxis={"title": "Correlation", "range": [-1, 1]},
            template="plotly_white",
            margin={"l": 8, "r": 8, "t": 20, "b": 8},
        )
        st.plotly_chart(correlation_chart, use_container_width=True)
        st.caption(
            "Positive lead/lag means Market A returns are most correlated with "
            "later Market B returns; "
            "negative values indicate the reverse. Correlation and lag screening "
            "are not causal tests. "
            "Price spreads are not arbitrage signals because transport, quality, "
            "taxes, timing, and "
            "transaction costs are not modelled."
        )
    except (DataValidationError, ValueError) as exc:
        st.warning(f"Linkage analysis is unavailable for this selection: {exc}")

with scenario_tab:
    st.subheader("Forecast scenario simulator")
    st.write(
        f"Generate a baseline forecast for **{commodity} · {market_a} · {unit}**, "
        "then apply a non-compounding percentage shock path."
    )
    left, right = st.columns(2)
    with left:
        horizon = st.slider("Forecast horizon (periods)", 1, 24, 6)
        model = st.selectbox(
            "Baseline model",
            (
                "Auto",
                "Seasonal naive",
                "Trend + seasonality",
                "Holt damped trend",
                "Moving average",
            ),
        )
    with right:
        shock_pct = st.slider("Price shock (%)", -50, 100, 15)
        profile = st.selectbox(
            "Shock profile",
            SCENARIO_PROFILES,
            format_func=lambda value: {
                "one_time": "One-time shock",
                "persistent": "Persistent shock",
                "ramp": "Gradual ramp",
                "decay": "Gradual decay",
            }[value],
        )
    try:
        forecast = run_forecast(
            prices,
            commodity=commodity,
            market=market_a,
            unit=unit,
            horizon=horizon,
            frequency=frequency,
            model=model,
        )
        scenario = simulate_price_scenarios(
            forecast.forecast,
            {"User-defined stress case": {"shock_pct": shock_pct, "profile": profile}},
        )
        scenario_chart = go.Figure()
        scenario_chart.add_trace(
            go.Scatter(
                x=forecast.forecast["date"],
                y=forecast.forecast["forecast"],
                name="Baseline forecast",
                mode="lines+markers",
            )
        )
        user_case = scenario.loc[scenario["scenario"].eq("User-defined stress case")]
        scenario_chart.add_trace(
            go.Scatter(
                x=user_case["date"],
                y=user_case["scenario_forecast"],
                name="Stressed forecast",
                mode="lines+markers",
            )
        )
        scenario_chart.update_layout(
            height=400,
            yaxis_title=f"Price ({unit})",
            hovermode="x unified",
            template="plotly_white",
            margin={"l": 8, "r": 8, "t": 20, "b": 8},
        )
        st.plotly_chart(scenario_chart, use_container_width=True)
        st.dataframe(scenario, use_container_width=True, hide_index=True)
        st.download_button(
            "Download scenario paths CSV",
            data=scenario.to_csv(index=False).encode("utf-8"),
            file_name=f"{commodity.lower()}_{market_a.lower()}_scenarios.csv".replace(" ", "_"),
            mime="text/csv",
        )
        st.caption(
            "The shock is applied independently to each baseline forecast value, not compounded. "
            "This tool does not estimate supply-demand elasticities, policy transmission, "
            "probabilities, "
            "or causal effects. Treat outputs as transparent sensitivity cases only."
        )
        for warning in forecast.warnings:
            st.warning(warning)
    except (DataValidationError, ValueError) as exc:
        st.error(f"Scenario simulation is unavailable: {exc}")

st.caption(
    "CROP · Decision intelligence · Verify provenance and review assumptions before operational use"
)
