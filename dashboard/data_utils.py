"""Shared data loading, filtering, styling, and formatting helpers for Streamlit dashboard."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import text

from config.settings import DATA_LABEL, PATHS
from src.database import get_engine

# Cohesive corporate banking palette
BANK_NAVY = "#0B2545"
BANK_BLUE = "#134074"
BANK_TEAL = "#0E7490"
BANK_SLATE = "#475569"
BANK_SUCCESS = "#0F766E"
BANK_WARN = "#D97706"
BANK_DANGER = "#B91C1C"
BANK_BG = "#F8FAFC"

RISK_COLORS = {
    "HIGH RISK": BANK_DANGER,
    "MEDIUM RISK": BANK_WARN,
    "LOW RISK": "#2563EB",
    "NORMAL": BANK_SUCCESS,
}

STATUS_COLORS = {
    "Success": BANK_SUCCESS,
    "Failed": BANK_DANGER,
    "Pending": BANK_WARN,
}


def format_inr(value: float | int) -> str:
    """Format numeric value using compact Indian numbering style (₹ Cr / ₹ L / ₹)."""
    val = float(value or 0)
    abs_val = abs(val)
    sign = "-" if val < 0 else ""
    if abs_val >= 1e7:
        return f"{sign}₹{abs_val / 1e7:,.2f} Cr"
    if abs_val >= 1e5:
        return f"{sign}₹{abs_val / 1e5:,.2f} L"
    return f"{sign}₹{abs_val:,.2f}"


def style_plotly_fig(fig: go.Figure, title: str = "", height: int = 380) -> go.Figure:
    """Apply consistent executive banking styling to Plotly figures."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=BANK_NAVY, family="Segoe UI, sans-serif")),
        height=height,
        margin=dict(l=20, r=20, t=52 if title else 28, b=36),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(248,250,252,0.8)",
        font=dict(color="#1E293B", family="Segoe UI, sans-serif", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        hoverlabel=dict(bgcolor="white", font_size=12, font_color=BANK_NAVY),
    )
    fig.update_xaxes(showgrid=False, linecolor="#CBD5E1")
    fig.update_yaxes(gridcolor="#E2E8F0", linecolor="#CBD5E1")
    return fig


def inject_custom_css() -> None:
    """Apply refined corporate banking UI styling."""
    st.markdown(
        """
        <style>
        .main .block-container {
            padding-top: 1.4rem;
            padding-bottom: 2rem;
            max-width: 1400px;
        }
        .kpi-card {
            background: linear-gradient(135deg, #FFFFFF 0%, #F8FAFC 100%);
            border: 1px solid #E2E8F0;
            border-left: 4px solid #134074;
            border-radius: 10px;
            padding: 14px 16px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
            margin-bottom: 0.7rem;
        }
        .kpi-card.danger { border-left-color: #B91C1C; }
        .kpi-card.success { border-left-color: #0F766E; }
        .kpi-card.warn { border-left-color: #D97706; }
        .kpi-card.teal { border-left-color: #0E7490; }
        .kpi-label {
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: #64748B;
            margin-bottom: 4px;
        }
        .kpi-value {
            font-size: 1.55rem;
            font-weight: 700;
            color: #0B2545;
            line-height: 1.2;
        }
        .kpi-sub {
            font-size: 0.75rem;
            color: #475569;
            margin-top: 3px;
        }
        .hero-banner {
            background: linear-gradient(90deg, #0B2545 0%, #134074 60%, #0E7490 100%);
            color: white;
            padding: 18px 24px;
            border-radius: 12px;
            margin-bottom: 1.1rem;
        }
        .hero-title {
            font-size: 1.45rem;
            font-weight: 700;
            margin: 0;
            letter-spacing: -0.01em;
        }
        .hero-sub {
            font-size: 0.88rem;
            color: #DBEAFE;
            margin-top: 4px;
        }
        .alert-notice {
            background: #FEF3C7;
            border: 1px solid #F59E0B;
            border-radius: 8px;
            padding: 10px 14px;
            font-size: 0.84rem;
            color: #78350F;
            margin-bottom: 0.9rem;
        }
        div[data-testid="stSidebar"] {
            background-color: #0B2545;
        }
        div[data-testid="stSidebar"] * {
            color: #F1F5F9;
        }
        div[data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"] * ,
        div[data-testid="stSidebar"] .stMultiSelect div[data-baseweb="select"] * ,
        div[data-testid="stSidebar"] input {
            color: #0F172A !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, subtitle: str = "", variant: str = "") -> None:
    cls = f"kpi-card {variant}".strip()
    sub_html = f'<div class="kpi-sub">{subtitle}</div>' if subtitle else ""
    st.markdown(
        f"""
        <div class="{cls}">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(ttl=300, show_spinner=False)
def load_dashboard_data() -> dict[str, Any]:
    """Load real project datasets from MySQL (when configured) or offline CSV mode."""
    engine, mode_label = get_engine()
    source_label = (
        "MySQL 8+ Live Database (Banking_Transaction_System)"
        if mode_label == "mysql"
        else "Offline Demonstration Mode (Local Processed CSV / SQLite Mirror)"
    )

    try:
        if mode_label == "mysql":
            with engine.connect() as conn:
                branches = pd.read_sql_query(text("SELECT * FROM Branches"), conn)
                customers = pd.read_sql_query(text("SELECT * FROM Customers"), conn)
                accounts = pd.read_sql_query(text("SELECT * FROM Accounts"), conn)
                txns = pd.read_sql_query(text("SELECT * FROM Transactions"), conn)
        else:
            branches = pd.read_csv(PATHS.processed_dir / "cleaned_branches.csv")
            customers = pd.read_csv(PATHS.processed_dir / "cleaned_customers.csv")
            accounts = pd.read_csv(PATHS.processed_dir / "cleaned_accounts.csv")
            txns = pd.read_csv(PATHS.processed_dir / "cleaned_transactions.csv")
    finally:
        engine.dispose()

    # Load generated monitoring reports
    suspicious_alerts = (
        pd.read_csv(PATHS.reports_dir / "suspicious_activity_report.csv")
        if (PATHS.reports_dir / "suspicious_activity_report.csv").exists()
        else pd.DataFrame()
    )
    txn_risk = (
        pd.read_csv(PATHS.reports_dir / "risk_classification_report.csv")
        if (PATHS.reports_dir / "risk_classification_report.csv").exists()
        else pd.DataFrame()
    )
    account_risk = (
        pd.read_csv(PATHS.reports_dir / "account_risk_summary.csv")
        if (PATHS.reports_dir / "account_risk_summary.csv").exists()
        else pd.DataFrame()
    )
    dq_report = (
        pd.read_csv(PATHS.reports_dir / "data_quality_report.csv")
        if (PATHS.reports_dir / "data_quality_report.csv").exists()
        else pd.DataFrame()
    )
    proc_summary = (
        pd.read_csv(PATHS.reports_dir / "processing_summary.csv")
        if (PATHS.reports_dir / "processing_summary.csv").exists()
        else pd.DataFrame()
    )
    reconciliation = (
        pd.read_csv(PATHS.reports_dir / "reconciliation_report.csv")
        if (PATHS.reports_dir / "reconciliation_report.csv").exists()
        else pd.DataFrame()
    )
    tuning = (
        pd.read_csv(PATHS.reports_dir / "threshold_tuning_report.csv")
        if (PATHS.reports_dir / "threshold_tuning_report.csv").exists()
        else pd.DataFrame()
    )

    # Enrich transactions with branch, account status, customer name, and risk category
    txns["transaction_date"] = pd.to_datetime(txns["transaction_date"], errors="coerce")
    txns["transaction_amount"] = pd.to_numeric(txns["transaction_amount"], errors="coerce").fillna(0.0)
    acc_meta = accounts[["account_id", "customer_id", "branch_name", "account_type", "account_status"]].drop_duplicates("account_id")
    cust_meta = customers[["customer_id", "customer_name"]].drop_duplicates("customer_id")
    acc_meta = acc_meta.merge(cust_meta, on="customer_id", how="left")
    txns_enriched = txns.merge(acc_meta, on="account_id", how="left")

    if not txn_risk.empty:
        risk_cols = txn_risk[["transaction_id", "risk_category", "risk_score", "triggered_rules", "reasons"]].drop_duplicates("transaction_id")
        txns_enriched = txns_enriched.merge(risk_cols, on="transaction_id", how="left")
        txns_enriched["risk_category"] = txns_enriched["risk_category"].fillna("NORMAL")
        txns_enriched["risk_score"] = txns_enriched["risk_score"].fillna(0).astype(int)
        txns_enriched["is_suspicious"] = txns_enriched["risk_category"] != "NORMAL"
    else:
        txns_enriched["risk_category"] = "NORMAL"
        txns_enriched["risk_score"] = 0
        txns_enriched["triggered_rules"] = ""
        txns_enriched["reasons"] = ""
        txns_enriched["is_suspicious"] = False

    return {
        "mode_label": mode_label,
        "source_label": source_label,
        "data_label": DATA_LABEL,
        "branches": branches,
        "customers": customers,
        "accounts": accounts,
        "transactions": txns_enriched,
        "suspicious_alerts": suspicious_alerts,
        "txn_risk": txn_risk,
        "account_risk": account_risk,
        "dq_report": dq_report,
        "proc_summary": proc_summary,
        "reconciliation": reconciliation,
        "tuning": tuning,
    }


def apply_filters(
    txns_df: pd.DataFrame,
    date_range: tuple[Any, Any] | None,
    branches: list[str],
    modes: list[str],
    statuses: list[str],
    risk_categories: list[str],
) -> pd.DataFrame:
    """Apply interactive sidebar filters consistently across all dashboard pages."""
    df = txns_df
    if date_range and len(date_range) == 2 and date_range[0] and date_range[1]:
        start_dt = pd.to_datetime(date_range[0])
        end_dt = pd.to_datetime(date_range[1])
        df = df[(df["transaction_date"] >= start_dt) & (df["transaction_date"] <= end_dt)]
    if branches:
        df = df[df["branch_name"].isin(branches)]
    if modes:
        df = df[df["transaction_mode"].isin(modes)]
    if statuses:
        df = df[df["transaction_status"].isin(statuses)]
    if risk_categories:
        df = df[df["risk_category"].isin(risk_categories)]
    return df


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")
