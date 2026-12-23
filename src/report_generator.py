"""Produce the detection, risk, tuning, SQL and reconciliation reports."""

from __future__ import annotations

from typing import Any

import pandas as pd

from config.settings import PATHS
from src.logging_config import get_logger
from src.risk_scoring import (
    consolidate_transactions,
    evaluate_threshold_tuning,
    score_alerts,
    summarise_accounts,
)
from src.suspicious_detection import detect_suspicious_activity

logger = get_logger(__name__)


def _load_processed() -> tuple[pd.DataFrame, pd.DataFrame]:
    txns = pd.read_csv(PATHS.processed_dir / "cleaned_transactions.csv")
    accounts = pd.read_csv(PATHS.processed_dir / "cleaned_accounts.csv")
    return txns, accounts


def run_detection_and_scoring() -> dict[str, Any]:
    """Run R01-R07 and write the four risk reports."""
    PATHS.ensure_dirs()
    txns, accounts = _load_processed()
    scored = score_alerts(detect_suspicious_activity(txns, accounts))
    classified = consolidate_transactions(scored)
    account_summary = summarise_accounts(classified, accounts)

    for name, frame in {
        "suspicious_activity_report": scored,
        "risk_classification_report": classified,
        "account_risk_summary": account_summary,
        "threshold_tuning_report": evaluate_threshold_tuning(txns, accounts),
    }.items():
        frame.to_csv(PATHS.reports_dir / f"{name}.csv", index=False)

    summary = {
        "total_rule_alerts": len(scored),
        "unique_flagged_transactions": len(classified),
        "unique_flagged_accounts": len(account_summary),
        "alerts_by_rule": scored["detection_rule"].value_counts().sort_index().to_dict(),
        "transaction_bands": classified["risk_category"].value_counts().to_dict(),
        "account_bands": account_summary["risk_category"].value_counts().to_dict(),
    }
    logger.info("Detection complete: %s", summary)
    return summary


def generate_all_reports() -> dict[str, Any]:
    """Run the 15 SQL investigations, KPI summary and count reconciliation."""
    # Imported here so detection can run without the database modules
    from src.data_validation import reconcile_counts
    from src.database import get_engine, verify_table_counts
    from src.transaction_analysis import compute_transaction_kpis, run_all_sql_investigations

    PATHS.ensure_dirs()
    txns, _ = _load_processed()
    engine, mode = get_engine()
    try:
        results = run_all_sql_investigations(engine)
        db_count = verify_table_counts(engine)["Transactions"]
    finally:
        engine.dispose()

    kpis = compute_transaction_kpis(txns)
    pd.DataFrame(list(kpis.items()), columns=["metric", "value"]).to_csv(
        PATHS.reports_dir / "kpi_summary.csv", index=False)

    actual = reconcile_counts(db_count, len(txns))
    demo = reconcile_counts(25_000, 23_800, {
        "Default date-range filter excluded older records": 750,
        "Pending/cached batch not refreshed": 320,
        "Branch filter applied in UI": 130,
    })
    pd.DataFrame([
        {"scenario": "Actual Pipeline DB vs Processed CSV", **actual},
        {"scenario": "Incident 06 Demo (25,000 vs 23,800)", **demo},
    ]).to_csv(PATHS.reports_dir / "reconciliation_report.csv", index=False)

    return {"db_mode": mode, "sql_queries_executed": len(results), "reconciliation": actual}


if __name__ == "__main__":
    run_detection_and_scoring()
