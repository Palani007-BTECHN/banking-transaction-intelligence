"""Central Execution Entry Point for the Banking Transaction Intelligence System.

Usage:
    python main.py generate   # Generate synthetic Indian banking datasets
    python main.py etl        # Run ETL pipeline (clean, validate, load DB, reports)
    python main.py detect     # Run R01-R07 detection engine & risk scoring
    python main.py reports    # Execute 15 SQL investigation queries & reconciliation
    python main.py all        # Execute the complete end-to-end workflow safely
"""

from __future__ import annotations

import argparse
import sys

from config.settings import DATA_LABEL, PATHS
from src.generate_data import generate_all_datasets
from src.etl_pipeline import run_etl_pipeline
from src.logging_config import get_logger
from src.report_generator import generate_all_reports, run_detection_and_scoring

logger = get_logger(__name__)


def cmd_generate(force: bool = True) -> None:
    generate_all_datasets(force=force)


def cmd_etl() -> None:
    run_etl_pipeline(load_to_db=True)


def cmd_detect() -> None:
    run_detection_and_scoring()


def cmd_reports() -> None:
    generate_all_reports()


def cmd_all() -> None:
    print("\n" + "#" * 68)
    print("  BANKING TRANSACTION INTELLIGENCE SYSTEM - FULL PIPELINE")
    print(f"  {DATA_LABEL}")
    print("#" * 68 + "\n")

    # 1-2. Generate datasets if missing
    raw_ready = all(
        (PATHS.raw_dir / name).exists()
        for name in ("branches.csv", "customers.csv", "accounts.csv", "transactions.csv")
    )
    if not raw_ready:
        generate_all_datasets(force=True)
    else:
        logger.info("Raw datasets already exist; preserving original raw files unchanged.")

    # 3-4. Run ETL & load MySQL (if configured) + offline SQLite mirror
    etl_summary = run_etl_pipeline(load_to_db=True)

    # 5-7. Run detection rules R01-R07 & risk scoring
    det_summary = run_detection_and_scoring()

    # 8. Execute all 15 SQL investigation queries & reconciliation
    rep_summary = generate_all_reports()

    # 9. Final execution summary
    print("\n" + "#" * 68)
    print("  FINAL PIPELINE EXECUTION SUMMARY")
    print("#" * 68)
    print(f"  Valid Transactions     : {etl_summary['valid_counts']['transactions']:,}")
    print(f"  Rejected (Dup/Inc/Inv) : {sum(etl_summary['rejected_transactions'].values()):,}")
    print(f"  Database Mode          : {rep_summary['db_mode']}")
    print(f"  SQL Queries Executed   : {rep_summary['sql_queries_executed']}/15")
    print(f"  Total Rule Alerts      : {det_summary['total_rule_alerts']:,}")
    print(f"  Unique Flagged Txns    : {det_summary['unique_flagged_transactions']:,}")
    print(f"  Unique Flagged Accts   : {det_summary['unique_flagged_accounts']:,}")
    print(f"  Reconciliation Status  : {rep_summary['reconciliation']['status']}")
    print("  Dashboard Command      : streamlit run app.py")
    print("#" * 68 + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Banking Transaction Intelligence System CLI"
    )
    parser.add_argument(
        "command",
        choices=["generate", "etl", "detect", "reports", "all"],
        help="Pipeline stage to execute",
    )
    parser.add_argument(
        "--force-generate",
        action="store_true",
        help="Regenerate raw datasets even if they already exist",
    )
    args = parser.parse_args(argv)

    if args.command == "generate":
        cmd_generate(force=True)
    elif args.command == "etl":
        cmd_etl()
    elif args.command == "detect":
        cmd_detect()
    elif args.command == "reports":
        cmd_reports()
    elif args.command == "all":
        if args.force_generate:
            cmd_generate(force=True)
        cmd_all()
    return 0


if __name__ == "__main__":
    sys.exit(main())
