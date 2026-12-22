"""Transaction Analytics & 15 SQL Investigation Queries Runner (Members 2 & 3)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import Engine, text

from config.settings import PATHS
from src.logging_config import get_logger

logger = get_logger(__name__)


def get_investigation_queries(dialect: str = "sqlite") -> dict[str, str]:
    """Return all 15 SQL investigation queries formatted for MySQL 8+ or SQLite."""
    is_mysql = dialect == "mysql"
    month_expr = "DATE_FORMAT(transaction_date, '%Y-%m')" if is_mysql else "strftime('%Y-%m', transaction_date)"
    concat_locs = (
        "GROUP_CONCAT(DISTINCT transaction_location ORDER BY transaction_location SEPARATOR ', ')"
        if is_mysql
        else "GROUP_CONCAT(DISTINCT transaction_location)"
    )
    ts_expr = (
        "CONCAT(t.transaction_date, ' ', t.transaction_time)"
        if is_mysql
        else "(t.transaction_date || ' ' || t.transaction_time)"
    )

    if is_mysql:
        q08 = """
        WITH daily_debits AS (
            SELECT account_id, transaction_date,
                   COUNT(*) AS debit_txn_count,
                   ROUND(SUM(transaction_amount), 2) AS daily_debit_total
            FROM Transactions
            WHERE transaction_type = 'Debit' AND transaction_amount > 0
            GROUP BY account_id, transaction_date
        ),
        account_stats AS (
            SELECT account_id,
                   AVG(daily_debit_total) AS avg_daily_debit,
                   STDDEV_POP(daily_debit_total) AS std_daily_debit
            FROM daily_debits
            GROUP BY account_id
        )
        SELECT d.account_id, d.transaction_date, d.debit_txn_count,
               d.daily_debit_total, ROUND(s.avg_daily_debit, 2) AS avg_daily_debit,
               ROUND((d.daily_debit_total - s.avg_daily_debit) / NULLIF(s.std_daily_debit, 0), 2) AS z_score
        FROM daily_debits d
        JOIN account_stats s ON d.account_id = s.account_id
        WHERE d.daily_debit_total > 100000
           OR (s.std_daily_debit > 0 AND (d.daily_debit_total - s.avg_daily_debit) / s.std_daily_debit > 3.0)
        ORDER BY d.daily_debit_total DESC
        """
    else:
        # Portable SQLite version computing population stddev via AVG(x*x) - AVG(x)^2
        q08 = """
        WITH daily_debits AS (
            SELECT account_id, transaction_date,
                   COUNT(*) AS debit_txn_count,
                   ROUND(SUM(transaction_amount), 2) AS daily_debit_total
            FROM Transactions
            WHERE transaction_type = 'Debit' AND transaction_amount > 0
            GROUP BY account_id, transaction_date
        ),
        account_stats AS (
            SELECT account_id,
                   AVG(daily_debit_total) AS avg_daily_debit,
                   MAX(0.0, AVG(daily_debit_total * daily_debit_total) - AVG(daily_debit_total) * AVG(daily_debit_total)) AS var_daily_debit
            FROM daily_debits
            GROUP BY account_id
        )
        SELECT d.account_id, d.transaction_date, d.debit_txn_count,
               d.daily_debit_total, ROUND(s.avg_daily_debit, 2) AS avg_daily_debit,
               CASE WHEN s.var_daily_debit > 0
                    THEN ROUND((d.daily_debit_total - s.avg_daily_debit) / SQRT(s.var_daily_debit), 2)
                    ELSE NULL END AS z_score
        FROM daily_debits d
        JOIN account_stats s ON d.account_id = s.account_id
        WHERE d.daily_debit_total > 100000
           OR (s.var_daily_debit > 0 AND (d.daily_debit_total - s.avg_daily_debit) / SQRT(s.var_daily_debit) > 3.0)
        ORDER BY d.daily_debit_total DESC
        """

    return {
        "q01_total_transactions_by_account": """
            SELECT a.account_id, a.customer_id, a.branch_name, a.account_status,
                   COUNT(t.transaction_id) AS total_transactions,
                   ROUND(COALESCE(SUM(CASE WHEN t.transaction_type = 'Debit'  THEN t.transaction_amount ELSE 0 END), 0), 2) AS total_debit,
                   ROUND(COALESCE(SUM(CASE WHEN t.transaction_type = 'Credit' THEN t.transaction_amount ELSE 0 END), 0), 2) AS total_credit
            FROM Accounts a
            LEFT JOIN Transactions t ON a.account_id = t.account_id
            GROUP BY a.account_id, a.customer_id, a.branch_name, a.account_status
            ORDER BY total_transactions DESC, a.account_id
        """,
        "q02_top10_accounts_by_txn_count": """
            SELECT a.account_id, c.customer_name, a.branch_name, a.account_type,
                   COUNT(t.transaction_id) AS transaction_count,
                   ROUND(SUM(ABS(t.transaction_amount)), 2) AS total_volume_inr,
                   DENSE_RANK() OVER (ORDER BY COUNT(t.transaction_id) DESC) AS activity_rank
            FROM Accounts a
            JOIN Customers c ON a.customer_id = c.customer_id
            JOIN Transactions t ON a.account_id = t.account_id
            GROUP BY a.account_id, c.customer_name, a.branch_name, a.account_type
            ORDER BY transaction_count DESC
            LIMIT 10
        """,
        "q03_total_debit_by_customer": """
            SELECT c.customer_id, c.customer_name, c.city,
                   COUNT(t.transaction_id) AS debit_count,
                   ROUND(SUM(t.transaction_amount), 2) AS total_debit_inr
            FROM Customers c
            JOIN Accounts a ON c.customer_id = a.customer_id
            JOIN Transactions t ON a.account_id = t.account_id
            WHERE t.transaction_type = 'Debit'
            GROUP BY c.customer_id, c.customer_name, c.city
            ORDER BY total_debit_inr DESC
        """,
        "q04_total_credit_by_customer": """
            SELECT c.customer_id, c.customer_name, c.city,
                   COUNT(t.transaction_id) AS credit_count,
                   ROUND(SUM(t.transaction_amount), 2) AS total_credit_inr
            FROM Customers c
            JOIN Accounts a ON c.customer_id = a.customer_id
            JOIN Transactions t ON a.account_id = t.account_id
            WHERE t.transaction_type = 'Credit'
            GROUP BY c.customer_id, c.customer_name, c.city
            ORDER BY total_credit_inr DESC
        """,
        "q05_activity_by_payment_mode": """
            SELECT transaction_mode,
                   COUNT(*) AS total_transactions,
                   SUM(CASE WHEN transaction_status = 'Success' THEN 1 ELSE 0 END) AS successful_txns,
                   SUM(CASE WHEN transaction_status = 'Failed'  THEN 1 ELSE 0 END) AS failed_txns,
                   SUM(CASE WHEN transaction_status = 'Pending' THEN 1 ELSE 0 END) AS pending_txns,
                   ROUND(SUM(ABS(transaction_amount)), 2) AS total_volume_inr,
                   ROUND(AVG(ABS(transaction_amount)), 2) AS avg_amount_inr,
                   ROUND(SUM(CASE WHEN transaction_status = 'Failed' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS failure_rate_pct
            FROM Transactions
            GROUP BY transaction_mode
            ORDER BY total_transactions DESC
        """,
        "q06_branch_wise_activity": """
            SELECT b.branch_id, b.branch_name, b.city, b.state,
                   COUNT(DISTINCT a.account_id) AS active_account_count,
                   COUNT(t.transaction_id) AS total_transactions,
                   ROUND(COALESCE(SUM(CASE WHEN t.transaction_type = 'Debit'  THEN t.transaction_amount ELSE 0 END), 0), 2) AS total_debit_inr,
                   ROUND(COALESCE(SUM(CASE WHEN t.transaction_type = 'Credit' THEN t.transaction_amount ELSE 0 END), 0), 2) AS total_credit_inr,
                   SUM(CASE WHEN t.transaction_status = 'Failed' THEN 1 ELSE 0 END) AS failed_txns
            FROM Branches b
            LEFT JOIN Accounts a ON b.branch_name = a.branch_name
            LEFT JOIN Transactions t ON a.account_id = t.account_id
            GROUP BY b.branch_id, b.branch_name, b.city, b.state
            ORDER BY total_transactions DESC
        """,
        "q07_failed_transactions_by_account": """
            SELECT a.account_id, c.customer_name, a.branch_name,
                   COUNT(t.transaction_id) AS failed_count,
                   ROUND(SUM(ABS(t.transaction_amount)), 2) AS failed_amount_inr,
                   MIN(t.transaction_date) AS first_failed_date,
                   MAX(t.transaction_date) AS latest_failed_date
            FROM Accounts a
            JOIN Customers c ON a.customer_id = c.customer_id
            JOIN Transactions t ON a.account_id = t.account_id
            WHERE t.transaction_status = 'Failed'
            GROUP BY a.account_id, c.customer_name, a.branch_name
            ORDER BY failed_count DESC, failed_amount_inr DESC
        """,
        "q08_high_daily_debit_accounts": q08,
        "q09_accounts_without_transactions": """
            SELECT a.account_id, c.customer_name, a.branch_name, a.account_type,
                   a.account_status, a.account_open_date, a.available_balance
            FROM Accounts a
            JOIN Customers c ON a.customer_id = c.customer_id
            LEFT JOIN Transactions t ON a.account_id = t.account_id
            WHERE t.transaction_id IS NULL
            ORDER BY a.account_open_date
        """,
        "q10_daily_transaction_trends": """
            SELECT transaction_date,
                   COUNT(*) AS total_transactions,
                   ROUND(SUM(CASE WHEN transaction_type = 'Debit'  THEN transaction_amount ELSE 0 END), 2) AS debit_total_inr,
                   ROUND(SUM(CASE WHEN transaction_type = 'Credit' THEN transaction_amount ELSE 0 END), 2) AS credit_total_inr,
                   SUM(CASE WHEN transaction_status = 'Failed' THEN 1 ELSE 0 END) AS failed_txns,
                   ROUND(AVG(COUNT(*)) OVER (ORDER BY transaction_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2) AS rolling_7d_avg_count
            FROM Transactions
            GROUP BY transaction_date
            ORDER BY transaction_date
        """,
        "q11_monthly_transaction_trends": f"""
            SELECT {month_expr} AS txn_month,
                   COUNT(*) AS total_transactions,
                   ROUND(SUM(CASE WHEN transaction_type = 'Debit'  THEN transaction_amount ELSE 0 END), 2) AS debit_total_inr,
                   ROUND(SUM(CASE WHEN transaction_type = 'Credit' THEN transaction_amount ELSE 0 END), 2) AS credit_total_inr,
                   SUM(CASE WHEN transaction_status = 'Success' THEN 1 ELSE 0 END) AS success_count,
                   SUM(CASE WHEN transaction_status = 'Failed'  THEN 1 ELSE 0 END) AS failed_count,
                   SUM(CASE WHEN transaction_status = 'Pending' THEN 1 ELSE 0 END) AS pending_count
            FROM Transactions
            GROUP BY {month_expr}
            ORDER BY txn_month
        """,
        "q12_top_customers_by_activity": """
            SELECT c.customer_id, c.customer_name, c.city,
                   COUNT(DISTINCT a.account_id) AS account_count,
                   COUNT(t.transaction_id) AS total_transactions,
                   ROUND(SUM(ABS(t.transaction_amount)), 2) AS total_volume_inr,
                   RANK() OVER (ORDER BY COUNT(t.transaction_id) DESC) AS customer_rank
            FROM Customers c
            JOIN Accounts a ON c.customer_id = a.customer_id
            JOIN Transactions t ON a.account_id = t.account_id
            GROUP BY c.customer_id, c.customer_name, c.city
            ORDER BY total_transactions DESC
            LIMIT 20
        """,
        "q13_transactions_different_locations": f"""
            SELECT account_id,
                   COUNT(DISTINCT transaction_location) AS distinct_locations,
                   {concat_locs} AS locations_visited,
                   COUNT(*) AS total_transactions
            FROM Transactions
            WHERE transaction_location IS NOT NULL AND transaction_location <> ''
            GROUP BY account_id
            HAVING COUNT(DISTINCT transaction_location) > 1
            ORDER BY distinct_locations DESC, total_transactions DESC
        """,
        "q14_accounts_repeated_failures": f"""
            SELECT a.account_id, c.customer_name, a.branch_name,
                   COUNT(*) AS failed_txn_count,
                   ROUND(SUM(ABS(t.transaction_amount)), 2) AS failed_volume_inr,
                   MIN({ts_expr}) AS first_failure_ts,
                   MAX({ts_expr}) AS last_failure_ts
            FROM Transactions t
            JOIN Accounts a ON t.account_id = a.account_id
            JOIN Customers c ON a.customer_id = c.customer_id
            WHERE t.transaction_status = 'Failed'
            GROUP BY a.account_id, c.customer_name, a.branch_name
            HAVING COUNT(*) >= 3
            ORDER BY failed_txn_count DESC
        """,
        "q15_mom_activity_increase": f"""
            WITH monthly_activity AS (
                SELECT account_id,
                       {month_expr} AS txn_month,
                       COUNT(*) AS monthly_txn_count,
                       ROUND(SUM(ABS(transaction_amount)), 2) AS monthly_volume_inr
                FROM Transactions
                GROUP BY account_id, {month_expr}
            ),
            with_prev AS (
                SELECT account_id, txn_month, monthly_txn_count, monthly_volume_inr,
                       LAG(monthly_txn_count) OVER (PARTITION BY account_id ORDER BY txn_month) AS prev_month_count
                FROM monthly_activity
            )
            SELECT account_id, txn_month, prev_month_count, monthly_txn_count,
                   (monthly_txn_count - prev_month_count) AS count_increase,
                   ROUND((monthly_txn_count - prev_month_count) * 100.0 / NULLIF(prev_month_count, 0), 2) AS pct_increase
            FROM with_prev
            WHERE prev_month_count IS NOT NULL AND monthly_txn_count > prev_month_count
            ORDER BY count_increase DESC, pct_increase DESC
            LIMIT 50
        """,
    }


def run_all_sql_investigations(
    engine: Engine,
    output_dir: Path | None = None,
) -> dict[str, dict[str, Any]]:
    """Execute all 15 SQL investigation queries and save CSV results."""
    target = output_dir or PATHS.sql_results_dir
    target.mkdir(parents=True, exist_ok=True)
    dialect = engine.dialect.name
    queries = get_investigation_queries(dialect=dialect)

    results_meta: dict[str, dict[str, Any]] = {}
    summary_rows: list[dict[str, Any]] = []

    with engine.connect() as conn:
        for name, sql in queries.items():
            df = pd.read_sql_query(text(sql), conn)
            csv_path = target / f"{name}.csv"
            df.to_csv(csv_path, index=False)
            results_meta[name] = {
                "rows": len(df),
                "columns": list(df.columns),
                "csv_path": str(csv_path),
            }
            summary_rows.append(
                {
                    "query_name": name,
                    "dialect_executed": dialect,
                    "row_count": len(df),
                    "columns": ", ".join(df.columns),
                    "output_file": csv_path.name,
                }
            )
            logger.info("SQL %-38s -> %5d rows (%s)", name, len(df), csv_path.name)

    pd.DataFrame(summary_rows).to_csv(target / "00_sql_execution_summary.csv", index=False)
    return results_meta


def compute_transaction_kpis(txns_df: pd.DataFrame) -> dict[str, Any]:
    """Compute core banking transaction KPIs dynamically from a DataFrame."""
    if txns_df.empty:
        return {
            "total_transactions": 0,
            "total_debit_amount": 0.0,
            "total_credit_amount": 0.0,
            "successful_transactions": 0,
            "failed_transactions": 0,
            "pending_transactions": 0,
            "failure_rate_pct": 0.0,
            "avg_transaction_amount": 0.0,
        }
    amt = pd.to_numeric(txns_df["transaction_amount"], errors="coerce").fillna(0.0)
    total = len(txns_df)
    debit_total = float(amt[txns_df["transaction_type"] == "Debit"].sum())
    credit_total = float(amt[txns_df["transaction_type"] == "Credit"].sum())
    succ = int((txns_df["transaction_status"] == "Success").sum())
    fail = int((txns_df["transaction_status"] == "Failed").sum())
    pend = int((txns_df["transaction_status"] == "Pending").sum())
    return {
        "total_transactions": total,
        "total_debit_amount": round(debit_total, 2),
        "total_credit_amount": round(credit_total, 2),
        "successful_transactions": succ,
        "failed_transactions": fail,
        "pending_transactions": pend,
        "failure_rate_pct": round(fail / total * 100, 2) if total else 0.0,
        "avg_transaction_amount": round(float(amt.abs().mean()), 2),
    }
