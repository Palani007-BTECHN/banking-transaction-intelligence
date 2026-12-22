"""Page 2 - Transaction Analytics (Member 4)."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.data_utils import (
    BANK_BLUE,
    BANK_DANGER,
    BANK_SUCCESS,
    BANK_TEAL,
    STATUS_COLORS,
    format_inr,
    render_kpi_card,
    style_plotly_fig,
    to_csv_bytes,
)


def render_transaction_analytics(filtered_txns: pd.DataFrame, bundle: dict[str, Any]) -> None:
    if filtered_txns.empty:
        st.warning("No transactions match the selected filters.")
        return

    df = filtered_txns.copy()
    df["month"] = df["transaction_date"].dt.to_period("M").astype(str)
    avg_amt = float(df["transaction_amount"].abs().mean())
    median_amt = float(df["transaction_amount"].abs().median())
    debit_cnt = int((df["transaction_type"] == "Debit").sum())
    credit_cnt = int((df["transaction_type"] == "Credit").sum())

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Average Amount", format_inr(avg_amt), f"Median: {format_inr(median_amt)}")
    with c2:
        render_kpi_card("Debit Transactions", f"{debit_cnt:,}", f"{debit_cnt / len(df) * 100:.1f}% of total", variant="teal")
    with c3:
        render_kpi_card("Credit Transactions", f"{credit_cnt:,}", f"{credit_cnt / len(df) * 100:.1f}% of total", variant="success")
    with c4:
        unique_accs = int(df["account_id"].nunique())
        render_kpi_card("Active Accounts", f"{unique_accs:,}", "With >=1 transaction in range")

    # Daily & Monthly Trends
    t1, t2 = st.columns(2)
    with t1:
        daily = (
            df.groupby(["transaction_date", "transaction_type"], as_index=False)
            .agg(count=("transaction_id", "count"), amount=("transaction_amount", "sum"))
            .sort_values("transaction_date")
        )
        fig_d = px.line(
            daily,
            x="transaction_date",
            y="count",
            color="transaction_type",
            color_discrete_map={"Debit": BANK_BLUE, "Credit": BANK_SUCCESS},
            labels={"transaction_date": "Date", "count": "Transactions", "transaction_type": "Type"},
        )
        st.plotly_chart(style_plotly_fig(fig_d, "Daily Transaction Trends (Debit vs Credit)", height=360), width="stretch")

    with t2:
        monthly = (
            df.groupby(["month", "transaction_type"], as_index=False)
            .agg(amount=("transaction_amount", lambda s: s.abs().sum()), count=("transaction_id", "count"))
            .sort_values("month")
        )
        fig_m = px.bar(
            monthly,
            x="month",
            y="amount",
            color="transaction_type",
            barmode="group",
            color_discrete_map={"Debit": BANK_BLUE, "Credit": BANK_SUCCESS},
            labels={"month": "Month", "amount": "Total Volume (INR)", "transaction_type": "Type"},
        )
        st.plotly_chart(style_plotly_fig(fig_m, "Monthly Debit vs Credit Volume (INR)", height=360), width="stretch")

    # Payment Mode & Status Distribution
    m1, m2 = st.columns(2)
    with m1:
        mode_stats = (
            df.groupby("transaction_mode", as_index=False)
            .agg(
                txn_count=("transaction_id", "count"),
                total_amount=("transaction_amount", lambda s: s.abs().sum()),
                failed=("transaction_status", lambda s: (s == "Failed").sum()),
            )
            .sort_values("total_amount", ascending=False)
        )
        mode_stats["failure_rate_pct"] = (mode_stats["failed"] / mode_stats["txn_count"] * 100).round(2)
        fig_mode = px.bar(
            mode_stats,
            x="transaction_mode",
            y="total_amount",
            color="failure_rate_pct",
            color_continuous_scale="Tealgrn",
            labels={"transaction_mode": "Payment Mode", "total_amount": "Total Volume (INR)", "failure_rate_pct": "Fail %"},
        )
        st.plotly_chart(style_plotly_fig(fig_mode, "Payment Mode Volume & Failure Rate", height=350), width="stretch")

    with m2:
        st_mode = (
            df.groupby(["transaction_mode", "transaction_status"], as_index=False)
            .size()
            .rename(columns={"size": "count"})
        )
        fig_st = px.bar(
            st_mode,
            x="transaction_mode",
            y="count",
            color="transaction_status",
            barmode="stack",
            color_discrete_map=STATUS_COLORS,
            labels={"transaction_mode": "Payment Mode", "count": "Transactions", "transaction_status": "Status"},
        )
        st.plotly_chart(style_plotly_fig(fig_st, "Transaction Status Distribution by Mode", height=350), width="stretch")

    # Top 10 Active Accounts
    st.subheader("Top 10 Most Active Accounts")
    top_accs = (
        df.groupby(["account_id", "customer_name", "branch_name", "account_status"], as_index=False, dropna=False)
        .agg(
            transaction_count=("transaction_id", "count"),
            total_volume_inr=("transaction_amount", lambda s: round(s.abs().sum(), 2)),
            failed_txns=("transaction_status", lambda s: int((s == "Failed").sum())),
            flagged_txns=("is_suspicious", "sum"),
        )
        .sort_values("transaction_count", ascending=False)
        .head(10)
    )
    a_left, a_right = st.columns([1.2, 1])
    with a_left:
        fig_top = px.bar(
            top_accs.sort_values("transaction_count", ascending=True),
            x="transaction_count",
            y="account_id",
            orientation="h",
            text_auto=",",
            color="flagged_txns",
            color_continuous_scale=[[0, BANK_TEAL], [1, BANK_DANGER]],
            labels={"transaction_count": "Transaction Count", "account_id": "Account ID", "flagged_txns": "Flagged"},
        )
        st.plotly_chart(style_plotly_fig(fig_top, "Top 10 Accounts by Activity", height=360), width="stretch")
    with a_right:
        st.dataframe(top_accs, width="stretch", hide_index=True, height=360)

    # Transaction Sample Explorer + Export
    st.subheader("Filtered Transaction Ledger (Top 500 Rows)")
    display_cols = [
        "transaction_id", "account_id", "customer_name", "branch_name",
        "transaction_date", "transaction_time", "transaction_type",
        "transaction_amount", "transaction_mode", "merchant_name",
        "transaction_location", "transaction_status", "risk_category",
    ]
    available_cols = [c for c in display_cols if c in df.columns]
    st.dataframe(
        df[available_cols].sort_values(["transaction_date", "transaction_time"], ascending=False).head(500),
        width="stretch",
        hide_index=True,
    )
    st.download_button(
        "Export Filtered Transaction Analytics (CSV)",
        data=to_csv_bytes(df[available_cols]),
        file_name="transaction_analytics_export.csv",
        mime="text/csv",
    )
