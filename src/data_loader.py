"""Dataset extraction and initial profiling module (Member 1)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from config.settings import PATHS
from src.logging_config import get_logger

logger = get_logger(__name__)

RAW_FILENAMES = {
    "branches": "branches.csv",
    "customers": "customers.csv",
    "accounts": "accounts.csv",
    "transactions": "transactions.csv",
}


def load_raw_datasets(raw_dir: Path | None = None) -> dict[str, pd.DataFrame]:
    """Load all four raw CSV datasets preserving raw strings for strict validation."""
    base = raw_dir or PATHS.raw_dir
    datasets: dict[str, pd.DataFrame] = {}

    for key, filename in RAW_FILENAMES.items():
        path = base / filename
        if not path.exists():
            raise FileNotFoundError(f"Required raw dataset not found: {path}")
        # Read as object/str where needed so invalid dates/IDs aren't silently mangled
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
        datasets[key] = df
        logger.info("Loaded raw %-12s : %6d rows, %2d cols from %s", key, len(df), df.shape[1], path.name)

    return datasets


def load_processed_datasets(processed_dir: Path | None = None) -> dict[str, pd.DataFrame]:
    """Load all four cleaned datasets from data/processed/."""
    base = processed_dir or PATHS.processed_dir
    mapping = {
        "branches": "cleaned_branches.csv",
        "customers": "cleaned_customers.csv",
        "accounts": "cleaned_accounts.csv",
        "transactions": "cleaned_transactions.csv",
    }
    datasets: dict[str, pd.DataFrame] = {}
    for key, filename in mapping.items():
        path = base / filename
        if not path.exists():
            raise FileNotFoundError(f"Processed dataset not found: {path}. Run ETL first.")
        df = pd.read_csv(path)
        datasets[key] = df
    return datasets


def explore_dataset(df: pd.DataFrame, name: str) -> dict[str, Any]:
    """Compute structural and data-quality exploration metrics for a raw DataFrame."""
    null_or_blank = {}
    for col in df.columns:
        series = df[col].fillna("").astype(str).str.strip()
        null_or_blank[col] = int(((series == "") | (series.str.lower().isin({"nan", "none", "null"}))).sum())

    exact_dups = int(df.duplicated().sum())
    id_col = df.columns[0]
    id_dups = int(df[id_col].astype(str).str.strip().duplicated().sum()) if id_col.endswith("_id") else 0

    return {
        "dataset": name,
        "rows": int(len(df)),
        "columns": list(df.columns),
        "column_count": int(len(df.columns)),
        "dtypes": {col: str(dt) for col, dt in df.dtypes.items()},
        "missing_or_blank_by_column": null_or_blank,
        "total_missing_cells": int(sum(null_or_blank.values())),
        "exact_duplicate_rows": exact_dups,
        "duplicate_primary_ids": id_dups,
    }


def explore_all_datasets(datasets: dict[str, pd.DataFrame]) -> list[dict[str, Any]]:
    """Return exploration summaries for all four banking datasets."""
    return [explore_dataset(df, name) for name, df in datasets.items()]
