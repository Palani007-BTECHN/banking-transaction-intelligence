"""Data validation, classification, quality reporting, and reconciliation (Member 1).

Classifies every transaction record into:
  - VALID       : Passes all schema, format, domain, and referential checks (includes explicit reversals)
  - DUPLICATE   : Exact duplicate or ID-collision conflict quarantined to duplicate_transactions.csv
  - INCOMPLETE  : Missing required fields (account_id, date, time, amount, mode, etc.)
  - INVALID     : Failed business/domain/referential rule (orphan account, invalid type/mode/status,
                  unexplained negative amount, unparseable date, zero amount)

Nothing is silently deleted. Every rejected record preserves its original fields and rejection_reason.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from config.settings import (
    VALID_TRANSACTION_MODES,
    VALID_TRANSACTION_STATUSES,
    VALID_TRANSACTION_TYPES,
)


def _is_blank(series: pd.Series) -> pd.Series:
    return series.isna() | (series.astype(str).str.strip().str.lower().isin({"", "nan", "none", "null"}))


def classify_transactions(
    cleaned_txns: pd.DataFrame,
    valid_account_ids: set[str],
) -> dict[str, pd.DataFrame]:
    """Classify cleaned transactions into VALID, DUPLICATE, INCOMPLETE, and INVALID."""
    df = cleaned_txns.copy()

    # Vectorized rule flags
    f_missing_tid = _is_blank(df["transaction_id"])
    f_missing_acc = _is_blank(df["account_id"])
    f_orphan_acc = (~f_missing_acc) & (~df["account_id"].isin(valid_account_ids))
    f_missing_date = _is_blank(df["raw_transaction_date"])
    f_invalid_date = (~f_missing_date) & df["transaction_date_std"].isna()
    f_missing_time = _is_blank(df["transaction_time"])
    f_invalid_time = (~f_missing_time) & df["transaction_time_std"].isna()
    f_missing_amt = _is_blank(df["raw_transaction_amount"])
    f_non_numeric_amt = (~f_missing_amt) & df["transaction_amount_num"].isna()
    f_invalid_neg = df["is_invalid_negative"]
    f_zero_amt = df["transaction_amount_num"] == 0
    f_missing_type = _is_blank(df["transaction_type"])
    f_invalid_type = (~f_missing_type) & (~df["transaction_type_std"].isin(VALID_TRANSACTION_TYPES))
    f_missing_mode = _is_blank(df["transaction_mode"])
    f_invalid_mode = (~f_missing_mode) & (~df["transaction_mode_std"].isin(VALID_TRANSACTION_MODES))
    f_missing_status = _is_blank(df["transaction_status"])
    f_invalid_status = (~f_missing_status) & (~df["transaction_status_std"].isin(VALID_TRANSACTION_STATUSES))
    f_exact_dup = df["dup_status"] == "EXACT_DUPLICATE"
    f_conflict_dup = df["dup_status"] == "ID_COLLISION_CONFLICT"
    f_missing_loc = df["location_quality"] == "MISSING"
    f_unmapped_loc = df["location_quality"] == "UNMAPPED"

    # Compose reason strings efficiently
    flag_specs = [
        (f_missing_tid, "MISSING_TRANSACTION_ID"),
        (f_missing_acc, "MISSING_ACCOUNT_REF"),
        (f_orphan_acc, "ORPHAN_ACCOUNT_REF"),
        (f_missing_date, "MISSING_DATE"),
        (f_invalid_date, "INVALID_DATE_FORMAT"),
        (f_missing_time, "MISSING_TIME"),
        (f_invalid_time, "INVALID_TIME_FORMAT"),
        (f_missing_amt, "MISSING_AMOUNT"),
        (f_non_numeric_amt, "NON_NUMERIC_AMOUNT"),
        (f_invalid_neg, "INVALID_NEGATIVE_AMOUNT"),
        (f_zero_amt, "ZERO_AMOUNT"),
        (f_missing_type, "MISSING_TRANSACTION_TYPE"),
        (f_invalid_type, "INVALID_TRANSACTION_TYPE"),
        (f_missing_mode, "MISSING_TRANSACTION_MODE"),
        (f_invalid_mode, "INVALID_TRANSACTION_MODE"),
        (f_missing_status, "MISSING_TRANSACTION_STATUS"),
        (f_invalid_status, "INVALID_TRANSACTION_STATUS"),
        (f_exact_dup, "EXACT_DUPLICATE_TRANSACTION_ID"),
        (f_conflict_dup, "ID_COLLISION_DIFF_PAYLOAD"),
    ]

    reasons = pd.Series("", index=df.index, dtype="object")
    for mask, label in flag_specs:
        reasons = np.where(
            mask,
            np.where(reasons == "", label, reasons + ";" + label),
            reasons,
        )
    df["rejection_reason"] = reasons

    # Soft warnings (kept in VALID, flagged for transparency — e.g. missing/unmapped location, reformatted date, valid reversal)
    warn_specs = [
        (f_missing_loc, "LOCATION_MISSING_R04_NOT_EVALUABLE"),
        (f_unmapped_loc, "LOCATION_UNMAPPED_R04_NOT_EVALUABLE"),
        (df["date_was_reformatted"], "DATE_FORMAT_STANDARDIZED"),
        (df["is_valid_reversal"], "VALID_REFUND_OR_REVERSAL"),
    ]
    warnings = pd.Series("", index=df.index, dtype="object")
    for mask, label in warn_specs:
        warnings = np.where(
            mask,
            np.where(warnings == "", label, warnings + ";" + label),
            warnings,
        )
    df["data_quality_note"] = warnings

    # Primary classification bucket
    is_duplicate = f_exact_dup | f_conflict_dup
    is_incomplete = (
        f_missing_tid
        | f_missing_acc
        | f_missing_date
        | f_missing_time
        | f_missing_amt
        | f_missing_type
        | f_missing_mode
        | f_missing_status
    )
    is_invalid = (
        f_orphan_acc
        | f_invalid_date
        | f_invalid_time
        | f_non_numeric_amt
        | f_invalid_neg
        | f_zero_amt
        | f_invalid_type
        | f_invalid_mode
        | f_invalid_status
    )

    classification = np.where(
        is_duplicate,
        "DUPLICATE",
        np.where(is_incomplete, "INCOMPLETE", np.where(is_invalid, "INVALID", "VALID")),
    )
    df["record_classification"] = classification

    valid_df = df[df["record_classification"] == "VALID"].copy()
    valid_out = pd.DataFrame(
        {
            "transaction_id": valid_df["transaction_id"],
            "account_id": valid_df["account_id"],
            "transaction_date": valid_df["transaction_date_std"],
            "transaction_time": valid_df["transaction_time_std"],
            "transaction_type": valid_df["transaction_type_std"],
            "transaction_amount": valid_df["transaction_amount_num"].round(2),
            "transaction_mode": valid_df["transaction_mode_std"],
            "merchant_name": valid_df["merchant_name"],
            "transaction_location": valid_df["transaction_location_std"].fillna(""),
            "location_lat": valid_df["location_lat"],
            "location_lon": valid_df["location_lon"],
            "location_quality": valid_df["location_quality"],
            "transaction_status": valid_df["transaction_status_std"],
            "is_valid_reversal": valid_df["is_valid_reversal"].astype(bool),
            "data_quality_note": valid_df["data_quality_note"],
        }
    ).reset_index(drop=True)

    duplicate_df = df[df["record_classification"] == "DUPLICATE"].copy().reset_index(drop=True)
    incomplete_df = df[df["record_classification"] == "INCOMPLETE"].copy().reset_index(drop=True)
    invalid_df = df[df["record_classification"] == "INVALID"].copy().reset_index(drop=True)

    return {
        "all_annotated": df,
        "valid": valid_out,
        "duplicate": duplicate_df,
        "incomplete": incomplete_df,
        "invalid": invalid_df,
    }


def build_data_quality_report(
    classified_txns: pd.DataFrame,
    raw_counts: dict[str, int],
    rejected_accounts: pd.DataFrame,
    rejected_customers: pd.DataFrame,
) -> pd.DataFrame:
    """Build a detailed issue-level data quality report."""
    rows: list[dict[str, Any]] = []
    total_txns = raw_counts.get("transactions", len(classified_txns))

    # Split semicolon-delimited rejection reasons
    non_valid = classified_txns[classified_txns["rejection_reason"] != ""]
    reason_counts: dict[str, int] = {}
    for reason_str in non_valid["rejection_reason"]:
        for token in str(reason_str).split(";"):
            if token:
                reason_counts[token] = reason_counts.get(token, 0) + 1

    severity_map = {
        "MISSING_TRANSACTION_ID": ("HIGH", "Quarantined in incomplete_transactions.csv"),
        "MISSING_ACCOUNT_REF": ("HIGH", "Quarantined in incomplete_transactions.csv (Incident 02)"),
        "ORPHAN_ACCOUNT_REF": ("HIGH", "Quarantined in invalid_transactions.csv (Incident 02)"),
        "EXACT_DUPLICATE_TRANSACTION_ID": ("HIGH", "First kept; duplicates quarantined in duplicate_transactions.csv (Incident 01)"),
        "ID_COLLISION_DIFF_PAYLOAD": ("CRITICAL", "Conflicting payload quarantined for manual review (Incident 01)"),
        "INVALID_NEGATIVE_AMOUNT": ("HIGH", "Quarantined in invalid_transactions.csv (Incident 03)"),
        "MISSING_DATE": ("MEDIUM", "Quarantined in incomplete_transactions.csv"),
        "INVALID_DATE_FORMAT": ("MEDIUM", "Quarantined in invalid_transactions.csv"),
        "MISSING_TIME": ("MEDIUM", "Quarantined in incomplete_transactions.csv"),
        "INVALID_TIME_FORMAT": ("MEDIUM", "Quarantined in invalid_transactions.csv"),
        "MISSING_AMOUNT": ("HIGH", "Quarantined in incomplete_transactions.csv"),
        "NON_NUMERIC_AMOUNT": ("HIGH", "Quarantined in invalid_transactions.csv"),
        "ZERO_AMOUNT": ("MEDIUM", "Quarantined in invalid_transactions.csv"),
        "INVALID_TRANSACTION_TYPE": ("MEDIUM", "Quarantined in invalid_transactions.csv"),
        "INVALID_TRANSACTION_MODE": ("MEDIUM", "Quarantined in invalid_transactions.csv"),
        "INVALID_TRANSACTION_STATUS": ("MEDIUM", "Quarantined in invalid_transactions.csv"),
    }

    for issue, count in sorted(reason_counts.items(), key=lambda x: -x[1]):
        sev, action = severity_map.get(issue, ("MEDIUM", "Quarantined for review"))
        rows.append(
            {
                "dataset": "transactions",
                "issue_code": issue,
                "record_count": count,
                "pct_of_dataset": round((count / total_txns) * 100, 4) if total_txns else 0.0,
                "severity": sev,
                "handling_action": action,
            }
        )

    # Soft quality notes on valid records
    note_counts: dict[str, int] = {}
    for note_str in classified_txns["data_quality_note"]:
        for token in str(note_str).split(";"):
            if token:
                note_counts[token] = note_counts.get(token, 0) + 1

    for note, count in sorted(note_counts.items(), key=lambda x: -x[1]):
        rows.append(
            {
                "dataset": "transactions",
                "issue_code": note,
                "record_count": count,
                "pct_of_dataset": round((count / total_txns) * 100, 4) if total_txns else 0.0,
                "severity": "INFO",
                "handling_action": "Retained in cleaned_transactions.csv with flag (not silently dropped)",
            }
        )

    # Accounts quality issues
    if not rejected_accounts.empty:
        acc_total = raw_counts.get("accounts", len(rejected_accounts))
        acc_reasons: dict[str, int] = {}
        for r_str in rejected_accounts["rejection_reason"]:
            for token in str(r_str).split(";"):
                if token:
                    acc_reasons[token] = acc_reasons.get(token, 0) + 1
        for issue, count in sorted(acc_reasons.items()):
            rows.append(
                {
                    "dataset": "accounts",
                    "issue_code": issue,
                    "record_count": count,
                    "pct_of_dataset": round((count / acc_total) * 100, 4) if acc_total else 0.0,
                    "severity": "HIGH",
                    "handling_action": "Quarantined in invalid_accounts.csv",
                }
            )

    if not rejected_customers.empty:
        cust_total = raw_counts.get("customers", len(rejected_customers))
        rows.append(
            {
                "dataset": "customers",
                "issue_code": "INVALID_OR_DUPLICATE_CUSTOMER",
                "record_count": len(rejected_customers),
                "pct_of_dataset": round((len(rejected_customers) / cust_total) * 100, 4) if cust_total else 0.0,
                "severity": "HIGH",
                "handling_action": "Quarantined in invalid_customers.csv",
            }
        )

    return pd.DataFrame(rows)


def reconcile_counts(
    db_success_count: int,
    dashboard_success_count: int,
    excluded_reasons: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Reconcile database vs dashboard counts (Incident 06 demonstration)."""
    diff = db_success_count - dashboard_success_count
    status = "MATCH" if diff == 0 else "MISMATCH"
    diagnosis = []
    if diff != 0:
        if excluded_reasons:
            explained = sum(excluded_reasons.values())
            for reason, cnt in excluded_reasons.items():
                diagnosis.append(f"{reason}: {cnt:,}")
            unexplained = diff - explained
            if unexplained != 0:
                diagnosis.append(f"UNEXPLAINED_GAP: {unexplained:,}")
        else:
            diagnosis.append(
                "Check active UI filters (date range/branch/mode), ETL cache staleness, pagination caps, or failed batch loads."
            )
    return {
        "database_count": int(db_success_count),
        "dashboard_count": int(dashboard_success_count),
        "difference": int(diff),
        "status": status,
        "diagnosis": " | ".join(diagnosis) if diagnosis else "Counts fully reconciled.",
    }
