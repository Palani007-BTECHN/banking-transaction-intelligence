"""Data cleaning and standardization module (Member 1).

Handles:
  - Whitespace trimming and casing normalization
  - Date standardization (handles YYYY-MM-DD, DD/MM/YYYY, YYYY.MM.DD, DD-Mon-YYYY)
  - Time standardization (HH:MM:SS)
  - Negative amount classification (explicit refund/reversal vs invalid negative)
  - City/location normalization with WGS-84 coordinate lookup
  - Duplicate transaction detection (exact duplicates vs ID collisions with different payloads)
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd

from config.settings import (
    INDIAN_CITY_COORDS,
    REVERSAL_KEYWORDS,
    VALID_ACCOUNT_STATUSES,
    VALID_ACCOUNT_TYPES,
    VALID_TRANSACTION_MODES,
    VALID_TRANSACTION_STATUSES,
    VALID_TRANSACTION_TYPES,
)

# Case-insensitive lookup for canonical city names + common aliases
_CITY_LOOKUP: dict[str, str] = {city.lower(): city for city in INDIAN_CITY_COORDS}
_CITY_LOOKUP.update(
    {
        "bangalore": "Bengaluru",
        "bombay": "Mumbai",
        "new delhi": "Delhi",
        "madras": "Chennai",
        "calcutta": "Kolkata",
        "cochin": "Kochi",
        "trivandrum": "Thiruvananthapuram",
    }
)

_MISSING_TOKENS = {"", "nan", "none", "null", "n/a", "na", "-", "unknown"}


def _clean_str(series: pd.Series) -> pd.Series:
    return series.fillna("").astype(str).str.strip()


def _is_missing_token(val: Any) -> bool:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return True
    return str(val).strip().lower() in _MISSING_TOKENS


def parse_single_date(val: Any) -> str | None:
    """Parse common date formats into ISO YYYY-MM-DD; return None if unparseable."""
    if _is_missing_token(val):
        return None
    s = str(val).strip()
    formats = [
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%Y.%m.%d",
        "%d-%b-%Y",
        "%d-%B-%Y",
        "%d-%m-%Y",
        "%Y/%m/%d",
    ]
    for fmt in formats:
        try:
            dt = datetime.strptime(s, fmt)
            if 1990 <= dt.year <= 2030:
                return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def standardize_dates(series: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Return (iso_date_series, format_standardized_flag)."""
    raw_clean = _clean_str(series)
    iso_regex = re.compile(r"^\d{4}-\d{2}-\d{2}$")

    parsed_vals: list[str | None] = []
    was_reformatted: list[bool] = []
    for val in raw_clean:
        iso = parse_single_date(val)
        parsed_vals.append(iso)
        was_reformatted.append(bool(iso is not None and not iso_regex.match(val)))
    return pd.Series(parsed_vals, index=series.index, dtype="object"), pd.Series(
        was_reformatted, index=series.index, dtype=bool
    )


def parse_single_time(val: Any) -> str | None:
    """Parse common time strings into HH:MM:SS; return None if invalid."""
    if _is_missing_token(val):
        return None
    s = str(val).strip()
    for fmt in ("%H:%M:%S", "%H:%M", "%I:%M:%S %p", "%I:%M %p"):
        try:
            return datetime.strptime(s, fmt).strftime("%H:%M:%S")
        except ValueError:
            continue
    return None


def standardize_times(series: pd.Series) -> pd.Series:
    return pd.Series([parse_single_time(v) for v in _clean_str(series)], index=series.index, dtype="object")


def normalize_location(val: Any) -> tuple[str | None, float | None, float | None, str]:
    """Normalize city name and map to (canonical_city, lat, lon, location_quality)."""
    if _is_missing_token(val):
        return None, None, None, "MISSING"
    cleaned = re.sub(r"\s+", " ", str(val).strip())
    key = cleaned.lower()
    if key in _CITY_LOOKUP:
        city = _CITY_LOOKUP[key]
        lat, lon, _ = INDIAN_CITY_COORDS[city]
        return city, lat, lon, "MAPPED"
    return cleaned, None, None, "UNMAPPED"


def is_explicit_reversal(merchant_name: str, txn_type: str | None) -> bool:
    """Return True if merchant description explicitly denotes a refund or reversal."""
    text = (merchant_name or "").lower()
    if any(kw in text for kw in REVERSAL_KEYWORDS):
        return True
    return False


def clean_branches(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in out.columns:
        out[col] = _clean_str(out[col])
    out = out.drop_duplicates(subset=["branch_id"], keep="first").reset_index(drop=True)
    return out


def clean_customers(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Clean customers and return (valid_customers, rejected_customers)."""
    out = df.copy()
    for col in out.columns:
        out[col] = _clean_str(out[col])
    out["registration_date_std"], _ = standardize_dates(out["registration_date"])
    out["email"] = out["email"].str.lower()
    out["city_norm"] = out["city"].apply(lambda x: normalize_location(x)[0] or x)
    out["city"] = out["city_norm"]
    out = out.drop(columns=["city_norm"])

    issues: list[str] = []
    for _, row in out.iterrows():
        r_issues = []
        if not row["customer_id"]:
            r_issues.append("MISSING_CUSTOMER_ID")
        if not row["customer_name"]:
            r_issues.append("MISSING_CUSTOMER_NAME")
        if not row["registration_date_std"]:
            r_issues.append("INVALID_REGISTRATION_DATE")
        issues.append(";".join(r_issues))
    out["rejection_reason"] = issues
    out["is_dup"] = out["customer_id"].duplicated(keep="first")
    out.loc[out["is_dup"], "rejection_reason"] = out.loc[out["is_dup"], "rejection_reason"].apply(
        lambda s: f"{s};DUPLICATE_CUSTOMER_ID".strip(";")
    )

    rejected = out[out["rejection_reason"] != ""].drop(columns=["is_dup"]).copy()
    valid = out[out["rejection_reason"] == ""].drop(columns=["is_dup", "rejection_reason"]).copy()
    valid["registration_date"] = valid["registration_date_std"]
    valid = valid.drop(columns=["registration_date_std"]).reset_index(drop=True)
    return valid, rejected.reset_index(drop=True)


def clean_accounts(
    df: pd.DataFrame,
    valid_customer_ids: set[str],
    valid_branch_names: set[str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Clean accounts and verify customer/branch references."""
    out = df.copy()
    for col in out.columns:
        out[col] = _clean_str(out[col])
    out["account_open_date_std"], _ = standardize_dates(out["account_open_date"])
    out["available_balance_num"] = pd.to_numeric(out["available_balance"], errors="coerce")

    type_map = {t.lower(): t for t in VALID_ACCOUNT_TYPES}
    status_map = {s.lower(): s for s in VALID_ACCOUNT_STATUSES}
    out["account_type"] = out["account_type"].str.lower().map(type_map).fillna(out["account_type"])
    out["account_status"] = out["account_status"].str.lower().map(status_map).fillna(out["account_status"])

    reasons: list[str] = []
    seen_ids: set[str] = set()
    for _, row in out.iterrows():
        r = []
        aid = row["account_id"]
        cid = row["customer_id"]
        if not aid:
            r.append("MISSING_ACCOUNT_ID")
        elif aid in seen_ids:
            r.append("DUPLICATE_ACCOUNT_ID")
        seen_ids.add(aid)

        if _is_missing_token(cid):
            r.append("MISSING_CUSTOMER_REF")
        elif cid not in valid_customer_ids:
            r.append("ORPHAN_CUSTOMER_REF")

        if row["branch_name"] not in valid_branch_names:
            r.append("INVALID_BRANCH_REF")
        if row["account_type"] not in VALID_ACCOUNT_TYPES:
            r.append("INVALID_ACCOUNT_TYPE")
        if row["account_status"] not in VALID_ACCOUNT_STATUSES:
            r.append("INVALID_ACCOUNT_STATUS")
        if not row["account_open_date_std"]:
            r.append("INVALID_OPEN_DATE")
        if pd.isna(row["available_balance_num"]):
            r.append("INVALID_BALANCE")
        reasons.append(";".join(r))

    out["rejection_reason"] = reasons
    rejected = out[out["rejection_reason"] != ""].copy()
    valid = out[out["rejection_reason"] == ""].copy()
    valid["account_open_date"] = valid["account_open_date_std"]
    valid["available_balance"] = valid["available_balance_num"].round(2)
    valid = valid.drop(columns=["account_open_date_std", "available_balance_num", "rejection_reason"]).reset_index(
        drop=True
    )
    return valid, rejected.reset_index(drop=True)


def detect_duplicate_transactions(df: pd.DataFrame) -> pd.DataFrame:
    """Annotate transaction_id duplicates, distinguishing exact duplicates from payload conflicts.

    Adds columns:
      - dup_group_size: count of rows sharing transaction_id
      - dup_status: UNIQUE | KEPT_FIRST_EXACT | EXACT_DUPLICATE | ID_COLLISION_CONFLICT
    """
    out = df.copy()
    tid = _clean_str(out["transaction_id"])
    payload_cols = [
        "account_id", "transaction_date", "transaction_time",
        "transaction_type", "transaction_amount", "transaction_mode",
        "merchant_name", "transaction_location", "transaction_status",
    ]
    payload_sig = out[payload_cols].fillna("").astype(str).apply(lambda col: col.str.strip()).agg("|".join, axis=1)

    group_sizes = tid.map(tid.value_counts())
    n_unique_payloads = payload_sig.groupby(tid).transform("nunique")
    is_first = ~tid.duplicated(keep="first")

    statuses = np.where(
        group_sizes == 1,
        "UNIQUE",
        np.where(
            n_unique_payloads == 1,
            np.where(is_first, "KEPT_FIRST_EXACT", "EXACT_DUPLICATE"),
            np.where(is_first, "KEPT_FIRST_CONFLICT", "ID_COLLISION_CONFLICT"),
        ),
    )
    out["dup_group_size"] = group_sizes.astype(int)
    out["dup_status"] = statuses
    return out


def clean_transactions(df: pd.DataFrame) -> pd.DataFrame:
    """Clean & standardize raw transaction columns without silently deleting any record."""
    out = df.copy()
    for col in out.columns:
        out[col] = _clean_str(out[col])

    # Keep original fields for auditability
    out["raw_transaction_date"] = out["transaction_date"]
    out["raw_transaction_amount"] = out["transaction_amount"]
    out["raw_transaction_location"] = out["transaction_location"]

    # Standardize date & time
    out["transaction_date_std"], out["date_was_reformatted"] = standardize_dates(out["transaction_date"])
    out["transaction_time_std"] = standardize_times(out["transaction_time"])

    # Standardize categorical domains (casing only; invalid values remain visible)
    type_map = {t.lower(): t for t in VALID_TRANSACTION_TYPES}
    mode_map = {m.lower(): m for m in VALID_TRANSACTION_MODES}
    status_map = {s.lower(): s for s in VALID_TRANSACTION_STATUSES}
    out["transaction_type_std"] = out["transaction_type"].str.lower().map(type_map).fillna(out["transaction_type"])
    out["transaction_mode_std"] = out["transaction_mode"].str.lower().map(mode_map).fillna(out["transaction_mode"])
    out["transaction_status_std"] = out["transaction_status"].str.lower().map(status_map).fillna(out["transaction_status"])

    # Parse numeric amount
    out["transaction_amount_num"] = pd.to_numeric(out["transaction_amount"], errors="coerce")

    # Classify negative amounts carefully (Incident 03)
    reversal_mask = [
        is_explicit_reversal(m, t) for m, t in zip(out["merchant_name"], out["transaction_type_std"])
    ]
    out["is_reversal_keyword"] = pd.Series(reversal_mask, index=out.index, dtype=bool)
    out["is_valid_reversal"] = (out["transaction_amount_num"] < 0) & out["is_reversal_keyword"]
    out["is_invalid_negative"] = (out["transaction_amount_num"] < 0) & (~out["is_reversal_keyword"])

    # Normalize location & attach coordinates
    loc_tuples = [normalize_location(loc) for loc in out["transaction_location"]]
    out["transaction_location_std"] = [t[0] for t in loc_tuples]
    out["location_lat"] = [t[1] for t in loc_tuples]
    out["location_lon"] = [t[2] for t in loc_tuples]
    out["location_quality"] = [t[3] for t in loc_tuples]

    # Duplicate annotation (Incident 01)
    out = detect_duplicate_transactions(out)

    return out
