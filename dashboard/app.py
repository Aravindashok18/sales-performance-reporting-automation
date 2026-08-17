"""
Sales Performance Reporting Dashboard (Streamlit).

Reads the consolidated data produced by etl/pipeline.py (via the same
parameterized queries in sql/queries.py that back the Excel report) and
renders target-vs-actual tracking across regions and product lines.

Run:
    streamlit run dashboard/app.py
"""

import subprocess
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from sql.queries import get_engine, regional_summary, target_vs_actual  # noqa: E402

CONSOLIDATED_CSV = ROOT / "data" / "processed" / "consolidated_actuals.csv"

st.set_page_config(page_title="Sales Performance Reporting", layout="wide")


def run_pipeline_refresh():
    subprocess.run([sys.executable, str(ROOT / "etl" / "pipeline.py")], check=True)
    st.cache_data.clear()


@st.cache_data
def load_all():
    engine = get_engine()
    tva = target_vs_actual(engine)
    summary = regional_summary(engine)
    return tva, summary


st.title("📊 Sales Performance Reporting")
st.caption("Consolidated from 9 regional weekly spreadsheets — target vs. actual tracking.")

with st.sidebar:
    st.header("Filters")
    if st.button("🔄 Refresh data (re-run ETL)"):
        with st.spinner("Re-consolidating the 9 regional spreadsheets..."):
            run_pipeline_refresh()
        st.success("Data refreshed.")

if not CONSOLIDATED_CSV.exists():
    st.error("No consolidated data found. Run `python etl/pipeline.py` first.")
    st.stop()

tva, summary = load_all()

with st.sidebar:
    regions = st.multiselect("Region", sorted(tva["region"].unique()), default=sorted(tva["region"].unique()))
    products = st.multiselect(
        "Product line", sorted(tva["product_line"].unique()), default=sorted(tva["product_line"].unique())
    )

filtered = tva[tva["region"].isin(regions) & tva["product_line"].isin(products)]

# --- KPI row -----------------------------------------------------------------
total_actual = filtered["actual_revenue"].sum()
total_target = filtered["target_revenue"].sum()
attainment = total_actual / total_target * 100 if total_target else 0

k1, k2, k3 = st.columns(3)
k1.metric("Total actual revenue", f"${total_actual:,.0f}")
k2.metric("Total target revenue", f"${total_target:,.0f}")
k3.metric("Attainment", f"{attainment:.1f}%")

st.divider()

# --- Regional attainment --------------------------------------------------------
st.subheader("Regional attainment")
regional_filtered = summary[summary["region"].isin(regions)].sort_values("attainment_pct", ascending=False)
fig_regional = px.bar(
    regional_filtered, x="region", y="attainment_pct", color="attainment_pct",
    color_continuous_scale="RdYlGn", range_color=[80, 120],
)
fig_regional.add_hline(y=100, line_dash="dash", line_color="gray")
st.plotly_chart(fig_regional, use_container_width=True)

st.divider()

# --- Weekly target vs actual trend -----------------------------------------------
st.subheader("Weekly target vs. actual")
weekly = filtered.groupby("week_ending")[["actual_revenue", "target_revenue"]].sum().reset_index()
fig_trend = px.line(weekly, x="week_ending", y=["actual_revenue", "target_revenue"], markers=False)
st.plotly_chart(fig_trend, use_container_width=True)

st.divider()

# --- Product line breakdown --------------------------------------------------------
st.subheader("Product line breakdown")
by_product = (
    filtered.groupby("product_line")[["actual_revenue", "target_revenue"]]
    .sum()
    .reset_index()
)
by_product["attainment_pct"] = (by_product["actual_revenue"] / by_product["target_revenue"] * 100).round(1)
st.dataframe(by_product.sort_values("attainment_pct", ascending=False), use_container_width=True)
