"""Excel Interactive Dashboard & Power BI Data Pack Builder (Team Leader / Member 1).

Generates:
  1. output/Banking_Transaction_Dashboard.xlsx
     Executive-grade multi-sheet Excel workbook with:
       - KPI cards driven by REAL Excel formulas
       - 7 native interactive Excel charts (Line, Column, Bar, Doughnut)
       - AutoFiltered data tables & conditional formatting (Red/Amber/Green risk bands)
       - Full 49,797-transaction accurate summaries + filterable detail sheets
  2. output/power_bi_data/
     Clean star-schema CSVs ready for instant Power BI Desktop import.

Run:
    python -m dashboard.export_excel_powerbi
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, DoughnutChart, LineChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from config.settings import DATA_LABEL, PATHS

# Corporate Banking Palette
HEX_NAVY = "0B2545"
HEX_BLUE = "134074"
HEX_TEAL = "0E7490"
HEX_GREEN = "0F766E"
HEX_AMBER = "D97706"
HEX_RED = "B91C1C"
HEX_LIGHT_BG = "F1F5F9"
HEX_CARD_BG = "FFFFFF"
HEX_BORDER = "CBD5E1"
HEX_NOTICE_BG = "FEF3C7"
HEX_NOTICE_TXT = "78350F"
HEX_RED_BG = "FEE2E2"
HEX_AMBER_BG = "FEF3C7"
HEX_GREEN_BG = "DCFCE7"
HEX_BLUE_BG = "DBEAFE"

THIN_BORDER = Border(
    left=Side(style="thin", color=HEX_BORDER),
    right=Side(style="thin", color=HEX_BORDER),
    top=Side(style="thin", color=HEX_BORDER),
    bottom=Side(style="thin", color=HEX_BORDER),
)


def _style_header_row(ws, row_idx: int, num_cols: int, fill_hex: str = HEX_NAVY) -> None:
    fill = PatternFill("solid", fgColor=fill_hex)
    font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    for c in range(1, num_cols + 1):
        cell = ws.cell(row=row_idx, column=c)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[row_idx].height = 24


def _auto_fit_columns(ws, max_width: int = 40, min_width: int = 11) -> None:
    for col_cells in ws.columns:
        col_letter = get_column_letter(col_cells[0].column)
        best = min_width
        for cell in col_cells[:200]:  # Sample first 200 rows for speed
            val = cell.value
            if val is not None and not str(val).startswith("="):
                best = max(best, min(max_width, len(str(val)) + 3))
        ws.column_dimensions[col_letter].width = best


def _write_df_to_sheet(
    ws,
    df: pd.DataFrame,
    start_row: int = 1,
    start_col: int = 1,
    table_name: str | None = None,
    header_fill: str = HEX_BLUE,
    number_formats: dict[str, str] | None = None,
) -> tuple[int, int]:
    """Write a DataFrame with styled headers and optional Excel Table + AutoFilter."""
    cols = list(df.columns)
    for j, col_name in enumerate(cols):
        ws.cell(row=start_row, column=start_col + j, value=col_name)
    _style_header_row(ws, start_row, start_col + len(cols) - 1, fill_hex=header_fill)
    if start_col > 1:
        for c in range(1, start_col):
            ws.cell(row=start_row, column=c).fill = PatternFill(fill_type=None)
            ws.cell(row=start_row, column=c).border = Border()

    data_font = Font(name="Calibri", size=10, color="1E293B")
    fmts = number_formats or {}
    for i, row in enumerate(df.itertuples(index=False, name=None), start=start_row + 1):
        for j, val in enumerate(row):
            if pd.isna(val):
                val = None
            elif hasattr(val, "item"):
                val = val.item()
            cell = ws.cell(row=i, column=start_col + j, value=val)
            cell.font = data_font
            cell.border = THIN_BORDER
            col_name = cols[j]
            if col_name in fmts:
                cell.number_format = fmts[col_name]
            elif isinstance(val, float):
                cell.number_format = "#,##0.00"
            elif isinstance(val, int):
                cell.number_format = "#,##0"

    end_row = start_row + len(df)
    end_col = start_col + len(cols) - 1

    if table_name and len(df) > 0:
        ref = f"{get_column_letter(start_col)}{start_row}:{get_column_letter(end_col)}{end_row}"
        tbl = Table(displayName=table_name, ref=ref)
        tbl.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False,
        )
        ws.add_table(tbl)

    return end_row, end_col


def _apply_risk_conditional_formatting(ws, col_letter: str, start_row: int, end_row: int) -> None:
    if end_row < start_row:
        return
    rng = f"{col_letter}{start_row}:{col_letter}{end_row}"
    ws.conditional_formatting.add(
        rng,
        CellIsRule(
            operator="equal",
            formula=['"HIGH RISK"'],
            fill=PatternFill("solid", fgColor=HEX_RED_BG),
            font=Font(color=HEX_RED, bold=True),
        ),
    )
    ws.conditional_formatting.add(
        rng,
        CellIsRule(
            operator="equal",
            formula=['"MEDIUM RISK"'],
            fill=PatternFill("solid", fgColor=HEX_AMBER_BG),
            font=Font(color=HEX_AMBER, bold=True),
        ),
    )
    ws.conditional_formatting.add(
        rng,
        CellIsRule(
            operator="equal",
            formula=['"LOW RISK"'],
            fill=PatternFill("solid", fgColor=HEX_BLUE_BG),
            font=Font(color=HEX_BLUE, bold=True),
        ),
    )


def _draw_kpi_card(
    ws,
    top_row: int,
    left_col: int,
    span_cols: int,
    label: str,
    formula_or_value: Any,
    subtitle: str,
    accent_hex: str = HEX_BLUE,
    num_fmt: str = "#,##0",
) -> None:
    right_col = left_col + span_cols - 1
    ws.merge_cells(start_row=top_row, start_column=left_col, end_row=top_row, end_column=right_col)
    ws.merge_cells(start_row=top_row + 1, start_column=left_col, end_row=top_row + 1, end_column=right_col)
    ws.merge_cells(start_row=top_row + 2, start_column=left_col, end_row=top_row + 2, end_column=right_col)

    lbl_cell = ws.cell(row=top_row, column=left_col, value=label.upper())
    lbl_cell.font = Font(name="Calibri", size=9, bold=True, color="64748B")
    lbl_cell.alignment = Alignment(horizontal="center", vertical="center")

    val_cell = ws.cell(row=top_row + 1, column=left_col, value=formula_or_value)
    val_cell.font = Font(name="Calibri", size=17, bold=True, color=HEX_NAVY)
    val_cell.alignment = Alignment(horizontal="center", vertical="center")
    val_cell.number_format = num_fmt

    sub_cell = ws.cell(row=top_row + 2, column=left_col, value=subtitle)
    sub_cell.font = Font(name="Calibri", size=8, italic=True, color="475569")
    sub_cell.alignment = Alignment(horizontal="center", vertical="center")

    card_fill = PatternFill("solid", fgColor=HEX_CARD_BG)
    top_side = Side(style="medium", color=accent_hex)
    norm_side = Side(style="thin", color=HEX_BORDER)
    for r in range(top_row, top_row + 3):
        for c in range(left_col, right_col + 1):
            cell = ws.cell(row=r, column=c)
            cell.fill = card_fill
            cell.border = Border(
                top=top_side if r == top_row else Side(style=None),
                bottom=norm_side if r == top_row + 2 else Side(style=None),
                left=norm_side if c == left_col else Side(style=None),
                right=norm_side if c == right_col else Side(style=None),
            )
    ws.row_dimensions[top_row].height = 17
    ws.row_dimensions[top_row + 1].height = 28
    ws.row_dimensions[top_row + 2].height = 15


def export_power_bi_pack(
    branches: pd.DataFrame,
    customers: pd.DataFrame,
    accounts: pd.DataFrame,
    txns: pd.DataFrame,
    alerts: pd.DataFrame,
    txn_risk: pd.DataFrame,
    account_risk: pd.DataFrame,
    tuning: pd.DataFrame,
    out_dir: Path,
) -> Path:
    """Export clean star-schema CSVs ready for instant Power BI Desktop import."""
    out_dir.mkdir(parents=True, exist_ok=True)
    branches.to_csv(out_dir / "dim_branches.csv", index=False)
    customers.to_csv(out_dir / "dim_customers.csv", index=False)
    accounts.to_csv(out_dir / "dim_accounts.csv", index=False)
    txns.to_csv(out_dir / "fact_transactions.csv", index=False)
    if not alerts.empty:
        alerts.to_csv(out_dir / "fact_suspicious_alerts.csv", index=False)
    if not txn_risk.empty:
        txn_risk.to_csv(out_dir / "fact_risk_classification.csv", index=False)
    if not account_risk.empty:
        account_risk.to_csv(out_dir / "dim_risk_accounts.csv", index=False)
    if not tuning.empty:
        tuning.to_csv(out_dir / "agg_threshold_tuning.csv", index=False)
    return out_dir


def build_excel_and_powerbi() -> dict[str, Any]:
    """Build the interactive Excel dashboard workbook + Power BI CSV data pack."""
    PATHS.ensure_dirs()
    pbi_dir = PATHS.output_dir / "power_bi_data"
    xlsx_path = PATHS.output_dir / "Banking_Transaction_Dashboard.xlsx"

    branches = pd.read_csv(PATHS.processed_dir / "cleaned_branches.csv")
    customers = pd.read_csv(PATHS.processed_dir / "cleaned_customers.csv")
    accounts = pd.read_csv(PATHS.processed_dir / "cleaned_accounts.csv")
    txns = pd.read_csv(PATHS.processed_dir / "cleaned_transactions.csv")
    alerts = pd.read_csv(PATHS.reports_dir / "suspicious_activity_report.csv")
    txn_risk = pd.read_csv(PATHS.reports_dir / "risk_classification_report.csv")
    account_risk = pd.read_csv(PATHS.reports_dir / "account_risk_summary.csv")
    dq_report = pd.read_csv(PATHS.reports_dir / "data_quality_report.csv")
    proc_summary = pd.read_csv(PATHS.reports_dir / "processing_summary.csv")
    reconciliation = pd.read_csv(PATHS.reports_dir / "reconciliation_report.csv")
    tuning = pd.read_csv(PATHS.reports_dir / "threshold_tuning_report.csv")
    sql_summary = pd.read_csv(PATHS.sql_results_dir / "00_sql_execution_summary.csv")

    txns["transaction_date"] = pd.to_datetime(txns["transaction_date"], errors="coerce")
    txns["transaction_amount"] = pd.to_numeric(txns["transaction_amount"], errors="coerce").fillna(0.0)
    txns["month"] = txns["transaction_date"].dt.to_period("M").astype(str)

    # Enrich transactions with branch & risk category
    txns_m = txns.merge(
        accounts[["account_id", "customer_id", "branch_name", "account_status"]].drop_duplicates("account_id"),
        on="account_id",
        how="left",
    ).merge(
        txn_risk[["transaction_id", "risk_category", "risk_score", "triggered_rules"]].drop_duplicates("transaction_id"),
        on="transaction_id",
        how="left",
    )
    txns_m["risk_category"] = txns_m["risk_category"].fillna("NORMAL")
    txns_m["risk_score"] = txns_m["risk_score"].fillna(0).astype(int)
    txns_m["is_suspicious"] = txns_m["risk_category"] != "NORMAL"

    # 1. Export Power BI Star-Schema CSV Pack
    export_power_bi_pack(branches, customers, accounts, txns, alerts, txn_risk, account_risk, tuning, pbi_dir)

    # Pre-aggregate FULL 49,797-transaction tables for 100% accurate Excel formulas & charts
    daily_df = (
        txns.groupby(txns["transaction_date"].dt.strftime("%Y-%m-%d"), as_index=False)
        .agg(
            total_transactions=("transaction_id", "count"),
            debit_inr=("transaction_amount", lambda s: round(float(s[txns.loc[s.index, "transaction_type"] == "Debit"].sum()), 2)),
            credit_inr=("transaction_amount", lambda s: round(float(s[txns.loc[s.index, "transaction_type"] == "Credit"].sum()), 2)),
            failed_txns=("transaction_status", lambda s: int((s == "Failed").sum())),
        )
        .rename(columns={"transaction_date": "date"})
        .sort_values("date")
    )

    monthly_df = (
        txns.groupby("month", as_index=False)
        .agg(
            total_transactions=("transaction_id", "count"),
            debit_inr=("transaction_amount", lambda s: round(float(s[txns.loc[s.index, "transaction_type"] == "Debit"].sum()), 2)),
            credit_inr=("transaction_amount", lambda s: round(float(s[txns.loc[s.index, "transaction_type"] == "Credit"].sum()), 2)),
            success_txns=("transaction_status", lambda s: int((s == "Success").sum())),
            failed_txns=("transaction_status", lambda s: int((s == "Failed").sum())),
            pending_txns=("transaction_status", lambda s: int((s == "Pending").sum())),
        )
        .sort_values("month")
    )

    mode_df = (
        txns.groupby("transaction_mode", as_index=False)
        .agg(
            total_transactions=("transaction_id", "count"),
            total_volume_inr=("transaction_amount", lambda s: round(float(s.abs().sum()), 2)),
            failed_txns=("transaction_status", lambda s: int((s == "Failed").sum())),
        )
        .sort_values("total_transactions", ascending=False)
    )
    mode_df["failure_rate_pct"] = (mode_df["failed_txns"] / mode_df["total_transactions"]).round(4)

    status_df = txns["transaction_status"].value_counts().reset_index()
    status_df.columns = ["transaction_status", "txn_count"]

    rule_df = (
        alerts.groupby(["detection_rule", "rule_name"], as_index=False)
        .size()
        .rename(columns={"size": "alert_count"})
        .sort_values("detection_rule")
    )

    risk_order = ["LOW RISK", "MEDIUM RISK", "HIGH RISK"]
    risk_band_df = pd.DataFrame(
        [
            {
                "risk_category": band,
                "flagged_transactions": int((txn_risk["risk_category"] == band).sum()),
                "flagged_accounts": int((account_risk["risk_category"] == band).sum()),
            }
            for band in risk_order
        ]
    )

    branch_df = (
        txns_m.groupby("branch_name", as_index=False, dropna=False)
        .agg(
            total_transactions=("transaction_id", "count"),
            debit_inr=("transaction_amount", lambda s: round(float(s[txns_m.loc[s.index, "transaction_type"] == "Debit"].sum()), 2)),
            credit_inr=("transaction_amount", lambda s: round(float(s[txns_m.loc[s.index, "transaction_type"] == "Credit"].sum()), 2)),
            failed_txns=("transaction_status", lambda s: int((s == "Failed").sum())),
            suspicious_txns=("is_suspicious", "sum"),
        )
        .merge(branches[["branch_name", "city", "state", "branch_manager"]], on="branch_name", how="left")
        .sort_values("total_transactions", ascending=False)
    )
    branch_df["failure_rate_pct"] = (branch_df["failed_txns"] / branch_df["total_transactions"]).round(4)

    top_accs_df = (
        txns_m.groupby(["account_id", "branch_name", "account_status"], as_index=False, dropna=False)
        .agg(
            transaction_count=("transaction_id", "count"),
            total_volume_inr=("transaction_amount", lambda s: round(float(s.abs().sum()), 2)),
            failed_txns=("transaction_status", lambda s: int((s == "Failed").sum())),
            flagged_txns=("is_suspicious", "sum"),
        )
        .sort_values("transaction_count", ascending=False)
        .head(10)
    )

    # ------------------------------------------------------------------
    # Build Excel Workbook
    # ------------------------------------------------------------------
    wb = Workbook()
    ws_dash = wb.active
    ws_dash.title = "Dashboard"
    ws_dash.views.sheetView[0].showGridLines = False

    ws_calc = wb.create_sheet("Summary_Data")
    ws_risk = wb.create_sheet("Risk_Summary")
    ws_branch = wb.create_sheet("Branch_Analytics")
    ws_top = wb.create_sheet("Top_Accounts")
    ws_sql = wb.create_sheet("SQL_Investigations")
    ws_dq = wb.create_sheet("Data_Quality_Recon")
    ws_alerts = wb.create_sheet("Suspicious_Alerts")
    ws_txn_risk = wb.create_sheet("Risk_Classification")
    ws_acc_risk = wb.create_sheet("Account_Risk")
    ws_branches = wb.create_sheet("Branches_Dim")
    ws_sample = wb.create_sheet("Transactions_Sample")

    # Tab colors
    ws_dash.sheet_properties.tabColor = HEX_NAVY
    ws_risk.sheet_properties.tabColor = HEX_RED
    ws_branch.sheet_properties.tabColor = HEX_TEAL
    ws_sql.sheet_properties.tabColor = HEX_BLUE
    ws_dq.sheet_properties.tabColor = HEX_AMBER

    # Populate Summary_Data (backing tables for all live Dashboard formulas & charts)
    monthly_end, _ = _write_df_to_sheet(
        ws_calc, monthly_df, start_row=1, start_col=1, header_fill=HEX_NAVY,
        number_formats={"debit_inr": '"₹"#,##0', "credit_inr": '"₹"#,##0'},
    )
    mode_start = monthly_end + 3
    mode_end, _ = _write_df_to_sheet(
        ws_calc, mode_df, start_row=mode_start, start_col=1, header_fill=HEX_TEAL,
        number_formats={"total_volume_inr": '"₹"#,##0', "failure_rate_pct": "0.00%"},
    )
    status_start = mode_end + 3
    status_end, _ = _write_df_to_sheet(ws_calc, status_df, start_row=status_start, start_col=1, header_fill=HEX_GREEN)

    rule_start = status_end + 3
    rule_end, _ = _write_df_to_sheet(ws_calc, rule_df, start_row=rule_start, start_col=1, header_fill=HEX_BLUE)

    rband_start = rule_end + 3
    rband_end, _ = _write_df_to_sheet(ws_calc, risk_band_df, start_row=rband_start, start_col=1, header_fill=HEX_RED)

    daily_start = rband_end + 3
    daily_end, _ = _write_df_to_sheet(
        ws_calc, daily_df, start_row=daily_start, start_col=1, header_fill=HEX_NAVY,
        number_formats={"debit_inr": '"₹"#,##0', "credit_inr": '"₹"#,##0'},
    )
    _auto_fit_columns(ws_calc)
    ws_calc.sheet_state = "visible"

    # Populate Branch_Analytics
    ws_branch.views.sheetView[0].showGridLines = True
    ws_branch.merge_cells("A1:J1")
    btitle = ws_branch["A1"]
    btitle.value = "Branch-Wise Transaction & Risk Analytics (All 25 Branches — Full 49,797 Transactions)"
    btitle.fill = PatternFill("solid", fgColor=HEX_NAVY)
    btitle.font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    btitle.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_branch.row_dimensions[1].height = 30
    br_end, _ = _write_df_to_sheet(
        ws_branch, branch_df, start_row=3, start_col=1, table_name="BranchStatsTbl", header_fill=HEX_TEAL,
        number_formats={"debit_inr": '"₹"#,##0.00', "credit_inr": '"₹"#,##0.00', "failure_rate_pct": "0.00%"},
    )
    # Totals row using Excel SUM formulas
    tot_r = br_end + 1
    ws_branch.cell(row=tot_r, column=1, value="TOTAL").font = Font(bold=True, color=HEX_NAVY)
    ws_branch.cell(row=tot_r, column=2, value=f"=SUM(B4:B{br_end})").number_format = "#,##0"
    ws_branch.cell(row=tot_r, column=3, value=f"=SUM(C4:C{br_end})").number_format = '"₹"#,##0.00'
    ws_branch.cell(row=tot_r, column=4, value=f"=SUM(D4:D{br_end})").number_format = '"₹"#,##0.00'
    ws_branch.cell(row=tot_r, column=5, value=f"=SUM(E4:E{br_end})").number_format = "#,##0"
    ws_branch.cell(row=tot_r, column=6, value=f"=SUM(F4:F{br_end})").number_format = "#,##0"
    ws_branch.cell(row=tot_r, column=10, value=f"=E{tot_r}/B{tot_r}").number_format = "0.00%"
    for c in range(1, 11):
        cell = ws_branch.cell(row=tot_r, column=c)
        cell.font = Font(bold=True, color=HEX_NAVY)
        cell.fill = PatternFill("solid", fgColor=HEX_LIGHT_BG)
        cell.border = THIN_BORDER
    ws_branch.freeze_panes = "A4"
    _auto_fit_columns(ws_branch)

    # Populate Top_Accounts
    ws_top.merge_cells("A1:G1")
    tt = ws_top["A1"]
    tt.value = "Top 10 Most Active Accounts (Full Dataset)"
    tt.fill = PatternFill("solid", fgColor=HEX_NAVY)
    tt.font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    tt.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_top.row_dimensions[1].height = 30
    _write_df_to_sheet(
        ws_top, top_accs_df, start_row=3, start_col=1, table_name="TopAccountsTbl", header_fill=HEX_BLUE,
        number_formats={"total_volume_inr": '"₹"#,##0.00'},
    )
    ws_top.freeze_panes = "A4"
    _auto_fit_columns(ws_top)

    # Populate Risk_Summary + Incident 07 Tuning Chart
    ws_risk.merge_cells("A1:G1")
    rt = ws_risk["A1"]
    rt.value = "Risk Classification Summary & False-Positive Threshold Tuning (Incident 07)"
    rt.fill = PatternFill("solid", fgColor=HEX_NAVY)
    rt.font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    rt.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_risk.row_dimensions[1].height = 30

    ws_risk.merge_cells("A2:G2")
    rn = ws_risk["A2"]
    rn.value = "REMINDER: Suspicious activity alerts are investigative indicators — NOT confirmed fraud."
    rn.fill = PatternFill("solid", fgColor=HEX_NOTICE_BG)
    rn.font = Font(name="Calibri", size=10, bold=True, color=HEX_NOTICE_TXT)
    rn.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_risk.row_dimensions[2].height = 22

    _write_df_to_sheet(ws_risk, risk_band_df, start_row=4, start_col=1, header_fill=HEX_RED)
    _apply_risk_conditional_formatting(ws_risk, "A", 5, 7)
    _write_df_to_sheet(ws_risk, rule_df, start_row=10, start_col=1, header_fill=HEX_BLUE)
    tun_end, _ = _write_df_to_sheet(
        ws_risk, tuning, start_row=20, start_col=1, header_fill=HEX_TEAL,
        number_formats={"r01_threshold_inr": '"₹"#,##0', "flagged_pct_of_txns": "0.000"},
    )
    ch_tun = LineChart()
    ch_tun.title = "Incident 07: R01 Alert Volume vs Threshold (INR)"
    ch_tun.y_axis.title = "Flagged Txns"
    ch_tun.x_axis.title = "Threshold (INR)"
    ch_tun.add_data(Reference(ws_risk, min_col=2, min_row=20, max_row=tun_end), titles_from_data=True)
    ch_tun.set_categories(Reference(ws_risk, min_col=1, min_row=21, max_row=tun_end))
    ch_tun.series[0].graphicalProperties.line.solidFill = HEX_RED
    ch_tun.height = 9
    ch_tun.width = 16
    ws_risk.add_chart(ch_tun, "G4")
    _auto_fit_columns(ws_risk)

    # Populate SQL_Investigations
    ws_sql.merge_cells("A1:E1")
    st_cell = ws_sql["A1"]
    st_cell.value = "15 SQL Investigation Queries — Execution Summary (reports/sql_investigation_results/)"
    st_cell.fill = PatternFill("solid", fgColor=HEX_NAVY)
    st_cell.font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    st_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_sql.row_dimensions[1].height = 30
    _write_df_to_sheet(ws_sql, sql_summary, start_row=3, start_col=1, table_name="SqlSummaryTbl", header_fill=HEX_BLUE)
    ws_sql.freeze_panes = "A4"
    _auto_fit_columns(ws_sql, max_width=52)

    # Populate Data_Quality_Recon
    ws_dq.merge_cells("A1:G1")
    dqt = ws_dq["A1"]
    dqt.value = "ETL Processing Summary, Data Quality Issues & Incident 06 Count Reconciliation"
    dqt.fill = PatternFill("solid", fgColor=HEX_NAVY)
    dqt.font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    dqt.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_dq.row_dimensions[1].height = 30
    p_end, _ = _write_df_to_sheet(ws_dq, proc_summary, start_row=3, start_col=1, header_fill=HEX_GREEN)
    r_end, _ = _write_df_to_sheet(ws_dq, reconciliation, start_row=p_end + 3, start_col=1, header_fill=HEX_AMBER)
    _write_df_to_sheet(ws_dq, dq_report, start_row=r_end + 3, start_col=1, header_fill=HEX_BLUE)
    _auto_fit_columns(ws_dq, max_width=48)

    # Populate Suspicious_Alerts, Risk_Classification, Account_Risk, Branches_Dim
    al_end, _ = _write_df_to_sheet(
        ws_alerts, alerts, start_row=1, start_col=1, table_name="AlertsTbl", header_fill=HEX_RED,
        number_formats={"transaction_amount": '"₹"#,##0.00'},
    )
    _apply_risk_conditional_formatting(ws_alerts, "J", 2, al_end)
    ws_alerts.freeze_panes = "A2"
    _auto_fit_columns(ws_alerts, max_width=44)

    rc_end, _ = _write_df_to_sheet(
        ws_txn_risk, txn_risk, start_row=1, start_col=1, table_name="RiskClassTbl", header_fill=HEX_NAVY,
        number_formats={"transaction_amount": '"₹"#,##0.00'},
    )
    _apply_risk_conditional_formatting(ws_txn_risk, "I", 2, rc_end)
    ws_txn_risk.freeze_panes = "A2"
    _auto_fit_columns(ws_txn_risk, max_width=46)

    ar_end, _ = _write_df_to_sheet(
        ws_acc_risk, account_risk, start_row=1, start_col=1, table_name="AccountRiskTbl", header_fill=HEX_TEAL,
        number_formats={"total_flagged_amount_inr": '"₹"#,##0.00'},
    )
    _apply_risk_conditional_formatting(ws_acc_risk, "H", 2, ar_end)
    ws_acc_risk.freeze_panes = "A2"
    _auto_fit_columns(ws_acc_risk)

    _write_df_to_sheet(ws_branches, branches, start_row=1, start_col=1, table_name="BranchesDimTbl", header_fill=HEX_BLUE)
    ws_branches.freeze_panes = "A2"
    _auto_fit_columns(ws_branches)

    # Transactions_Sample (first 5,000 rows for snappy Excel opening; KPIs/charts reflect ALL 49,797!)
    sample_cols = [
        "transaction_id", "account_id", "branch_name", "transaction_date", "transaction_time",
        "transaction_type", "transaction_amount", "transaction_mode", "merchant_name",
        "transaction_location", "transaction_status", "risk_category", "risk_score", "triggered_rules",
    ]
    sample_df = txns_m[sample_cols].head(5000).copy()
    sample_df["transaction_date"] = sample_df["transaction_date"].dt.strftime("%Y-%m-%d")
    ws_sample.merge_cells("A1:N1")
    sn = ws_sample["A1"]
    sn.value = "Transaction Detail Sample (First 5,000 of 49,797 Valid Rows — Use output/power_bi_data/fact_transactions.csv for Full 49,797 Rows)"
    sn.fill = PatternFill("solid", fgColor=HEX_TEAL)
    sn.font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    sn.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_sample.row_dimensions[1].height = 22
    s_end, _ = _write_df_to_sheet(
        ws_sample, sample_df, start_row=2, start_col=1, table_name="TxnSampleTbl", header_fill=HEX_NAVY,
        number_formats={"transaction_amount": '"₹"#,##0.00'},
    )
    _apply_risk_conditional_formatting(ws_sample, "L", 3, s_end)
    ws_sample.freeze_panes = "A3"
    _auto_fit_columns(ws_sample, max_width=28)

    # ------------------------------------------------------------------
    # Design Executive DASHBOARD Sheet (Landing Page)
    # ------------------------------------------------------------------
    for col_idx in range(1, 17):
        ws_dash.column_dimensions[get_column_letter(col_idx)].width = 11.5
    ws_dash.column_dimensions["A"].width = 2.5

    # Fill background soft slate
    bg_fill = PatternFill("solid", fgColor=HEX_LIGHT_BG)
    for r in range(1, 68):
        for c in range(1, 18):
            ws_dash.cell(row=r, column=c).fill = bg_fill

    # Hero Banner
    ws_dash.merge_cells("B2:P3")
    hero = ws_dash["B2"]
    hero.value = "BANKING TRANSACTION INTELLIGENCE SYSTEM — EXECUTIVE EXCEL DASHBOARD"
    hero.fill = PatternFill("solid", fgColor=HEX_NAVY)
    hero.font = Font(name="Calibri", size=16, bold=True, color="FFFFFF")
    hero.alignment = Alignment(horizontal="center", vertical="center")
    ws_dash.row_dimensions[2].height = 22
    ws_dash.row_dimensions[3].height = 20

    ws_dash.merge_cells("B4:P4")
    sub = ws_dash["B4"]
    sub.value = f"{DATA_LABEL}  |  All KPIs & Charts Reflect Full 49,797 Validated Transactions  |  Alerts Are NOT Confirmed Fraud"
    sub.fill = PatternFill("solid", fgColor=HEX_TEAL)
    sub.font = Font(name="Calibri", size=9.5, italic=True, color="FFFFFF")
    sub.alignment = Alignment(horizontal="center", vertical="center")
    ws_dash.row_dimensions[4].height = 19
    ws_dash.row_dimensions[5].height = 10

    # KPI Row 1 (linked via real Excel formulas to Summary_Data!)
    _draw_kpi_card(ws_dash, 6, 2, 4, "Total Transactions", f"=SUM(Summary_Data!B2:B{monthly_end})", "Cleaned & validated records", HEX_BLUE, "#,##0")
    _draw_kpi_card(ws_dash, 6, 6, 4, "Total Debit Volume", f"=SUM(Summary_Data!C2:C{monthly_end})", "Cumulative INR outflow", HEX_TEAL, '"₹"#,##0')
    _draw_kpi_card(ws_dash, 6, 10, 4, "Total Credit Volume", f"=SUM(Summary_Data!D2:D{monthly_end})", "Cumulative INR inflow", HEX_GREEN, '"₹"#,##0')
    _draw_kpi_card(ws_dash, 6, 14, 3, "Suspicious Txns", f"=SUM(Summary_Data!B{rband_start + 1}:B{rband_end})", "Unique flagged (review)", HEX_AMBER, "#,##0")
    ws_dash.row_dimensions[9].height = 8

    # KPI Row 2 (linked via real Excel formulas!)
    _draw_kpi_card(ws_dash, 10, 2, 4, "Successful Transactions", f"=SUM(Summary_Data!E2:E{monthly_end})", "Completed settlements", HEX_GREEN, "#,##0")
    _draw_kpi_card(ws_dash, 10, 6, 4, "Failed Transactions", f"=SUM(Summary_Data!F2:F{monthly_end})", "Failed attempts", HEX_RED, "#,##0")
    _draw_kpi_card(ws_dash, 10, 10, 4, "Pending Transactions", f"=SUM(Summary_Data!G2:G{monthly_end})", "In-flight / pending", HEX_AMBER, "#,##0")
    _draw_kpi_card(ws_dash, 10, 14, 3, "High-Risk Accounts", f"=Summary_Data!C{rband_end}", "Score 61–100 (priority)", HEX_RED, "#,##0")

    # Chart 1: Daily Transaction Trend (Line)
    c_daily = LineChart()
    c_daily.title = "Daily Transaction Volume Trend"
    c_daily.style = 10
    c_daily.y_axis.title = "Transactions"
    c_daily.add_data(Reference(ws_calc, min_col=2, min_row=daily_start, max_row=daily_end), titles_from_data=True)
    c_daily.set_categories(Reference(ws_calc, min_col=1, min_row=daily_start + 1, max_row=daily_end))
    c_daily.series[0].graphicalProperties.line.solidFill = HEX_BLUE
    c_daily.legend = None
    c_daily.width = 21
    c_daily.height = 9.5
    ws_dash.add_chart(c_daily, "B14")

    # Chart 2: Transaction Status Mix (Doughnut)
    c_status = DoughnutChart()
    c_status.title = "Transaction Status Mix"
    c_status.add_data(Reference(ws_calc, min_col=2, min_row=status_start, max_row=status_end), titles_from_data=True)
    c_status.set_categories(Reference(ws_calc, min_col=1, min_row=status_start + 1, max_row=status_end))
    c_status.dataLabels = DataLabelList()
    c_status.dataLabels.showPercent = True
    c_status.dataLabels.showCatName = False
    c_status.holeSize = 55
    c_status.width = 11.5
    c_status.height = 9.5
    ws_dash.add_chart(c_status, "L14")

    # Chart 3: Monthly Debit vs Credit (Clustered Column)
    c_monthly = BarChart()
    c_monthly.type = "col"
    c_monthly.grouping = "clustered"
    c_monthly.title = "Monthly Debit vs Credit Volume (INR)"
    c_monthly.y_axis.title = "INR"
    c_monthly.add_data(Reference(ws_calc, min_col=3, max_col=4, min_row=1, max_row=monthly_end), titles_from_data=True)
    c_monthly.set_categories(Reference(ws_calc, min_col=1, min_row=2, max_row=monthly_end))
    c_monthly.series[0].graphicalProperties.solidFill = HEX_BLUE
    c_monthly.series[1].graphicalProperties.solidFill = HEX_GREEN
    c_monthly.width = 16.5
    c_monthly.height = 9.5
    ws_dash.add_chart(c_monthly, "B31")

    # Chart 4: Payment Mode Distribution (Column)
    c_mode = BarChart()
    c_mode.type = "col"
    c_mode.title = "Transactions by Payment Mode"
    c_mode.y_axis.title = "Transactions"
    c_mode.add_data(Reference(ws_calc, min_col=2, min_row=mode_start, max_row=mode_end), titles_from_data=True)
    c_mode.set_categories(Reference(ws_calc, min_col=1, min_row=mode_start + 1, max_row=mode_end))
    c_mode.series[0].graphicalProperties.solidFill = HEX_TEAL
    c_mode.legend = None
    c_mode.width = 16
    c_mode.height = 9.5
    ws_dash.add_chart(c_mode, "J31")

    # Chart 5: Suspicious Detection Rules R01-R07 (Column)
    c_rules = BarChart()
    c_rules.type = "col"
    c_rules.title = "Suspicious Alerts by Rule (R01–R07)"
    c_rules.y_axis.title = "Alert Count"
    c_rules.add_data(Reference(ws_calc, min_col=3, min_row=rule_start, max_row=rule_end), titles_from_data=True)
    c_rules.set_categories(Reference(ws_calc, min_col=1, min_row=rule_start + 1, max_row=rule_end))
    c_rules.series[0].graphicalProperties.solidFill = HEX_BLUE
    c_rules.legend = None
    c_rules.width = 16.5
    c_rules.height = 9.5
    ws_dash.add_chart(c_rules, "B48")

    # Chart 6: Risk Category Distribution (Column)
    c_risk = BarChart()
    c_risk.type = "col"
    c_risk.title = "Flagged Transactions & Accounts by Risk Band"
    c_risk.add_data(Reference(ws_calc, min_col=2, max_col=3, min_row=rband_start, max_row=rband_end), titles_from_data=True)
    c_risk.set_categories(Reference(ws_calc, min_col=1, min_row=rband_start + 1, max_row=rband_end))
    c_risk.series[0].graphicalProperties.solidFill = HEX_RED
    c_risk.series[1].graphicalProperties.solidFill = HEX_AMBER
    c_risk.width = 16
    c_risk.height = 9.5
    ws_dash.add_chart(c_risk, "J48")

    # Chart 7: Top 12 Branches (Horizontal Bar)
    c_br = BarChart()
    c_br.type = "bar"
    c_br.title = "Top 12 Branches by Transaction Count"
    c_br.add_data(Reference(ws_branch, min_col=2, min_row=3, max_row=15), titles_from_data=True)
    c_br.set_categories(Reference(ws_branch, min_col=1, min_row=4, max_row=15))
    c_br.series[0].graphicalProperties.solidFill = HEX_TEAL
    c_br.legend = None
    c_br.width = 33
    c_br.height = 10
    ws_dash.add_chart(c_br, "B65")

    wb.save(xlsx_path)

    return {
        "excel_path": str(xlsx_path),
        "excel_size_kb": round(xlsx_path.stat().st_size / 1024, 1),
        "sheets": wb.sheetnames,
        "power_bi_dir": str(pbi_dir),
        "power_bi_files": sorted(p.name for p in pbi_dir.glob("*.csv")),
    }


if __name__ == "__main__":
    res = build_excel_and_powerbi()
    print("=" * 68)
    print("EXCEL DASHBOARD & POWER BI DATA PACK BUILT")
    print("=" * 68)
    print(f"Excel Workbook : {res['excel_path']} ({res['excel_size_kb']} KB)")
    print(f"Sheets ({len(res['sheets'])})     : {', '.join(res['sheets'])}")
    print(f"Power BI Pack  : {res['power_bi_dir']}")
    print(f"Power BI CSVs  : {', '.join(res['power_bi_files'])}")
    print("=" * 68)
