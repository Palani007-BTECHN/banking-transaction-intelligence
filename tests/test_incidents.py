"""Automated tests covering ALL 7 Live Incident Challenges."""

from __future__ import annotations

import pandas as pd
import pytest

from config.settings import PATHS
from src.data_validation import reconcile_counts
from src.etl_pipeline import run_batch_etl_with_checkpoint
from src.risk_scoring import evaluate_threshold_tuning


def test_incident_01_duplicate_id_three_times():
    dups = pd.read_csv(PATHS.rejected_dir / "duplicate_transactions.csv")
    valid = pd.read_csv(PATHS.processed_dir / "cleaned_transactions.csv")

    # TXN9900001 appeared 3x in raw: 1 kept in valid, 2 quarantined in duplicates
    assert (valid["transaction_id"] == "TXN9900001").sum() == 1
    assert (dups["transaction_id"] == "TXN9900001").sum() == 2
    assert set(dups.loc[dups["transaction_id"] == "TXN9900001", "dup_status"]) == {"EXACT_DUPLICATE"}

    # TXN9900002 had conflicting payloads: flagged as ID_COLLISION_CONFLICT
    assert "ID_COLLISION_CONFLICT" in set(dups.loc[dups["transaction_id"] == "TXN9900002", "dup_status"])


def test_incident_02_missing_account_reference_quarantined():
    inc = pd.read_csv(PATHS.rejected_dir / "incomplete_transactions.csv")
    inv = pd.read_csv(PATHS.rejected_dir / "invalid_transactions.csv")
    assert inc["rejection_reason"].str.contains("MISSING_ACCOUNT_REF").any()
    assert inv["rejection_reason"].str.contains("ORPHAN_ACCOUNT_REF").any()


def test_incident_03_negative_amount_distinction():
    valid = pd.read_csv(PATHS.processed_dir / "cleaned_transactions.csv")
    inv = pd.read_csv(PATHS.rejected_dir / "invalid_transactions.csv")
    neg_valid = valid[valid["transaction_amount"] < 0]
    assert len(neg_valid) > 0
    assert neg_valid["is_valid_reversal"].all()
    assert inv["rejection_reason"].str.contains("INVALID_NEGATIVE_AMOUNT").any()


def test_incident_04_sudden_25_txn_spike_detected():
    alerts = pd.read_csv(PATHS.reports_dir / "suspicious_activity_report.csv")
    r03_acc30 = alerts[(alerts["account_id"] == "ACC000030") & (alerts["detection_rule"] == "R03")]
    assert len(r03_acc30) == 25
    assert r03_acc30["reason"].str.contains("25 transactions").any()


def test_incident_05_etl_checkpoint_crash_and_resume(tmp_path):
    raw_sample = pd.read_csv(PATHS.raw_dir / "transactions.csv", dtype=str, keep_default_na=False).head(300)
    accounts = pd.read_csv(PATHS.processed_dir / "cleaned_accounts.csv")
    valid_acc_ids = set(accounts["account_id"].tolist())
    ckpt = tmp_path / "ckpt.json"

    with pytest.raises(RuntimeError, match="Simulated ETL failure"):
        run_batch_etl_with_checkpoint(
            raw_sample, valid_acc_ids, batch_size=100, resume=False, fail_after_batch=2, checkpoint_path=ckpt
        )
    assert ckpt.exists()

    recovered = run_batch_etl_with_checkpoint(
        raw_sample, valid_acc_ids, batch_size=100, resume=True, fail_after_batch=None, checkpoint_path=ckpt
    )
    assert recovered["status"] == "COMPLETED"
    assert recovered["batches_completed"] == 3
    assert recovered["loaded_count"] > 0


def test_incident_06_count_mismatch_reconciliation():
    res = reconcile_counts(
        25000,
        23800,
        excluded_reasons={"date_filter": 750, "cache_lag": 320, "branch_filter": 130},
    )
    assert res["status"] == "MISMATCH"
    assert res["difference"] == 1200
    assert "UNEXPLAINED_GAP" not in res["diagnosis"]


def test_incident_07_threshold_tuning_reduces_false_positives():
    txns = pd.read_csv(PATHS.processed_dir / "cleaned_transactions.csv")
    accs = pd.read_csv(PATHS.processed_dir / "cleaned_accounts.csv")
    tuning = evaluate_threshold_tuning(txns, accs, [25000, 50000, 100000, 250000])
    counts = tuning["flagged_count"].tolist()
    # Raising the threshold strictly reduces or keeps equal alert volume
    assert counts == sorted(counts, reverse=True)
    assert counts[0] > counts[-1]
