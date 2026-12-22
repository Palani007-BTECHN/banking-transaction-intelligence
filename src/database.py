"""Database access and batch loading module (Member 2).

Supports:
  - MySQL 8+ via SQLAlchemy + PyMySQL (credentials loaded from environment/.env)
  - Offline Demonstration Mode via SQLite mirror (data/processed/banking_offline_demo.db)
    so the complete system, SQL queries, and tests can run when MySQL is unavailable.

Never hardcodes passwords. Never claims MySQL succeeded without actually connecting.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

import pandas as pd
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Engine,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    event,
    func,
    select,
    text,
)
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from config.settings import DB_CONFIG, ETL_BATCH_SIZE, PATHS
from src.logging_config import get_logger

logger = get_logger(__name__)


def build_metadata() -> MetaData:
    """Define the portable relational schema matching sql/02_create_tables.sql."""
    meta = MetaData()

    Table(
        "Branches",
        meta,
        Column("branch_id", String(16), primary_key=True, nullable=False),
        Column("branch_name", String(120), unique=True, nullable=False),
        Column("city", String(80), nullable=False),
        Column("state", String(80), nullable=False),
        Column("branch_manager", String(120), nullable=False),
    )

    Table(
        "Customers",
        meta,
        Column("customer_id", String(20), primary_key=True, nullable=False),
        Column("customer_name", String(120), nullable=False),
        Column("email", String(160), unique=True, nullable=False),
        Column("phone_number", String(24), unique=True, nullable=False),
        Column("city", String(80), nullable=False),
        Column("state", String(80), nullable=False),
        Column("registration_date", String(10), nullable=False),
    )

    Table(
        "Accounts",
        meta,
        Column("account_id", String(20), primary_key=True, nullable=False),
        Column("customer_id", String(20), ForeignKey("Customers.customer_id"), nullable=False),
        Column("account_type", String(20), nullable=False),
        Column("branch_name", String(120), ForeignKey("Branches.branch_name"), nullable=False),
        Column("account_open_date", String(10), nullable=False),
        Column("account_status", String(20), nullable=False),
        Column("available_balance", Float, nullable=False, default=0.0),
        CheckConstraint("account_type IN ('Savings', 'Current')", name="chk_accounts_type"),
        CheckConstraint("account_status IN ('Active', 'Inactive', 'Blocked')", name="chk_accounts_status"),
    )

    Table(
        "Transactions",
        meta,
        Column("transaction_id", String(24), primary_key=True, nullable=False),
        Column("account_id", String(20), ForeignKey("Accounts.account_id"), nullable=False),
        Column("transaction_date", String(10), nullable=False),
        Column("transaction_time", String(8), nullable=False),
        Column("transaction_type", String(10), nullable=False),
        Column("transaction_amount", Float, nullable=False),
        Column("transaction_mode", String(10), nullable=False),
        Column("merchant_name", String(160), nullable=False),
        Column("transaction_location", String(80), nullable=True),
        Column("location_lat", Float, nullable=True),
        Column("location_lon", Float, nullable=True),
        Column("location_quality", String(20), nullable=False, default="MAPPED"),
        Column("transaction_status", String(10), nullable=False),
        Column("is_valid_reversal", Integer, nullable=False, default=0),
        Column("data_quality_note", String(255), nullable=True),
        CheckConstraint("transaction_type IN ('Credit', 'Debit')", name="chk_transactions_type"),
        CheckConstraint("transaction_mode IN ('UPI', 'ATM', 'NEFT', 'IMPS', 'Card')", name="chk_transactions_mode"),
        CheckConstraint("transaction_status IN ('Success', 'Failed', 'Pending')", name="chk_transactions_status"),
        CheckConstraint("transaction_amount <> 0", name="chk_transactions_amount_nonzero"),
        CheckConstraint("transaction_amount > 0 OR is_valid_reversal = 1", name="chk_transactions_amount_reversal"),
    )

    return meta


def create_mysql_engine() -> Engine:
    """Create a SQLAlchemy engine for MySQL 8+ using environment variables."""
    password = quote_plus(DB_CONFIG.password)
    url = (
        f"mysql+pymysql://{DB_CONFIG.user}:{password}"
        f"@{DB_CONFIG.host}:{DB_CONFIG.port}/{DB_CONFIG.database}?charset=utf8mb4"
    )
    return create_engine(url, pool_pre_ping=True, future=True)


def create_offline_sqlite_engine(db_path: Path | None = None) -> Engine:
    """Create an offline SQLite engine with foreign key enforcement enabled."""
    target = db_path or PATHS.offline_db_path
    target.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{target.as_posix()}", future=True)

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, _connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def test_mysql_connection() -> tuple[bool, str]:
    """Safely check if MySQL is configured and reachable."""
    if not DB_CONFIG.is_mysql_configured:
        return False, "MySQL credentials not configured in .env (using offline demo mode)."
    try:
        engine = create_mysql_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        engine.dispose()
        return True, f"Connected to MySQL at {DB_CONFIG.host}:{DB_CONFIG.port}/{DB_CONFIG.database}"
    except Exception as exc:  # noqa: BLE001
        return False, f"MySQL unavailable ({type(exc).__name__}: {exc}). Falling back to offline demo mode."


def get_engine(prefer_mysql: bool | None = None) -> tuple[Engine, str]:
    """Return (engine, mode_label) where mode_label is 'mysql' or 'offline_sqlite'."""
    use_mysql = DB_CONFIG.mode in ("auto", "mysql") if prefer_mysql is None else prefer_mysql
    if use_mysql and DB_CONFIG.mode != "offline":
        ok, msg = test_mysql_connection()
        if ok:
            logger.info(msg)
            return create_mysql_engine(), "mysql"
        logger.warning(msg)
        if DB_CONFIG.mode == "mysql" and prefer_mysql is True:
            raise ConnectionError(msg)

    return create_offline_sqlite_engine(), "offline_sqlite"


def _batch_upsert_ignore(
    engine: Engine,
    table: Table,
    df: pd.DataFrame,
    dialect_name: str,
    batch_size: int = ETL_BATCH_SIZE,
) -> int:
    """Idempotently insert rows in batches ignoring duplicate primary/unique keys."""
    if df.empty:
        return 0
    # Convert NaN/NaT to None cleanly across Pandas 2/3 dtypes and cap SQLite variable limit
    records = df.astype(object).where(pd.notna(df), None).to_dict(orient="records")
    effective_batch = (
        min(batch_size, max(1, 30000 // max(len(df.columns), 1)))
        if dialect_name == "sqlite"
        else batch_size
    )
    inserted = 0

    with engine.begin() as conn:
        for start in range(0, len(records), effective_batch):
            chunk = records[start : start + effective_batch]
            if dialect_name == "mysql":
                stmt = mysql_insert(table).values(chunk).prefix_with("IGNORE")
            else:
                stmt = sqlite_insert(table).values(chunk).on_conflict_do_nothing()
            result = conn.execute(stmt)
            inserted += max(result.rowcount or 0, 0)
    return inserted


def load_all_to_engine(
    engine: Engine,
    branches_df: pd.DataFrame,
    customers_df: pd.DataFrame,
    accounts_df: pd.DataFrame,
    transactions_df: pd.DataFrame,
    batch_size: int = ETL_BATCH_SIZE,
) -> dict[str, Any]:
    """Create schema (if missing) and idempotently load all 4 cleaned DataFrames."""
    meta = build_metadata()
    meta.create_all(engine)
    dialect = engine.dialect.name

    txn_load = transactions_df.copy()
    if "is_valid_reversal" in txn_load.columns:
        txn_load["is_valid_reversal"] = txn_load["is_valid_reversal"].astype(int)

    # Strict parent -> child ordering for FK integrity
    ins_branches = _batch_upsert_ignore(engine, meta.tables["Branches"], branches_df, dialect, batch_size)
    ins_customers = _batch_upsert_ignore(engine, meta.tables["Customers"], customers_df, dialect, batch_size)
    ins_accounts = _batch_upsert_ignore(engine, meta.tables["Accounts"], accounts_df, dialect, batch_size)
    ins_txns = _batch_upsert_ignore(engine, meta.tables["Transactions"], txn_load, dialect, batch_size)

    verified = verify_table_counts(engine, meta)
    return {
        "dialect": dialect,
        "inserted_new": {
            "Branches": ins_branches,
            "Customers": ins_customers,
            "Accounts": ins_accounts,
            "Transactions": ins_txns,
        },
        "verified_counts": verified,
    }


def verify_table_counts(engine: Engine, meta: MetaData | None = None) -> dict[str, int]:
    """Return actual row counts from all four database tables."""
    metadata = meta or build_metadata()
    counts: dict[str, int] = {}
    with engine.connect() as conn:
        for name in ("Branches", "Customers", "Accounts", "Transactions"):
            tbl = metadata.tables[name]
            counts[name] = int(conn.execute(select(func.count()).select_from(tbl)).scalar_one())
    return counts


def load_all_to_database(
    branches_df: pd.DataFrame,
    customers_df: pd.DataFrame,
    accounts_df: pd.DataFrame,
    transactions_df: pd.DataFrame,
    batch_size: int = ETL_BATCH_SIZE,
) -> dict[str, Any]:
    """Load to MySQL when available, and always refresh the offline SQLite demo mirror."""
    result: dict[str, Any] = {}

    # Always maintain offline SQLite mirror for zero-setup demo & SQL query execution
    sqlite_engine = create_offline_sqlite_engine()
    try:
        sqlite_res = load_all_to_engine(
            sqlite_engine, branches_df, customers_df, accounts_df, transactions_df, batch_size
        )
    finally:
        sqlite_engine.dispose()

    mysql_ok, mysql_msg = test_mysql_connection()
    if mysql_ok and DB_CONFIG.mode != "offline":
        mysql_engine = create_mysql_engine()
        try:
            mysql_res = load_all_to_engine(
                mysql_engine, branches_df, customers_df, accounts_df, transactions_df, batch_size
            )
            result = {
                "mode": "mysql_connected",
                "mysql_status": mysql_msg,
                "inserted_new": mysql_res["inserted_new"],
                "verified_counts": mysql_res["verified_counts"],
                "offline_mirror_counts": sqlite_res["verified_counts"],
            }
        finally:
            mysql_engine.dispose()
    else:
        result = {
            "mode": "offline_demo_sqlite",
            "mysql_status": mysql_msg,
            "sqlite_path": str(PATHS.offline_db_path),
            "inserted_new": sqlite_res["inserted_new"],
            "verified_counts": sqlite_res["verified_counts"],
        }

    return result
