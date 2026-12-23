"""Unit tests for scores, bands and consolidation."""

from __future__ import annotations

import pandas as pd
import pytest

from src.risk_scoring import consolidate_transactions, risk_band, rule_score, summarise_accounts


@pytest.mark.parametrize("score,band", [
    (30, "LOW RISK"), (31, "MEDIUM RISK"), (60, "MEDIUM RISK"), (61, "HIGH RISK"),
])
def test_band_boundaries(score, band):
    assert risk_band(score) == band


def test_severity_add_ons():
    assert rule_score("R01", amount=150_000) == 28
    assert rule_score("R01", amount=200_000) == 35
    assert rule_score("R01", amount=300_000) == 42
    assert rule_score("R06", account_status="Blocked") == 65
    assert rule_score("R07", reason="Debit INR 1 is 12.0x account avg") == 38


def alerts(*pairs):
    return pd.DataFrame([
        dict(transaction_id="T1", account_id="A1", transaction_date="2026-12-01",
             transaction_time="10:00:00", transaction_amount=500.0, detection_rule=rule,
             reason="x", risk_score=score) for rule, score in pairs])


def test_multiple_rules_add_bonus_and_cap():
    assert consolidate_transactions(alerts(("R01", 42), ("R07", 28)))["risk_score"].iat[0] == 76
    assert consolidate_transactions(alerts(("R04", 34), ("R06", 65)))["risk_score"].iat[0] == 100


def test_account_summary():
    accounts = pd.DataFrame([dict(account_id="A1", customer_id="C1", branch_name="B",
                                  account_type="Savings", account_status="Active")])
    row = summarise_accounts(consolidate_transactions(alerts(("R01", 28), ("R07", 28))), accounts).iloc[0]
    assert (row["account_risk_score"], row["risk_category"]) == (70, "HIGH RISK")
