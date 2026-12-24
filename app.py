"""Interactive Streamlit dashboard for commodity price analysis and forecasting."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from crop_engine.data import DataValidationError, normalize_price_data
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
    .block-container {padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1500px;}
    [data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,.18);}
    .hero {padding: 1.35rem 1.5rem; border: 1px solid rgba(128,128,128,.22);
           border-radius: 18px; margin-bottom: 1.2rem;}
    .hero-kicker {font-size: .76rem; letter-spacing: .14em; text-transform: uppercase;
                  opacity: .72; font-weight: 700;}
    .hero h1 {font-size: clamp(1.8rem, 4vw, 2.65rem); margin: .3rem 0 .45rem 0;}
    .hero p {margin: 0; opacity: .8; max-width: 780px;}
    div[data-testid="stMetric"] {border: 1px solid rgba(128,128,128,.2);
         border-radius: 14px; padding: .9rem 1rem; background: rgba(128,128,128,.035);}
    .note {font-size: .88rem; opacity: .78;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <section class="hero">
      <div class="hero-kicker">Market intelligence workspace</div>
      <h1>CROP <span style="font-weight:400;opacity:.72">/ Commodity price analysis</span></h1>
      <p>Explore market history, validate uploaded observations, compare transparent forecasting
      baselines, and export a reproducible forecast for your selected crop and mandi.</p>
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
            "Upload commodity prices", type=("csv",), help="CSV up to 25 MB."
        )
    st.divider()
    st.markdown("### Forecast controls")

if data_source == "Upload CSV" and uploaded_file is None:
    st.info("Upload a CSV file to open the analysis workspace.")
    st.stop()

try:
    if data_source == "Demo dataset":
        prices = normalize_price_data(generate_demo_data())
        st.info(
            "Demo mode: these reproducible values are synthetic and are not actual mandi prices. "
            "Upload a verified CSV before using results for commercial decisions."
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
        prices.loc[
            prices["commodity"].eq(commodity) & prices["market"].eq(market), "unit"
        ].unique().tolist()
    )
    unit = st.selectbox("Price unit", unit_options)
    frequency_label = st.selectbox(
        "Analysis frequency", ("Monthly", "Weekly", "Daily"), index=0
    )
    frequency = {"Monthly": "MS", "Weekly": "W-SUN", "Daily": "D"}[frequency_label]
    horizon = st.slider("Forecast horizon", min_value=1, max_value=24, value=6)
    model = st.selectbox(
        "Forecasting approach",
        ("Auto", "Seasonal naive", "Trend + seasonality", "Moving average"),
    )

series = prices.loc[
    prices["commodity"].eq(commodity)
    & prices["market"].eq(market)
    & prices["unit"].eq(unit)
].sort_values("date")
try:
    result = run_forecast(
        prices,
        commodity=commodity,
        market=market,
        unit=unit,
        horizon=horizon,
        frequency=frequency,
        model=model,
    )
except (DataValidationError, ValueError) as exc:
    st.error(f"Forecast unavailable: {exc}")
    st.stop()

latest_price = float(series.iloc[-1]["price"])
previous_price = float(series.iloc[-2]["price"]) if len(series) > 1 else latest_price
change_pct = ((latest_price / previous_price) - 1) * 100 if previous_price else 0.0
first_date = pd.Timestamp(series["date"].min()).strftime("%d %b %Y")
last_date = pd.Timestamp(series["date"].max()).strftime("%d %b %Y")

metric_cols = st.columns(4)
metric_cols[0].metric("Latest observed price", f"{latest_price:,.2f}", f"{change_pct:+.2f}% vs prior record")
metric_cols[1].metric("Records loaded", f"{len(series):,}")
metric_cols[2].metric("Backtest MAE", f"{result.metrics['mae']:,.2f}")
metric_cols[3].metric("Selected model", result.selected_model)

st.markdown("### Price history and forward view")
chart = go.Figure()
chart.add_trace(
    go.Scatter(
        x=result.history["date"],
        y=result.history["price"],
        mode="lines",
        name="Observed / aggregated",
        line={"width": 2.5},
        hovertemplate="%{x|%d %b %Y}<br>%{y:,.2f}<extra></extra>",
    )
)
chart.add_trace(
    go.Scatter(
        x=result.forecast["date"],
        y=result.forecast["upper_bound"],
        mode="lines",
        line={"width": 0},
        showlegend=False,
        hoverinfo="skip",
    )
)
chart.add_trace(
    go.Scatter(
        x=result.forecast["date"],
        y=result.forecast["lower_bound"],
        mode="lines",
        line={"width": 0},
        fill="tonexty",
        fillcolor="rgba(40, 150, 110, .14)",
        name="Indicative 80% band",
        hoverinfo="skip",
    )
)
chart.add_trace(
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
chart.update_layout(
    height=440,
    margin={"l": 8, "r": 8, "t": 20, "b": 8},
    hovermode="x unified",
    legend={"orientation": "h", "y": 1.08, "x": 0},
    yaxis_title=f"Price ({unit})",
    xaxis_title=None,
    template="plotly_white",
)
st.plotly_chart(chart, use_container_width=True, config={"displaylogo": False, "responsive": True})

left, right = st.columns([1.2, 1])
with left:
    st.markdown("### Forecast output")
    output = result.forecast.copy()
    output["date"] = output["date"].dt.strftime("%Y-%m-%d")
    st.dataframe(
        output.rename(
            columns={
                "date": "Date",
                "forecast": "Forecast",
                "lower_bound": "Lower band",
                "upper_bound": "Upper band",
            }
        ).style.format(
            {"Forecast": "{:,.2f}", "Lower band": "{:,.2f}", "Upper band": "{:,.2f}"}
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
with right:
    st.markdown("### Model benchmark")
    comparison = result.comparison.rename(
        columns={"model": "Model", "mae": "MAE", "rmse": "RMSE", "mape": "MAPE %", "smape": "sMAPE %", "wape": "WAPE %"}
    )
    st.dataframe(
        comparison.style.format(
            {column: "{:,.2f}" for column in comparison.columns if column != "Model"}
        ),
        use_container_width=True,
        hide_index=True,
    )
    st.caption("Models are ranked by chronological holdout MAE. MAE / RMSE use the selected price unit; percentage metrics are expressed in %.")
    for warning in result.warnings:
        st.warning(warning)

with st.expander("Data quality and methodology"):
    st.write(f"**Selected series:** {commodity} · {market} · {unit}")
    st.write(f"**Date coverage:** {first_date} to {last_date}")
    st.write(f"**Rows in uploaded dataset:** {len(prices):,}")
    st.write(
        "Dates are parsed and sorted, prices must be finite and positive, and duplicate "
        "date/commodity/market/unit observations are rejected. The selected series is "
        "resampled to the chosen frequency; empty periods are forward-filled only from the last known observation to avoid look-ahead leakage."
    )
    st.write(
        "Auto compares seasonal-naive, trend-plus-seasonality, and moving-average baselines "
        "on the final chronological holdout and selects the lowest-MAE result. The reported "
        "band is an indicative residual-based range, not a calibrated probabilistic interval."
    )
    st.caption(
        "Forecasts are decision-support estimates, not guaranteed prices or financial advice. "
        "Validate source provenance, units, market coverage, and outliers before operational use."
    )

st.caption("CROP · Commodity intelligence · Synthetic data is for demonstration only")
