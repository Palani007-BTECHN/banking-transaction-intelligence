"""Tests for report artifacts and dashboard data loading helpers."""

from __future__ import annotations

import pandas as pd

from config.settings import PATHS
from dashboard.data_utils import apply_filters, format_inr, load_dashboard_data


def test_all_required_reports_exist_and_non_empty():
    required = [
        PATHS.reports_dir / "data_quality_report.csv",
        PATHS.reports_dir / "processing_summary.csv",
        PATHS.reports_dir / "suspicious_activity_report.csv",
        PATHS.reports_dir / "risk_classification_report.csv",
        PATHS.reports_dir / "account_risk_summary.csv",
        PATHS.reports_dir / "reconciliation_report.csv",
        PATHS.reports_dir / "threshold_tuning_report.csv",
    ]
    for path in required:
        assert path.exists(), f"Missing report: {path}"
        assert len(pd.read_csv(path)) > 0, f"Empty report: {path}"

    sql_csvs = list(PATHS.sql_results_dir.glob("q*.csv"))
    assert len(sql_csvs) == 15


def test_dashboard_data_loading_and_filtering():
    # Bypass streamlit cache wrapper by calling inner __wrapped__ function
    bundle = load_dashboard_data.__wrapped__()
    txns = bundle["transactions"]
    assert len(txns) > 49000
    assert "risk_category" in txns.columns
    assert "branch_name" in txns.columns

    filtered = apply_filters(txns, None, [], ["UPI"], ["Success"], [])
    assert len(filtered) > 0
    assert (filtered["transaction_mode"] == "UPI").all()
    assert (filtered["transaction_status"] == "Success").all()


def test_format_inr():
    assert "Cr" in format_inr(25_000_000)
    assert "L" in format_inr(350_000)
    assert format_inr(1250) == "₹1,250.00"
