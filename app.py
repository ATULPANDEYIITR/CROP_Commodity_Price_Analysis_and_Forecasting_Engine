"""Advanced Streamlit workspace for crop-price forecasting and market intelligence."""

from __future__ import annotations

import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from crop_engine.analytics import (
    build_market_scorecard,
    build_price_analytics,
    detect_price_anomalies,
)
from crop_engine.data import DataValidationError, normalize_price_data
from crop_engine.forecasting import MODEL_NAMES
from crop_engine.reporting import build_forecast_audit_report
from crop_engine.sample_data import generate_demo_data
from crop_engine.service import run_forecast

st.set_page_config(
    page_title="CROP | Commodity Intelligence",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {max-width: 1560px; padding-top: 1.4rem; padding-bottom: 3rem;}
    [data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,.18);}
    .hero {padding: 1.45rem 1.6rem; border: 1px solid rgba(128,128,128,.22);
           border-radius: 18px; margin-bottom: 1.1rem;
           background: linear-gradient(115deg, rgba(30,90,75,.09), rgba(55,80,130,.035));}
    .hero-kicker {font-size: .74rem; letter-spacing: .16em; text-transform: uppercase;
                  opacity: .72; font-weight: 750;}
    .hero h1 {font-size: clamp(1.9rem, 4vw, 2.8rem); margin: .28rem 0 .35rem 0;}
    .hero p {margin: 0; opacity: .82; max-width: 900px; line-height: 1.55;}
    div[data-testid="stMetric"] {border: 1px solid rgba(128,128,128,.2);
         border-radius: 14px; padding: .82rem .95rem; background: rgba(128,128,128,.035);}
    .section-note {font-size: .88rem; opacity: .78;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <section class="hero">
      <div class="hero-kicker">Agricultural market intelligence</div>
      <h1>CROP <span style="font-weight:400;opacity:.7">/ Intelligence platform</span></h1>
      <p>Move from validated price observations to rolling backtests, forecast uncertainty,
      market comparisons, and explainable risk signals. Every forecast is tied to a selected
      crop, mandi, price unit, frequency, and evaluation window.</p>
    </section>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("## Workspace")
    data_source = st.radio("Data source", ("Demo dataset", "Upload CSV"), index=0)
    uploaded_file = None
    if data_source == "Upload CSV":
        uploaded_file = st.file_uploader(
            "Upload commodity prices",
            type=("csv",),
            help="UTF-8 CSV, up to 25 MB.",
        )
    st.divider()
    st.markdown("### Analysis controls")

if data_source == "Upload CSV" and uploaded_file is None:
    st.info("Upload a CSV file to open the intelligence workspace.")
    st.stop()

try:
    if data_source == "Demo dataset":
        prices = normalize_price_data(generate_demo_data())
        st.info(
            "Demonstration mode: all bundled observations are synthetic, not actual mandi prices. "
            "Upload verified source data before operational use."
        )
    else:
        if uploaded_file is not None and uploaded_file.size > 25 * 1024 * 1024:
            raise DataValidationError("The uploaded file exceeds the 25 MB limit.")
        prices = normalize_price_data(pd.read_csv(uploaded_file))
except (DataValidationError, pd.errors.ParserError, UnicodeError, ValueError) as exc:
    st.error(f"Data could not be loaded: {exc}")
    st.stop()

commodities = sorted(prices["commodity"].unique().tolist())
with st.sidebar:
    commodity = st.selectbox("Commodity", commodities)
    market_options = sorted(
        prices.loc[prices["commodity"].eq(commodity), "market"].unique().tolist()
    )
    market = st.selectbox("Market / mandi", market_options)
    unit_options = sorted(
        prices.loc[prices["commodity"].eq(commodity) & prices["market"].eq(market), "unit"]
        .unique()
        .tolist()
    )
    unit = st.selectbox("Price unit", unit_options)
    frequency_label = st.selectbox(
        "Analysis frequency", ("Monthly", "Weekly", "Daily", "Quarterly"), index=0
    )
    frequency = {
        "Monthly": "MS",
        "Weekly": "W-SUN",
        "Daily": "D",
        "Quarterly": "QS",
    }[frequency_label]
    horizon = st.slider("Forecast horizon", min_value=1, max_value=24, value=6)
    model = st.selectbox("Forecasting approach", MODEL_NAMES)
    coverage = st.selectbox(
        "Empirical residual band",
        options=(0.80, 0.90, 0.95),
        index=0,
        format_func=lambda value: f"{int(value * 100)}%",
    )

try:
    selected = prices.loc[
        prices["commodity"].eq(commodity) & prices["market"].eq(market) & prices["unit"].eq(unit)
    ]
    result = run_forecast(
        selected,
        commodity=commodity,
        market=market,
        unit=unit,
        horizon=horizon,
        frequency=frequency,
        model=model,
        interval_coverage=coverage,
    )
    analytics_frame, analytics_summary = build_price_analytics(
        prices, commodity, market, unit, frequency=frequency, window=3
    )
    anomaly_frame = detect_price_anomalies(analytics_frame)
    market_scorecard = build_market_scorecard(prices, commodity, unit, frequency=frequency)
    audit_report = build_forecast_audit_report(
        prices,
        result,
        commodity=commodity,
        market=market,
        unit=unit,
        requested_model=model,
    )
except (DataValidationError, ValueError) as exc:
    st.error(f"Analysis unavailable: {exc}")
    st.stop()

latest_price = float(analytics_summary["latest_price"])
latest_change = float(analytics_summary["latest_change_pct"])
volatility = float(analytics_summary["return_volatility_pct"])
max_drawdown = float(analytics_summary["max_drawdown_pct"])
first_date = str(analytics_summary["start_date"])
last_date = str(analytics_summary["end_date"])
anomalies = anomaly_frame.loc[anomaly_frame["is_anomaly"]].copy()

overview, forecast_lab, backtesting, market_intelligence, data_quality = st.tabs(
    [
        "Executive overview",
        "Forecast lab",
        "Rolling backtesting",
        "Market intelligence",
        "Data quality",
    ]
)

with overview:
    st.markdown("### Market pulse")
    metrics = st.columns(5)
    metrics[0].metric(
        "Latest aggregated price", f"{latest_price:,.2f}", f"{latest_change:+.2f}% vs prior period"
    )
    metrics[1].metric("Return volatility", f"{volatility:.2f}%")
    metrics[2].metric("Maximum drawdown", f"{max_drawdown:.2f}%")
    metrics[3].metric("History points", f"{int(analytics_summary['observations']):,}")
    metrics[4].metric("Selected model", result.selected_model)

    history_chart = go.Figure()
    history_chart.add_trace(
        go.Scatter(
            x=analytics_frame["date"],
            y=analytics_frame["price"],
            mode="lines",
            name="Observed price",
            line={"width": 2.5},
            hovertemplate="%{x|%d %b %Y}<br>%{y:,.2f}<extra></extra>",
        )
    )
    history_chart.add_trace(
        go.Scatter(
            x=analytics_frame["date"],
            y=analytics_frame["moving_average"],
            mode="lines",
            name="3-period moving average",
            line={"width": 1.8, "dash": "dot"},
        )
    )
    history_chart.update_layout(
        height=420,
        margin={"l": 8, "r": 8, "t": 20, "b": 8},
        hovermode="x unified",
        legend={"orientation": "h", "y": 1.08, "x": 0},
        yaxis_title=f"Price ({unit})",
        template="plotly_white",
    )
    st.plotly_chart(
        history_chart,
        use_container_width=True,
        config={"displaylogo": False, "responsive": True},
    )
    left, right = st.columns([1.2, 1])
    with left:
        st.markdown("#### Price and risk indicators")
        st.write(
            f"Coverage: **{first_date} to {last_date}**. "
            f"Net change across the selected history: "
            f"**{float(analytics_summary['period_change_pct']):+.2f}%**."
        )
        st.write(
            f"Median price: **{float(analytics_summary['median_price']):,.2f} {unit}**. "
            f"Price coefficient of variation: "
            f"**{float(analytics_summary['coefficient_of_variation_pct']):.2f}%**."
        )
    with right:
        st.markdown("#### Data and model status")
        st.write(f"Rows in source dataset: **{len(prices):,}**")
        st.write(
            f"Markets for {commodity}: **{prices.loc[prices['commodity'].eq(commodity), 'market'].nunique()}**"
        )
        st.write(
            f"Rolling-origin folds: **{int(result.backtest['folds'].max()) if not result.backtest.empty else 0}**"
        )
        st.write(f"Empirical holdout interval: **{int(coverage * 100)}% residual band**")

with forecast_lab:
    st.markdown("### Forward price outlook")
    forecast_chart = go.Figure()
    forecast_chart.add_trace(
        go.Scatter(
            x=result.history["date"],
            y=result.history["price"],
            mode="lines",
            name="Observed / aggregated",
            line={"width": 2.2},
            hovertemplate="%{x|%d %b %Y}<br>%{y:,.2f}<extra></extra>",
        )
    )
    forecast_chart.add_trace(
        go.Scatter(
            x=result.forecast["date"],
            y=result.forecast["upper_bound"],
            mode="lines",
            line={"width": 0},
            showlegend=False,
            hoverinfo="skip",
        )
    )
    forecast_chart.add_trace(
        go.Scatter(
            x=result.forecast["date"],
            y=result.forecast["lower_bound"],
            mode="lines",
            line={"width": 0},
            fill="tonexty",
            fillcolor="rgba(40, 150, 110, .14)",
            name=f"Empirical {int(coverage * 100)}% residual band",
            hoverinfo="skip",
        )
    )
    forecast_chart.add_trace(
        go.Scatter(
            x=result.forecast["date"],
            y=result.forecast["forecast"],
            mode="lines+markers",
            name="Forecast",
            line={"width": 2.8, "dash": "dash"},
            marker={"size": 7},
            hovertemplate="%{x|%d %b %Y}<br>%{y:,.2f}<extra></extra>",
        )
    )
    forecast_chart.update_layout(
        height=450,
        margin={"l": 8, "r": 8, "t": 20, "b": 8},
        hovermode="x unified",
        legend={"orientation": "h", "y": 1.08, "x": 0},
        yaxis_title=f"Price ({unit})",
        template="plotly_white",
    )
    st.plotly_chart(
        forecast_chart,
        use_container_width=True,
        config={"displaylogo": False, "responsive": True},
    )
    st.caption(
        f"The band uses the {int(coverage * 100)}th percentile-style finite-sample rank "
        "of absolute holdout residuals. It is an empirical uncertainty aid, not a "
        "guaranteed interval under market regime changes."
    )
    left, right = st.columns([1.15, 1])
    with left:
        st.markdown("#### Forecast output")
        output = result.forecast.copy()
        output["date"] = output["date"].dt.strftime("%Y-%m-%d")
        st.dataframe(
            output.rename(
                columns={
                    "date": "Date",
                    "forecast": "Forecast",
                    "lower_bound": "Lower band",
                    "upper_bound": "Upper band",
                    "interval_radius": "Residual radius",
                    "interval_coverage": "Nominal coverage",
                }
            ).style.format(
                {
                    "Forecast": "{:,.2f}",
                    "Lower band": "{:,.2f}",
                    "Upper band": "{:,.2f}",
                    "Residual radius": "{:,.2f}",
                    "Nominal coverage": "{:.0%}",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )
        st.download_button(
            "Download forecast CSV",
            data=result.forecast.to_csv(index=False).encode("utf-8"),
            file_name=f"{commodity.lower()}_{market.lower()}_forecast.csv".replace(" ", "_"),
            mime="text/csv",
            use_container_width=True,
        )
        st.download_button(
            "Download forecast audit report (JSON)",
            data=json.dumps(audit_report, ensure_ascii=False, indent=2, allow_nan=False),
            file_name=f"{commodity.lower()}_{market.lower()}_audit.json".replace(" ", "_"),
            mime="application/json",
            use_container_width=True,
        )
    with right:
        st.markdown("#### Model comparison")
        comparison = result.comparison.rename(
            columns={
                "model": "Model",
                "mae": "Holdout MAE",
                "rmse": "Holdout RMSE",
                "mape": "Holdout MAPE %",
                "smape": "Holdout sMAPE %",
                "wape": "Holdout WAPE %",
                "rolling_mae": "Rolling MAE",
                "rolling_rmse": "Rolling RMSE",
                "rolling_mape": "Rolling MAPE %",
                "rolling_smape": "Rolling sMAPE %",
                "rolling_wape": "Rolling WAPE %",
                "folds": "Folds",
                "horizon": "Fold horizon",
                "fold_mae_std": "Fold MAE std",
            }
        )
        st.dataframe(comparison, use_container_width=True, hide_index=True)
        st.caption(
            "Auto selects the lowest pooled rolling-origin MAE when enough history exists. "
            "Holdout metrics describe the final chronological validation block."
        )
    if not result.validation.empty:
        st.markdown("#### Final chronological holdout")
        validation_chart = go.Figure()
        validation_chart.add_trace(
            go.Scatter(
                x=result.validation["date"],
                y=result.validation["actual"],
                mode="lines+markers",
                name="Actual",
            )
        )
        validation_chart.add_trace(
            go.Scatter(
                x=result.validation["date"],
                y=result.validation["predicted"],
                mode="lines+markers",
                name="Predicted",
            )
        )
        validation_chart.update_layout(
            height=300,
            margin={"l": 8, "r": 8, "t": 12, "b": 8},
            hovermode="x unified",
            yaxis_title=f"Price ({unit})",
            template="plotly_white",
        )
        st.plotly_chart(validation_chart, use_container_width=True)
    for warning in result.warnings:
        st.warning(warning)

with backtesting:
    st.markdown("### Expanding-window out-of-sample evaluation")
    if result.backtest.empty:
        st.info(
            "The selected history is too short for multiple rolling-origin folds. "
            "The model uses its final chronological holdout instead."
        )
    else:
        backtest_cols = st.columns(3)
        backtest_cols[0].metric("Rolling folds", int(result.backtest["folds"].max()))
        backtest_cols[1].metric("Periods per fold", int(result.backtest["horizon"].max()))
        backtest_cols[2].metric(
            "Evaluation points",
            int(result.backtest["folds"].max() * result.backtest["horizon"].max()),
        )
        st.dataframe(result.backtest, use_container_width=True, hide_index=True)
        backtest_chart = go.Figure(
            go.Bar(
                x=result.backtest["model"],
                y=result.backtest["rolling_mae"],
                text=result.backtest["rolling_mae"].map(lambda value: f"{value:,.1f}"),
                textposition="outside",
                name="Pooled rolling MAE",
            )
        )
        backtest_chart.update_layout(
            height=360,
            margin={"l": 8, "r": 8, "t": 24, "b": 8},
            yaxis_title=f"MAE ({unit})",
            xaxis_title=None,
            template="plotly_white",
            showlegend=False,
        )
        st.plotly_chart(backtest_chart, use_container_width=True)
        st.caption(
            "Each fold trains on all observations available before its test block. "
            "Test blocks are sequential and do not overlap. No random shuffling is used."
        )

with market_intelligence:
    st.markdown("### Cross-market comparison")
    st.caption(
        f"All markets are compared for {commodity} in the same unit ({unit}). "
        "Market-specific latest dates are displayed because source coverage can differ."
    )
    scorecard = market_scorecard.rename(
        columns={
            "market": "Market",
            "price_as_of": "Latest date",
            "latest_price": "Latest price",
            "period_change_pct": "Latest period change %",
            "mean_price": "Mean price",
            "median_price": "Median price",
            "return_volatility_pct": "Return volatility %",
            "observations": "Periods",
            "minimum_price": "Minimum",
            "maximum_price": "Maximum",
        }
    )
    st.dataframe(scorecard, use_container_width=True, hide_index=True)
    st.download_button(
        "Download market scorecard",
        data=market_scorecard.to_csv(index=False).encode("utf-8"),
        file_name=f"{commodity.lower()}_market_scorecard.csv".replace(" ", "_"),
        mime="text/csv",
    )
    st.markdown("#### Unusual price movements")
    anomaly_rows = anomalies.loc[:, ["date", "price", "change_pct", "robust_z_score"]].copy()
    if anomaly_rows.empty:
        st.success("No period returns crossed the robust anomaly threshold.")
    else:
        anomaly_rows["date"] = anomaly_rows["date"].dt.strftime("%Y-%m-%d")
        st.dataframe(
            anomaly_rows.rename(
                columns={
                    "date": "Date",
                    "price": "Price",
                    "change_pct": "Period change %",
                    "robust_z_score": "Robust z-score",
                }
            ).style.format(
                {"Price": "{:,.2f}", "Period change %": "{:+.2f}", "Robust z-score": "{:+.2f}"}
            ),
            use_container_width=True,
            hide_index=True,
        )
        st.caption(
            "Anomaly flags use a modified robust z-score on period-to-period returns. "
            "They identify observations for review; they do not establish fraud, error, or causation."
        )
    anomaly_chart = go.Figure()
    anomaly_chart.add_trace(
        go.Scatter(
            x=analytics_frame["date"],
            y=analytics_frame["price"],
            mode="lines",
            name="Price",
        )
    )
    if not anomalies.empty:
        anomaly_chart.add_trace(
            go.Scatter(
                x=anomalies["date"],
                y=anomalies["price"],
                mode="markers",
                name="Flagged movement",
                marker={"size": 10, "symbol": "x"},
            )
        )
    anomaly_chart.update_layout(
        height=320,
        margin={"l": 8, "r": 8, "t": 12, "b": 8},
        yaxis_title=f"Price ({unit})",
        template="plotly_white",
    )
    st.plotly_chart(anomaly_chart, use_container_width=True)

with data_quality:
    st.markdown("### Dataset integrity and coverage")
    quality_cols = st.columns(4)
    quality_cols[0].metric("Validated rows", f"{len(prices):,}")
    quality_cols[1].metric("Commodities", f"{prices['commodity'].nunique():,}")
    quality_cols[2].metric("Markets", f"{prices['market'].nunique():,}")
    quality_cols[3].metric("Price units", f"{prices['unit'].nunique():,}")
    st.success(
        "The uploaded dataset passed schema validation: required fields, dates, positive finite "
        "prices, nonblank labels, and unique date/commodity/market/unit keys."
    )
    st.write(
        f"**Source date range:** {prices['date'].min():%Y-%m-%d} to {prices['date'].max():%Y-%m-%d}"
    )
    st.write(f"**Selected series:** {commodity} · {market} · {unit}")
    st.write(f"**Aggregated observations:** {result.observations:,}")
    st.write(f"**Aggregated history range:** {first_date} to {last_date}")
    st.write(f"**Forecast run ID:** `{audit_report['run_id']}`")
    st.write(f"**Dataset SHA-256:** `{audit_report['dataset']['sha256']}`")
    st.dataframe(prices.head(100), use_container_width=True, hide_index=True)
    st.caption(
        "Validation is structural and numerical. It does not independently verify source "
        "authenticity, data licensing, mandi identity, or unit equivalence."
    )

st.caption(
    "CROP · Commodity intelligence · Synthetic demo values are illustrative only · "
    "Forecasts and anomaly flags require domain review"
)
