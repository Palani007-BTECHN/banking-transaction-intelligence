"""Page 1 - Executive Overview (Member 4)."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.data_utils import (
    BANK_BLUE,
    BANK_DANGER,
    BANK_NAVY,
    BANK_SUCCESS,
    BANK_TEAL,
    BANK_WARN,
    RISK_COLORS,
    STATUS_COLORS,
    format_inr,
    render_kpi_card,
    style_plotly_fig,
    to_csv_bytes,
)


def render_overview(filtered_txns: pd.DataFrame, bundle: dict[str, Any]) -> None:
    st.markdown(
        """
        <div class="alert-notice">
            <strong>Investigation Notice:</strong> Suspicious activity alerts are risk indicators
            requiring analyst investigation — <strong>never confirmed fraud</strong>.
        </div>
        """,
        unsafe_allow_html=True,
    )

    total_txns = len(filtered_txns)
    debit_amt = float(filtered_txns.loc[filtered_txns["transaction_type"] == "Debit", "transaction_amount"].sum())
    credit_amt = float(filtered_txns.loc[filtered_txns["transaction_type"] == "Credit", "transaction_amount"].sum())
    succ_cnt = int((filtered_txns["transaction_status"] == "Success").sum())
    fail_cnt = int((filtered_txns["transaction_status"] == "Failed").sum())
    pend_cnt = int((filtered_txns["transaction_status"] == "Pending").sum())
    susp_cnt = int(filtered_txns["is_suspicious"].sum())

    # High-risk accounts inside the filtered slice
    account_risk = bundle["account_risk"]
    if not filtered_txns.empty and not account_risk.empty:
        active_accs = set(filtered_txns["account_id"].dropna().unique())
        high_risk_accs = int(
            account_risk[
                (account_risk["account_id"].isin(active_accs))
                & (account_risk["risk_category"] == "HIGH RISK")
            ].shape[0]
        )
    else:
        high_risk_accs = 0

    # KPI Row 1
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Total Transactions", f"{total_txns:,}", "Cleaned & validated records")
    with c2:
        render_kpi_card("Total Debit Amount", format_inr(debit_amt), "Outflow volume", variant="teal")
    with c3:
        render_kpi_card("Total Credit Amount", format_inr(credit_amt), "Inflow volume", variant="success")
    with c4:
        susp_pct = (susp_cnt / total_txns * 100) if total_txns else 0.0
        render_kpi_card("Suspicious Transactions", f"{susp_cnt:,}", f"{susp_pct:.2f}% flagged for review", variant="warn")

    # KPI Row 2
    c5, c6, c7, c8 = st.columns(4)
    with c5:
        succ_pct = (succ_cnt / total_txns * 100) if total_txns else 0.0
        render_kpi_card("Successful Transactions", f"{succ_cnt:,}", f"{succ_pct:.1f}% completion", variant="success")
    with c6:
        fail_pct = (fail_cnt / total_txns * 100) if total_txns else 0.0
        render_kpi_card("Failed Transactions", f"{fail_cnt:,}", f"{fail_pct:.2f}% failure rate", variant="danger")
    with c7:
        render_kpi_card("Pending Transactions", f"{pend_cnt:,}", "Awaiting settlement", variant="warn")
    with c8:
        render_kpi_card("High-Risk Accounts", f"{high_risk_accs:,}", "Score 61–100 (priority review)", variant="danger")

    if filtered_txns.empty:
        st.warning("No transactions match the selected filters. Adjust sidebar filters to view analytics.")
        return

    # Visual Row 1: Daily Volume Trend & Status Donut
    left, right = st.columns([2.1, 1])
    with left:
        daily = (
            filtered_txns.groupby("transaction_date", as_index=False)
            .agg(total_txns=("transaction_id", "count"), volume=("transaction_amount", lambda s: s.abs().sum()))
            .sort_values("transaction_date")
        )
        fig = px.area(
            daily,
            x="transaction_date",
            y="total_txns",
            labels={"transaction_date": "Date", "total_txns": "Transactions"},
            color_discrete_sequence=[BANK_BLUE],
        )
        fig.update_traces(fillcolor="rgba(19,64,116,0.18)", line=dict(width=2.2))
        st.plotly_chart(style_plotly_fig(fig, "Daily Transaction Volume Trend", height=340), width="stretch")

    with right:
        status_df = (
            filtered_txns["transaction_status"].value_counts().reset_index()
        )
        status_df.columns = ["status", "count"]
        fig_st = px.pie(
            status_df,
            names="status",
            values="count",
            hole=0.58,
            color="status",
            color_discrete_map=STATUS_COLORS,
        )
        fig_st.update_traces(textposition="inside", textinfo="percent+label")
        st.plotly_chart(style_plotly_fig(fig_st, "Transaction Status Mix", height=340), width="stretch")

    # Visual Row 2: Payment Mode & Flagged Risk Distribution
    l2, r2 = st.columns(2)
    with l2:
        mode_df = (
            filtered_txns.groupby("transaction_mode", as_index=False)
            .agg(txns=("transaction_id", "count"), amount=("transaction_amount", lambda s: s.abs().sum()))
            .sort_values("txns", ascending=False)
        )
        fig_m = px.bar(
            mode_df,
            x="transaction_mode",
            y="txns",
            text_auto=",",
            labels={"transaction_mode": "Payment Mode", "txns": "Transaction Count"},
            color_discrete_sequence=[BANK_TEAL],
        )
        st.plotly_chart(style_plotly_fig(fig_m, "Transactions by Payment Mode", height=320), width="stretch")

    with r2:
        flagged = filtered_txns[filtered_txns["is_suspicious"]]
        if not flagged.empty:
            risk_df = flagged["risk_category"].value_counts().reset_index()
            risk_df.columns = ["risk_category", "count"]
            fig_r = px.bar(
                risk_df,
                x="risk_category",
                y="count",
                text_auto=",",
                color="risk_category",
                color_discrete_map=RISK_COLORS,
                category_orders={"risk_category": ["LOW RISK", "MEDIUM RISK", "HIGH RISK"]},
                labels={"risk_category": "Risk Category", "count": "Unique Flagged Txns"},
            )
            st.plotly_chart(style_plotly_fig(fig_r, "Suspicious Alerts by Risk Category", height=320), width="stretch")
        else:
            st.info("No suspicious transactions within the current filter selection.")

    # Processing & Data Quality Snapshot + Reconciliation
    st.subheader("Data Quality & Pipeline Health Snapshot")
    tab_proc, tab_rec = st.tabs(["ETL Processing Summary", "Count Reconciliation (Incident 06)"])
    with tab_proc:
        if not bundle["proc_summary"].empty:
            st.dataframe(bundle["proc_summary"], width="stretch", hide_index=True)
        else:
            st.info("Run ETL pipeline to populate processing summary.")
    with tab_rec:
        if not bundle["reconciliation"].empty:
            st.dataframe(bundle["reconciliation"], width="stretch", hide_index=True)
        else:
            st.info("Run reports pipeline to populate reconciliation summary.")

    # Quick Exports
    st.subheader("Download Filtered Data & Excel Dashboard")
    d1, d2, d3, d4 = st.columns(4)
    with d1:
        st.download_button(
            "Filtered Transactions (CSV)",
            data=to_csv_bytes(filtered_txns.head(50000)),
            file_name="filtered_transactions.csv",
            mime="text/csv",
            width="stretch",
        )
    with d2:
        if not bundle["txn_risk"].empty:
            st.download_button(
                "Risk Classification (CSV)",
                data=to_csv_bytes(bundle["txn_risk"]),
                file_name="risk_classification_report.csv",
                mime="text/csv",
                width="stretch",
            )
    with d3:
        if not bundle["dq_report"].empty:
            st.download_button(
                "Data Quality Report (CSV)",
                data=to_csv_bytes(bundle["dq_report"]),
                file_name="data_quality_report.csv",
                mime="text/csv",
                width="stretch",
            )
    with d4:
        from config.settings import PATHS

        xlsx_path = PATHS.output_dir / "Banking_Transaction_Dashboard.xlsx"
        if xlsx_path.exists():
            st.download_button(
                "Excel Dashboard (.xlsx)",
                data=xlsx_path.read_bytes(),
                file_name="Banking_Transaction_Dashboard.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                width="stretch",
            )
