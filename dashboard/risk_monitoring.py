"""Page 3 - Suspicious Activity & Risk Monitoring (Member 4)."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.data_utils import (
    BANK_BLUE,
    BANK_DANGER,
    BANK_TEAL,
    BANK_WARN,
    RISK_COLORS,
    format_inr,
    render_kpi_card,
    style_plotly_fig,
    to_csv_bytes,
)


def render_risk_monitoring(filtered_txns: pd.DataFrame, bundle: dict[str, Any]) -> None:
    st.markdown(
        """
        <div class="alert-notice">
            <strong>Compliance Reminder:</strong> A flagged transaction or high risk score is an
            <em>alert for further investigation</em>, <strong>NOT confirmed fraud</strong>.
            Always review the rule reasons and historical account context before taking action.
        </div>
        """,
        unsafe_allow_html=True,
    )

    alerts = bundle["suspicious_alerts"].copy()
    txn_risk = bundle["txn_risk"].copy()
    account_risk = bundle["account_risk"].copy()

    if filtered_txns.empty:
        st.warning("No transactions match the selected filters.")
        return

    filtered_tids = set(filtered_txns["transaction_id"].unique())
    filtered_accs = set(filtered_txns["account_id"].unique())

    f_alerts = alerts[alerts["transaction_id"].isin(filtered_tids)] if not alerts.empty else pd.DataFrame()
    f_txn_risk = txn_risk[txn_risk["transaction_id"].isin(filtered_tids)] if not txn_risk.empty else pd.DataFrame()
    f_acc_risk = account_risk[account_risk["account_id"].isin(filtered_accs)] if not account_risk.empty else pd.DataFrame()

    # Apply sidebar risk category if user selected subset inside filtered_txns
    risk_set = set(filtered_txns["risk_category"].unique())
    if not f_txn_risk.empty and risk_set != {"NORMAL"}:
        f_txn_risk = f_txn_risk[f_txn_risk["risk_category"].isin(risk_set)]

    high_txns = int((f_txn_risk["risk_category"] == "HIGH RISK").sum()) if not f_txn_risk.empty else 0
    med_txns = int((f_txn_risk["risk_category"] == "MEDIUM RISK").sum()) if not f_txn_risk.empty else 0
    low_txns = int((f_txn_risk["risk_category"] == "LOW RISK").sum()) if not f_txn_risk.empty else 0
    high_accs = int((f_acc_risk["risk_category"] == "HIGH RISK").sum()) if not f_acc_risk.empty else 0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Unique Flagged Txns", f"{len(f_txn_risk):,}", f"{len(f_alerts):,} rule-level alert hits", variant="warn")
    with c2:
        render_kpi_card("High-Risk Transactions", f"{high_txns:,}", "Risk score 61–100", variant="danger")
    with c3:
        render_kpi_card("Medium / Low Risk", f"{med_txns:,} / {low_txns:,}", "Medium (31–60) | Low (1–30)", variant="teal")
    with c4:
        render_kpi_card("High-Risk Accounts", f"{high_accs:,}", f"Out of {len(f_acc_risk):,} flagged accounts", variant="danger")

    if f_alerts.empty:
        st.info("No suspicious activity alerts match the current filter selection.")
        return

    # Charts Row: Rule Distribution & Risk Category Distribution
    l1, r1 = st.columns(2)
    with l1:
        rule_df = (
            f_alerts.groupby(["detection_rule", "rule_name"], as_index=False)
            .size()
            .rename(columns={"size": "alert_count"})
            .sort_values("detection_rule")
        )
        fig_rule = px.bar(
            rule_df,
            x="detection_rule",
            y="alert_count",
            text_auto=",",
            hover_data=["rule_name"],
            color_discrete_sequence=[BANK_BLUE],
            labels={"detection_rule": "Detection Rule", "alert_count": "Alert Count"},
        )
        st.plotly_chart(style_plotly_fig(fig_rule, "Detection Rule Distribution (R01–R07)", height=350), width="stretch")

    with r1:
        if not f_txn_risk.empty:
            rc_df = f_txn_risk["risk_category"].value_counts().reset_index()
            rc_df.columns = ["risk_category", "count"]
            fig_rc = px.pie(
                rc_df,
                names="risk_category",
                values="count",
                hole=0.52,
                color="risk_category",
                color_discrete_map=RISK_COLORS,
            )
            fig_rc.update_traces(textposition="inside", textinfo="percent+value")
            st.plotly_chart(style_plotly_fig(fig_rc, "Consolidated Risk Category Distribution", height=350), width="stretch")

    # Risk Score Histogram + Threshold Tuning (Incident 07)
    t_alerts, t_accounts, t_tuning = st.tabs([
        "Flagged Transactions & Reasons",
        "High-Risk Accounts Summary",
        "Threshold Tuning (Incident 07)",
    ])

    with t_alerts:
        rule_filter = st.multiselect(
            "Filter by Detection Rule",
            options=sorted(f_alerts["detection_rule"].unique().tolist()),
            default=[],
            key="risk_page_rule_filter",
        )
        view_df = f_txn_risk.copy()
        if rule_filter and not view_df.empty:
            mask = view_df["triggered_rules"].apply(
                lambda s: any(r in str(s).split(", ") for r in rule_filter)
            )
            view_df = view_df[mask]
        st.dataframe(view_df.head(500), width="stretch", hide_index=True)

        e1, e2 = st.columns(2)
        with e1:
            st.download_button(
                "Download Suspicious Activity Report (Rule-Level CSV)",
                data=to_csv_bytes(f_alerts),
                file_name="suspicious_activity_report_filtered.csv",
                mime="text/csv",
                width="stretch",
            )
        with e2:
            st.download_button(
                "Download Risk Classification Report (Consolidated CSV)",
                data=to_csv_bytes(view_df),
                file_name="risk_classification_report_filtered.csv",
                mime="text/csv",
                width="stretch",
            )

    with t_accounts:
        if not f_acc_risk.empty:
            fig_sc = px.histogram(
                f_acc_risk,
                x="account_risk_score",
                nbins=20,
                color="risk_category",
                color_discrete_map=RISK_COLORS,
                labels={"account_risk_score": "Account Risk Score (1–100)", "count": "Accounts"},
            )
            st.plotly_chart(style_plotly_fig(fig_sc, "Account Risk Score Distribution", height=300), width="stretch")
            st.dataframe(f_acc_risk.head(200), width="stretch", hide_index=True)
            st.download_button(
                "Download Account Risk Summary (CSV)",
                data=to_csv_bytes(f_acc_risk),
                file_name="account_risk_summary_filtered.csv",
                mime="text/csv",
            )
        else:
            st.info("No account risk summary available.")

    with t_tuning:
        st.markdown(
            "**Incident 07 Solution:** If too many normal transactions are flagged as high risk, "
            "analysts review threshold sensitivity against historical baselines to reduce false positives "
            "without missing genuinely unusual activity."
        )
        tuning_df = bundle["tuning"]
        if not tuning_df.empty:
            fig_tun = px.line(
                tuning_df,
                x="r01_threshold_inr",
                y="flagged_count",
                markers=True,
                labels={"r01_threshold_inr": "R01 Threshold (INR)", "flagged_count": "Transactions Flagged"},
                color_discrete_sequence=[BANK_TEAL],
            )
            st.plotly_chart(style_plotly_fig(fig_tun, "R01 Alert Volume vs Threshold Sensitivity", height=320), width="stretch")
            st.dataframe(tuning_df, width="stretch", hide_index=True)
        else:
            st.info("Run detection engine to generate threshold tuning report.")
