"""Page 4 - Branch & Location Analytics (Member 4)."""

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
    format_inr,
    render_kpi_card,
    style_plotly_fig,
    to_csv_bytes,
)


def render_branch_analysis(filtered_txns: pd.DataFrame, bundle: dict[str, Any]) -> None:
    if filtered_txns.empty:
        st.warning("No transactions match the selected filters.")
        return

    df = filtered_txns.copy()
    branch_meta = bundle["branches"][["branch_name", "city", "state", "branch_manager"]].drop_duplicates("branch_name")

    branch_stats = (
        df.groupby("branch_name", as_index=False, dropna=False)
        .agg(
            transaction_count=("transaction_id", "count"),
            debit_amount=("transaction_amount", lambda s: s[df.loc[s.index, "transaction_type"] == "Debit"].sum()),
            credit_amount=("transaction_amount", lambda s: s[df.loc[s.index, "transaction_type"] == "Credit"].sum()),
            failed_txns=("transaction_status", lambda s: int((s == "Failed").sum())),
            suspicious_txns=("is_suspicious", "sum"),
        )
        .merge(branch_meta, on="branch_name", how="left")
        .sort_values("transaction_count", ascending=False)
    )
    branch_stats["total_volume"] = branch_stats["debit_amount"].abs() + branch_stats["credit_amount"].abs()
    branch_stats["failure_rate_pct"] = (branch_stats["failed_txns"] / branch_stats["transaction_count"] * 100).round(2)

    top_branch = branch_stats.iloc[0] if not branch_stats.empty else None
    top_susp_branch = branch_stats.sort_values("suspicious_txns", ascending=False).iloc[0] if not branch_stats.empty else None

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Active Branches", f"{len(branch_stats):,}", f"of {len(branch_meta):,} total branches")
    with c2:
        render_kpi_card(
            "Top Volume Branch",
            str(top_branch["city"]) if top_branch is not None else "N/A",
            f"{int(top_branch['transaction_count']):,} txns" if top_branch is not None else "",
            variant="teal",
        )
    with c3:
        render_kpi_card(
            "Most Flagged Branch",
            str(top_susp_branch["city"]) if top_susp_branch is not None else "N/A",
            f"{int(top_susp_branch['suspicious_txns']):,} alerts" if top_susp_branch is not None else "",
            variant="danger",
        )
    with c4:
        distinct_locs = int(df["transaction_location"].replace("", pd.NA).dropna().nunique())
        render_kpi_card("Transaction Locations", f"{distinct_locs:,}", "Unique cities/locations observed", variant="success")

    # Branch Count & Debit vs Credit Comparison
    b1, b2 = st.columns(2)
    with b1:
        fig_bc = px.bar(
            branch_stats.head(15).sort_values("transaction_count", ascending=True),
            x="transaction_count",
            y="branch_name",
            orientation="h",
            text_auto=",",
            color="suspicious_txns",
            color_continuous_scale=[[0, BANK_BLUE], [1, BANK_DANGER]],
            labels={"transaction_count": "Transaction Count", "branch_name": "Branch", "suspicious_txns": "Alerts"},
        )
        st.plotly_chart(style_plotly_fig(fig_bc, "Top 15 Branches by Transaction Count", height=440), width="stretch")

    with b2:
        dc_long = branch_stats.head(15).melt(
            id_vars=["branch_name"],
            value_vars=["debit_amount", "credit_amount"],
            var_name="type",
            value_name="amount",
        )
        dc_long["type"] = dc_long["type"].map({"debit_amount": "Debit", "credit_amount": "Credit"})
        fig_dc = px.bar(
            dc_long,
            x="branch_name",
            y="amount",
            color="type",
            barmode="group",
            color_discrete_map={"Debit": BANK_BLUE, "Credit": BANK_SUCCESS},
            labels={"branch_name": "Branch", "amount": "Amount (INR)", "type": "Type"},
        )
        fig_dc.update_xaxes(tickangle=-35)
        st.plotly_chart(style_plotly_fig(fig_dc, "Branch-wise Debit vs Credit (Top 15)", height=440), width="stretch")

    # Location Analysis
    st.subheader("Transaction Location Analysis")
    loc_df = (
        df[df["transaction_location"].notna() & (df["transaction_location"].astype(str).str.strip() != "")]
        .groupby("transaction_location", as_index=False)
        .agg(
            transaction_count=("transaction_id", "count"),
            total_volume_inr=("transaction_amount", lambda s: round(s.abs().sum(), 2)),
            flagged_txns=("is_suspicious", "sum"),
        )
        .sort_values("transaction_count", ascending=False)
    )
    l1, l2 = st.columns([1.2, 1])
    with l1:
        fig_loc = px.bar(
            loc_df.head(15),
            x="transaction_location",
            y="transaction_count",
            color="flagged_txns",
            color_continuous_scale=[[0, BANK_TEAL], [1, BANK_DANGER]],
            labels={"transaction_location": "Location", "transaction_count": "Transactions", "flagged_txns": "Flagged"},
        )
        fig_loc.update_xaxes(tickangle=-30)
        st.plotly_chart(style_plotly_fig(fig_loc, "Top 15 Transaction Locations", height=350), width="stretch")
    with l2:
        # Geographic scatter map for mapped Indian cities
        geo_pts = (
            df.dropna(subset=["location_lat", "location_lon"])
            .groupby(["transaction_location", "location_lat", "location_lon"], as_index=False)
            .agg(txns=("transaction_id", "count"), flagged=("is_suspicious", "sum"))
        )
        if not geo_pts.empty:
            fig_map = px.scatter_geo(
                geo_pts,
                lat="location_lat",
                lon="location_lon",
                size="txns",
                color="flagged",
                hover_name="transaction_location",
                scope="asia",
                color_continuous_scale=[[0, BANK_TEAL], [1, BANK_DANGER]],
            )
            fig_map.update_geos(
                center=dict(lat=21.5, lon=79.0),
                projection_scale=4.3,
                showcountries=True,
                countrycolor="#CBD5E1",
                bgcolor="rgba(248,250,252,0.8)",
            )
            st.plotly_chart(style_plotly_fig(fig_map, "Geographic Footprint (India)", height=350), width="stretch")
        else:
            st.info("No mappable coordinates in current filter selection.")

    st.subheader("Full Branch Comparison Table")
    display_cols = [
        "branch_name", "city", "state", "branch_manager",
        "transaction_count", "debit_amount", "credit_amount",
        "failed_txns", "failure_rate_pct", "suspicious_txns",
    ]
    st.dataframe(branch_stats[display_cols], width="stretch", hide_index=True)
    st.download_button(
        "Download Branch Analytics Report (CSV)",
        data=to_csv_bytes(branch_stats[display_cols]),
        file_name="branch_analytics_report.csv",
        mime="text/csv",
    )
