"""Tests for validation classification, ETL outputs, and reconciliation."""

from __future__ import annotations

import pandas as pd

from config.settings import PATHS
from src.data_cleaning import clean_transactions
from src.data_validation import classify_transactions, reconcile_counts


def test_classify_transactions_buckets():
    raw = pd.DataFrame(
        [
            {"transaction_id": "V1", "account_id": "ACC1", "transaction_date": "2026-12-01", "transaction_time": "10:00:00",
             "transaction_type": "Debit", "transaction_amount": "1500", "transaction_mode": "UPI",
             "merchant_name": "Swiggy", "transaction_location": "Mumbai", "transaction_status": "Success"},
            {"transaction_id": "INC1", "account_id": "", "transaction_date": "2026-12-01", "transaction_time": "10:00:00",
             "transaction_type": "Debit", "transaction_amount": "500", "transaction_mode": "UPI",
             "merchant_name": "Swiggy", "transaction_location": "Mumbai", "transaction_status": "Success"},
            {"transaction_id": "INV1", "account_id": "ACC999", "transaction_date": "2026-12-01", "transaction_time": "10:00:00",
             "transaction_type": "Debit", "transaction_amount": "500", "transaction_mode": "UPI",
             "merchant_name": "Swiggy", "transaction_location": "Mumbai", "transaction_status": "Success"},
            {"transaction_id": "INV2", "account_id": "ACC1", "transaction_date": "2026-12-01", "transaction_time": "10:00:00",
             "transaction_type": "Debit", "transaction_amount": "-900", "transaction_mode": "Card",
             "merchant_name": "Local Store", "transaction_location": "Mumbai", "transaction_status": "Success"},
            {"transaction_id": "V1", "account_id": "ACC1", "transaction_date": "2026-12-01", "transaction_time": "10:00:00",
             "transaction_type": "Debit", "transaction_amount": "1500", "transaction_mode": "UPI",
             "merchant_name": "Swiggy", "transaction_location": "Mumbai", "transaction_status": "Success"},
        ]
    )
    cleaned = clean_transactions(raw)
    buckets = classify_transactions(cleaned, valid_account_ids={"ACC1"})
    assert list(buckets["valid"]["transaction_id"]) == ["V1"]
    assert list(buckets["incomplete"]["transaction_id"]) == ["INC1"]
    assert set(buckets["invalid"]["transaction_id"]) == {"INV1", "INV2"}
    assert len(buckets["duplicate"]) == 1


def test_etl_processed_and_rejected_files_sum_to_raw():
    raw_txns = pd.read_csv(PATHS.raw_dir / "transactions.csv")
    valid = pd.read_csv(PATHS.processed_dir / "cleaned_transactions.csv")
    dup = pd.read_csv(PATHS.rejected_dir / "duplicate_transactions.csv")
    inc = pd.read_csv(PATHS.rejected_dir / "incomplete_transactions.csv")
    inv = pd.read_csv(PATHS.rejected_dir / "invalid_transactions.csv")

    assert len(valid) + len(dup) + len(inc) + len(inv) == len(raw_txns)
    assert valid["transaction_id"].is_unique


def test_reconcile_counts():
    ok = reconcile_counts(1000, 1000)
    assert ok["status"] == "MATCH" and ok["difference"] == 0

    mismatch = reconcile_counts(25000, 23800, {"date_filter": 750, "cache": 450})
    assert mismatch["status"] == "MISMATCH" and mismatch["difference"] == 1200
    assert "date_filter" in mismatch["diagnosis"]
