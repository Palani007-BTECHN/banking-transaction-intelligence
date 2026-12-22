"""Unit tests for rules R01-R07 using small hand-made inputs."""

from __future__ import annotations

import pandas as pd

from src.suspicious_detection import detect_suspicious_activity, haversine_km

ACCOUNTS = pd.DataFrame({"account_id": ["A1", "A2"], "account_status": ["Active", "Blocked"]})


def rules(*rows):
    base = dict(account_id="A1", transaction_date="2026-12-01", transaction_time="10:00:00",
                transaction_type="Debit", transaction_amount=100.0, transaction_location="Mumbai",
                transaction_status="Success")
    txns = pd.DataFrame([{**base, "transaction_id": f"T{i}", **r} for i, r in enumerate(rows)])
    return list(detect_suspicious_activity(txns, ACCOUNTS)["detection_rule"])


def at(*times, **extra):
    return [{"transaction_time": t, **extra} for t in times]


def test_haversine_mumbai_delhi():
    assert 1100 < haversine_km(19.076, 72.8777, 28.6139, 77.209) < 1200


def test_r01_threshold_is_exclusive():
    assert rules({"transaction_amount": 100_000.0}) == []
    assert rules({"transaction_amount": 100_001.0}) == ["R01"]


def test_r02_flags_every_transaction_in_the_burst():
    assert rules(*at("10:00:00", "10:05:00", "10:10:00")) == ["R02"] * 3
    assert rules(*at("10:00:00", "10:05:00", "10:10:01")) == []


def test_r03_more_than_ten_in_a_day():
    hours = [f"{h:02d}:00:00" for h in range(8, 19)]
    assert rules(*at(*hours[:10])) == []
    assert rules(*at(*hours)) == ["R03"] * 11


def test_r04_distant_and_unmapped_locations():
    later = {"transaction_time": "10:30:00"}
    assert rules({}, {**later, "transaction_location": "Delhi"}) == ["R04"]
    assert rules({}, {**later, "transaction_location": "Unknown Town"}) == []


def test_r05_needs_three_failures():
    fails = at("10:00:00", "11:00:00", "12:00:00", transaction_status="Failed")
    success = {"transaction_time": "13:00:00"}
    assert rules(*fails, success) == ["R05"]
    assert rules(*fails[:2], success) == []


def test_r06_blocked_account():
    assert rules({"account_id": "A2"}) == ["R06"]


def test_r07_compares_with_own_history():
    history = [{"transaction_date": f"2026-11-{d:02d}", "transaction_amount": 1000.0 + d} for d in range(1, 16)]
    assert rules(*history, {"transaction_amount": 30_000.0}) == ["R07"]
    assert rules(*history[:4], {"transaction_amount": 30_000.0}) == []  # not enough history
