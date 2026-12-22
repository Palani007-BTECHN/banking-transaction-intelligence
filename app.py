"""Banking Transaction Intelligence System - Streamlit Dashboard Entry Point.

Launch:
    streamlit run app.py
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard.branch_analysis import render_branch_analysis
from dashboard.data_utils import (
    apply_filters,
    inject_custom_css,
    load_dashboard_data,
    to_csv_bytes,
)
from dashboard.overview import render_overview
from dashboard.risk_monitoring import render_risk_monitoring
from dashboard.transaction_analysis import render_transaction_analytics

st.set_page_config(
    page_title="Banking Transaction Intelligence System",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_custom_css()

# Load live/offline project data
try:
    bundle = load_dashboard_data()
except Exception as exc:  # noqa: BLE001
    st.error(
        f"Could not load processed datasets: {exc}\n\n"
        "Please run `python main.py all` first to generate synthetic data, run ETL, and create reports."
    )
    st.stop()

txns = bundle["transactions"]

# Sidebar Navigation & Filters
with st.sidebar:
    st.markdown("### 🏦 Banking Intelligence")
    st.caption("Transaction Monitoring & Risk Analytics")
    st.markdown("---")

    page = st.radio(
        "Navigation",
        options=[
            "Executive Overview",
            "Transaction Analytics",
            "Suspicious Activity Monitoring",
            "Branch Analytics",
        ],
        index=0,
    )

    st.markdown("---")
    st.markdown("#### Filters")

    min_dt = txns["transaction_date"].min()
    max_dt = txns["transaction_date"].max()
    default_range = (min_dt.date(), max_dt.date()) if pd.notna(min_dt) and pd.notna(max_dt) else None
    date_range = st.date_input(
        "Date Range",
        value=default_range,
        min_value=default_range[0] if default_range else None,
        max_value=default_range[1] if default_range else None,
    )

    branch_opts = sorted(txns["branch_name"].dropna().unique().tolist())
    sel_branches = st.multiselect("Branch", options=branch_opts, default=[])

    mode_opts = sorted(txns["transaction_mode"].dropna().unique().tolist())
    sel_modes = st.multiselect("Payment Mode", options=mode_opts, default=[])

    status_opts = sorted(txns["transaction_status"].dropna().unique().tolist())
    sel_statuses = st.multiselect("Transaction Status", options=status_opts, default=[])

    risk_opts = ["HIGH RISK", "MEDIUM RISK", "LOW RISK", "NORMAL"]
    sel_risks = st.multiselect("Risk Category", options=risk_opts, default=[])

    st.markdown("---")
    st.caption(f"Data Source:\n**{'MySQL Live' if bundle['mode_label'] == 'mysql' else 'Offline Demo'}**")
    st.caption("SYNTHETIC DEMONSTRATION DATA")

# Normalize single-date selection edge case
if isinstance(date_range, tuple) and len(date_range) == 2:
    eff_range = date_range
else:
    eff_range = default_range

filtered_txns = apply_filters(
    txns,
    date_range=eff_range,
    branches=sel_branches,
    modes=sel_modes,
    statuses=sel_statuses,
    risk_categories=sel_risks,
)

# Header Banner
mode_badge = "MySQL 8+ LIVE" if bundle["mode_label"] == "mysql" else "OFFLINE DEMO MODE"
st.markdown(
    f"""
    <div class="hero-banner">
        <div class="hero-title">Banking Transaction Intelligence System &mdash; {page}</div>
        <div class="hero-sub">
            {mode_badge} &nbsp;|&nbsp; Showing <strong>{len(filtered_txns):,}</strong> of <strong>{len(txns):,}</strong> validated transactions
            &nbsp;|&nbsp; SYNTHETIC DEMONSTRATION DATA (INR)
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if page == "Executive Overview":
    render_overview(filtered_txns, bundle)
elif page == "Transaction Analytics":
    render_transaction_analytics(filtered_txns, bundle)
elif page == "Suspicious Activity Monitoring":
    render_risk_monitoring(filtered_txns, bundle)
elif page == "Branch Analytics":
    render_branch_analysis(filtered_txns, bundle)

st.markdown("---")
st.caption(
    "Banking Transaction Intelligence System | Model Hackathon Day 02 | "
    "All data is synthetic demonstration data. Suspicious activity alerts are investigative indicators, not confirmed fraud."
)
