"""Tests for data cleaning, standardization, and duplicate detection."""

from __future__ import annotations

import pandas as pd

from src.data_cleaning import (
    clean_transactions,
    detect_duplicate_transactions,
    normalize_location,
    parse_single_date,
    parse_single_time,
)


def test_date_standardization():
    assert parse_single_date("2026-11-25") == "2026-11-25"
    assert parse_single_date("25/11/2026") == "2026-11-25"
    assert parse_single_date("2026.11.25") == "2026-11-25"
    assert parse_single_date("15-Nov-2026") == "2026-11-15"
    assert parse_single_date("32/13/2026") is None
    assert parse_single_date("not-a-date") is None
    assert parse_single_date("") is None


def test_time_standardization():
    assert parse_single_time("14:30:05") == "14:30:05"
    assert parse_single_time("09:15") == "09:15:00"
    assert parse_single_time("02:10 PM") == "14:10:00"
    assert parse_single_time("25:99:00") is None


def test_location_normalization_and_coords():
    city, lat, lon, qual = normalize_location("  mumbai ")
    assert city == "Mumbai" and qual == "MAPPED" and lat is not None and lon is not None

    city2, _, _, qual2 = normalize_location("new delhi")
    assert city2 == "Delhi" and qual2 == "MAPPED"

    city3, lat3, lon3, qual3 = normalize_location("UnknownCity")
    assert qual3 == "UNMAPPED" and lat3 is None and lon3 is None

    city4, lat4, lon4, qual4 = normalize_location("")
    assert city4 is None and qual4 == "MISSING" and lat4 is None and lon4 is None


def test_duplicate_detection_exact_vs_conflict():
    df = pd.DataFrame(
        [
            {"transaction_id": "T1", "account_id": "A1", "transaction_date": "2026-12-01", "transaction_time": "10:00:00",
             "transaction_type": "Debit", "transaction_amount": "500", "transaction_mode": "UPI",
             "merchant_name": "Swiggy", "transaction_location": "Mumbai", "transaction_status": "Success"},
            {"transaction_id": "T1", "account_id": "A1", "transaction_date": "2026-12-01", "transaction_time": "10:00:00",
             "transaction_type": "Debit", "transaction_amount": "500", "transaction_mode": "UPI",
             "merchant_name": "Swiggy", "transaction_location": "Mumbai", "transaction_status": "Success"},
            {"transaction_id": "T1", "account_id": "A1", "transaction_date": "2026-12-01", "transaction_time": "10:00:00",
             "transaction_type": "Debit", "transaction_amount": "500", "transaction_mode": "UPI",
             "merchant_name": "Swiggy", "transaction_location": "Mumbai", "transaction_status": "Success"},
            {"transaction_id": "T2", "account_id": "A1", "transaction_date": "2026-12-01", "transaction_time": "11:00:00",
             "transaction_type": "Debit", "transaction_amount": "200", "transaction_mode": "UPI",
             "merchant_name": "Zomato", "transaction_location": "Pune", "transaction_status": "Success"},
            {"transaction_id": "T2", "account_id": "A1", "transaction_date": "2026-12-01", "transaction_time": "11:05:00",
             "transaction_type": "Debit", "transaction_amount": "900", "transaction_mode": "Card",
             "merchant_name": "Amazon", "transaction_location": "Pune", "transaction_status": "Success"},
        ]
    )
    res = detect_duplicate_transactions(df)
    assert list(res["dup_status"]) == [
        "KEPT_FIRST_EXACT", "EXACT_DUPLICATE", "EXACT_DUPLICATE",
        "KEPT_FIRST_CONFLICT", "ID_COLLISION_CONFLICT",
    ]


def test_negative_amount_reversal_vs_invalid():
    df = pd.DataFrame(
        [
            {"transaction_id": "T_REF", "account_id": "A1", "transaction_date": "2026-12-01", "transaction_time": "10:00:00",
             "transaction_type": "Credit", "transaction_amount": "-450.00", "transaction_mode": "UPI",
             "merchant_name": "Amazon India - REFUND", "transaction_location": "Mumbai", "transaction_status": "Success"},
            {"transaction_id": "T_BAD", "account_id": "A1", "transaction_date": "2026-12-01", "transaction_time": "10:05:00",
             "transaction_type": "Debit", "transaction_amount": "-450.00", "transaction_mode": "Card",
             "merchant_name": "DMart Retail", "transaction_location": "Mumbai", "transaction_status": "Success"},
        ]
    )
    cleaned = clean_transactions(df)
    assert bool(cleaned.loc[0, "is_valid_reversal"]) is True
    assert bool(cleaned.loc[0, "is_invalid_negative"]) is False
    assert bool(cleaned.loc[1, "is_valid_reversal"]) is False
    assert bool(cleaned.loc[1, "is_invalid_negative"]) is True
