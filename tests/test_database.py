"""Database integration tests (offline SQLite + clearly separated MySQL test)."""

from __future__ import annotations

import pandas as pd
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from config.settings import PATHS
from src.database import (
    create_mysql_engine,
    create_offline_sqlite_engine,
    load_all_to_engine,
    test_mysql_connection as check_mysql_connection,
    verify_table_counts,
)
from src.transaction_analysis import run_all_sql_investigations


def test_offline_sqlite_schema_constraints_and_idempotency(tmp_path):
    db_file = tmp_path / "test_bank.db"
    engine = create_offline_sqlite_engine(db_file)
    try:
        branches = pd.read_csv(PATHS.processed_dir / "cleaned_branches.csv")
        customers = pd.read_csv(PATHS.processed_dir / "cleaned_customers.csv")
        accounts = pd.read_csv(PATHS.processed_dir / "cleaned_accounts.csv")
        txns = pd.read_csv(PATHS.processed_dir / "cleaned_transactions.csv")

        res1 = load_all_to_engine(engine, branches, customers, accounts, txns, batch_size=2500)
        assert res1["verified_counts"]["Transactions"] == len(txns)

        # Safe rerun must insert 0 duplicates
        res2 = load_all_to_engine(engine, branches, customers, accounts, txns, batch_size=2500)
        assert res2["inserted_new"]["Transactions"] == 0
        assert res2["verified_counts"]["Transactions"] == len(txns)

        # FK constraint must block orphan account reference
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO Transactions "
                        "(transaction_id, account_id, transaction_date, transaction_time, "
                        "transaction_type, transaction_amount, transaction_mode, merchant_name, "
                        "transaction_location, location_quality, transaction_status, is_valid_reversal) "
                        "VALUES ('BAD_FK', 'NO_SUCH_ACC', '2026-12-01', '10:00:00', 'Debit', 100.0, "
                        "'UPI', 'Test', 'Mumbai', 'MAPPED', 'Success', 0)"
                    )
                )

        # All 15 SQL investigation queries must succeed
        meta = run_all_sql_investigations(engine, output_dir=tmp_path / "sql_out")
        assert len(meta) == 15
    finally:
        engine.dispose()


def test_offline_mirror_db_matches_processed_csv():
    engine = create_offline_sqlite_engine()
    try:
        counts = verify_table_counts(engine)
        valid_txns = pd.read_csv(PATHS.processed_dir / "cleaned_transactions.csv")
        assert counts["Transactions"] == len(valid_txns)
        assert counts["Branches"] == 25
        assert counts["Customers"] == 2000
    finally:
        engine.dispose()


def test_mysql_live_connection_if_configured():
    ok, msg = check_mysql_connection()
    if not ok:
        pytest.skip(f"MySQL live server test skipped: {msg}")
    engine = create_mysql_engine()
    try:
        with engine.connect() as conn:
            val = conn.execute(text("SELECT 1")).scalar_one()
            assert val == 1
    finally:
        engine.dispose()
