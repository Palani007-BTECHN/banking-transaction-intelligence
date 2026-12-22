"""End-to-End Python ETL Pipeline with Checkpointing & Safe Restart (Member 1).

Implements:
  - Extract raw CSVs
  - Explore & profile
  - Transform, standardize & classify (VALID / INVALID / INCOMPLETE / DUPLICATE)
  - Checkpoint-based batch processing (Incident 05 demonstration)
  - Idempotent load into MySQL (when configured) and offline SQLite mirror
  - Output CSVs & quality/processing reports
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from config.settings import ETL_BATCH_SIZE, PATHS
from src.data_cleaning import (
    clean_accounts,
    clean_branches,
    clean_customers,
    clean_transactions,
)
from src.data_loader import explore_all_datasets, load_raw_datasets
from src.data_validation import build_data_quality_report, classify_transactions
from src.logging_config import get_logger

logger = get_logger(__name__)

CHECKPOINT_FILE = PATHS.checkpoints_dir / "etl_checkpoint.json"


def _save_checkpoint(state: dict[str, Any], path: Path = CHECKPOINT_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp_path.replace(path)


def _load_checkpoint(path: Path = CHECKPOINT_FILE) -> dict[str, Any] | None:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def clear_checkpoint(path: Path = CHECKPOINT_FILE) -> None:
    if path.exists():
        path.unlink()


def run_batch_etl_with_checkpoint(
    df: pd.DataFrame,
    valid_account_ids: set[str],
    batch_size: int = ETL_BATCH_SIZE,
    resume: bool = True,
    fail_after_batch: int | None = None,
    checkpoint_path: Path = CHECKPOINT_FILE,
) -> dict[str, Any]:
    """Process transactions in resumable batches with idempotent deduplication (Incident 05 demo).

    Parameters
    ----------
    fail_after_batch: Optional 1-indexed batch number to simulate a crash for testing restart recovery.
    """
    total = len(df)
    state = _load_checkpoint(checkpoint_path) if resume else None
    start_row = int(state["last_processed_row"]) if state else 0
    processed_ids: set[str] = set(state.get("processed_transaction_ids", [])) if state else set()
    batches_done = int(state.get("batches_completed", 0)) if state else 0
    loaded_count = int(state.get("loaded_count", 0)) if state else 0

    logger.info(
        "Batch ETL starting: total=%d, start_row=%d, batch_size=%d, resume=%s",
        total, start_row, batch_size, resume,
    )

    while start_row < total:
        end_row = min(start_row + batch_size, total)
        batch = df.iloc[start_row:end_row]
        cleaned = clean_transactions(batch)
        classified = classify_transactions(cleaned, valid_account_ids)["valid"]

        # Idempotent duplicate prevention across restarts
        new_rows = classified[~classified["transaction_id"].isin(processed_ids)]
        processed_ids.update(new_rows["transaction_id"].tolist())
        loaded_count += len(new_rows)
        batches_done += 1
        start_row = end_row

        _save_checkpoint(
            {
                "last_processed_row": start_row,
                "batches_completed": batches_done,
                "loaded_count": loaded_count,
                "total_rows": total,
                "processed_transaction_ids": sorted(processed_ids)[:5000] if total > 10000 else sorted(processed_ids),
                "updated_at": datetime.now().isoformat(timespec="seconds"),
                "status": "COMPLETED" if start_row >= total else "IN_PROGRESS",
            },
            checkpoint_path,
        )

        if fail_after_batch is not None and batches_done == fail_after_batch and start_row < total:
            raise RuntimeError(
                f"Simulated ETL failure after batch {batches_done} (row {start_row}/{total}). "
                f"Checkpoint saved at {checkpoint_path}."
            )

    return {
        "total_rows": total,
        "batches_completed": batches_done,
        "loaded_count": loaded_count,
        "status": "COMPLETED",
        "checkpoint_path": str(checkpoint_path),
    }


def run_etl_pipeline(load_to_db: bool = True, batch_size: int = ETL_BATCH_SIZE) -> dict[str, Any]:
    """Execute the complete Extract -> Explore -> Transform -> Validate -> Load -> Report ETL."""
    PATHS.ensure_dirs()
    started_at = datetime.now()
    logger.info("=== Starting Banking Transaction ETL Pipeline ===")

    # 1. EXTRACT
    raw = load_raw_datasets()
    raw_counts = {name: len(df) for name, df in raw.items()}

    # 2. EXPLORE
    exploration = explore_all_datasets(raw)
    for prof in exploration:
        logger.info(
            "Profile %-12s: rows=%d, cols=%d, missing_cells=%d, exact_dups=%d, dup_ids=%d",
            prof["dataset"], prof["rows"], prof["column_count"],
            prof["total_missing_cells"], prof["exact_duplicate_rows"], prof["duplicate_primary_ids"],
        )

    # 3. TRANSFORM & VALIDATE
    branches_clean = clean_branches(raw["branches"])
    valid_branch_names = set(branches_clean["branch_name"].tolist())

    customers_clean, customers_rejected = clean_customers(raw["customers"])
    valid_customer_ids = set(customers_clean["customer_id"].tolist())

    accounts_clean, accounts_rejected = clean_accounts(
        raw["accounts"],
        valid_customer_ids=valid_customer_ids,
        valid_branch_names=valid_branch_names,
    )
    valid_account_ids = set(accounts_clean["account_id"].tolist())

    txns_transformed = clean_transactions(raw["transactions"])
    txn_buckets = classify_transactions(txns_transformed, valid_account_ids=valid_account_ids)

    valid_txns = txn_buckets["valid"]
    dup_txns = txn_buckets["duplicate"]
    inc_txns = txn_buckets["incomplete"]
    inv_txns = txn_buckets["invalid"]
    annotated_txns = txn_buckets["all_annotated"]

    # 4. SAVE PROCESSED & REJECTED CSVs
    branches_clean.to_csv(PATHS.processed_dir / "cleaned_branches.csv", index=False)
    customers_clean.to_csv(PATHS.processed_dir / "cleaned_customers.csv", index=False)
    accounts_clean.to_csv(PATHS.processed_dir / "cleaned_accounts.csv", index=False)
    valid_txns.to_csv(PATHS.processed_dir / "cleaned_transactions.csv", index=False)

    dup_txns.to_csv(PATHS.rejected_dir / "duplicate_transactions.csv", index=False)
    inc_txns.to_csv(PATHS.rejected_dir / "incomplete_transactions.csv", index=False)
    inv_txns.to_csv(PATHS.rejected_dir / "invalid_transactions.csv", index=False)
    accounts_rejected.to_csv(PATHS.rejected_dir / "invalid_accounts.csv", index=False)
    customers_rejected.to_csv(PATHS.rejected_dir / "invalid_customers.csv", index=False)

    # 5. QUALITY & PROCESSING SUMMARY REPORTS
    dq_report = build_data_quality_report(
        classified_txns=annotated_txns,
        raw_counts=raw_counts,
        rejected_accounts=accounts_rejected,
        rejected_customers=customers_rejected,
    )
    dq_report.to_csv(PATHS.reports_dir / "data_quality_report.csv", index=False)

    proc_rows = [
        {
            "dataset": "branches",
            "input_records": raw_counts["branches"],
            "valid_records": len(branches_clean),
            "invalid_records": 0,
            "incomplete_records": 0,
            "duplicate_records": raw_counts["branches"] - len(branches_clean),
            "success_pct": round(len(branches_clean) / max(raw_counts["branches"], 1) * 100, 2),
        },
        {
            "dataset": "customers",
            "input_records": raw_counts["customers"],
            "valid_records": len(customers_clean),
            "invalid_records": len(customers_rejected),
            "incomplete_records": 0,
            "duplicate_records": 0,
            "success_pct": round(len(customers_clean) / max(raw_counts["customers"], 1) * 100, 2),
        },
        {
            "dataset": "accounts",
            "input_records": raw_counts["accounts"],
            "valid_records": len(accounts_clean),
            "invalid_records": len(accounts_rejected),
            "incomplete_records": 0,
            "duplicate_records": 0,
            "success_pct": round(len(accounts_clean) / max(raw_counts["accounts"], 1) * 100, 2),
        },
        {
            "dataset": "transactions",
            "input_records": raw_counts["transactions"],
            "valid_records": len(valid_txns),
            "invalid_records": len(inv_txns),
            "incomplete_records": len(inc_txns),
            "duplicate_records": len(dup_txns),
            "success_pct": round(len(valid_txns) / max(raw_counts["transactions"], 1) * 100, 2),
        },
    ]
    proc_summary = pd.DataFrame(proc_rows)
    proc_summary.to_csv(PATHS.reports_dir / "processing_summary.csv", index=False)

    # Save completion checkpoint
    _save_checkpoint(
        {
            "last_processed_row": raw_counts["transactions"],
            "batches_completed": (raw_counts["transactions"] + batch_size - 1) // batch_size,
            "loaded_count": len(valid_txns),
            "total_rows": raw_counts["transactions"],
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "status": "COMPLETED",
        }
    )

    # 6. LOAD INTO DATABASE (MySQL if configured, plus offline SQLite mirror)
    db_result: dict[str, Any] = {"mode": "skipped"}
    if load_to_db:
        from src.database import load_all_to_database

        db_result = load_all_to_database(
            branches_df=branches_clean,
            customers_df=customers_clean,
            accounts_df=accounts_clean,
            transactions_df=valid_txns,
            batch_size=batch_size,
        )

    elapsed = (datetime.now() - started_at).total_seconds()
    summary = {
        "raw_counts": raw_counts,
        "valid_counts": {
            "branches": len(branches_clean),
            "customers": len(customers_clean),
            "accounts": len(accounts_clean),
            "transactions": len(valid_txns),
        },
        "rejected_transactions": {
            "duplicate": len(dup_txns),
            "incomplete": len(inc_txns),
            "invalid": len(inv_txns),
        },
        "database_load": db_result,
        "elapsed_seconds": round(elapsed, 2),
    }

    print("=" * 68)
    print("ETL PIPELINE SUMMARY")
    print("=" * 68)
    print(proc_summary.to_string(index=False))
    print("-" * 68)
    print(f"Database Load Mode : {db_result.get('mode', 'N/A')}")
    if "verified_counts" in db_result:
        print(f"Verified DB Counts : {db_result['verified_counts']}")
    print(f"Elapsed Time       : {elapsed:.2f}s")
    print("=" * 68)
    logger.info("ETL Pipeline complete in %.2fs", elapsed)
    return summary


if __name__ == "__main__":
    run_etl_pipeline()
