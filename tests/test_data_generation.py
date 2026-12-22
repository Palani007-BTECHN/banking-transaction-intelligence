"""Tests for synthetic dataset generation and relational integrity."""

from __future__ import annotations

import pandas as pd

from config.settings import PATHS


def test_raw_files_exist():
    for fname in ("branches.csv", "customers.csv", "accounts.csv", "transactions.csv"):
        path = PATHS.raw_dir / fname
        assert path.exists(), f"Missing raw dataset: {path}"
    assert (PATHS.sample_data_dir / "scenario_reference.csv").exists()


def test_dataset_volumes_and_columns():
    branches = pd.read_csv(PATHS.raw_dir / "branches.csv")
    customers = pd.read_csv(PATHS.raw_dir / "customers.csv")
    accounts = pd.read_csv(PATHS.raw_dir / "accounts.csv")
    txns = pd.read_csv(PATHS.raw_dir / "transactions.csv")

    assert len(branches) == 25
    assert len(customers) == 2000
    assert len(accounts) == 2500
    assert 49000 <= len(txns) <= 52000

    assert set(branches.columns) == {"branch_id", "branch_name", "city", "state", "branch_manager"}
    assert set(customers.columns) == {
        "customer_id", "customer_name", "email", "phone_number", "city", "state", "registration_date"
    }
    assert set(accounts.columns) == {
        "account_id", "customer_id", "account_type", "branch_name",
        "account_open_date", "account_status", "available_balance",
    }
    assert set(txns.columns) == {
        "transaction_id", "account_id", "transaction_date", "transaction_time",
        "transaction_type", "transaction_amount", "transaction_mode",
        "merchant_name", "transaction_location", "transaction_status",
    }


def test_customer_and_branch_relationships_in_cleaned_data():
    branches = pd.read_csv(PATHS.processed_dir / "cleaned_branches.csv")
    customers = pd.read_csv(PATHS.processed_dir / "cleaned_customers.csv")
    accounts = pd.read_csv(PATHS.processed_dir / "cleaned_accounts.csv")
    txns = pd.read_csv(PATHS.processed_dir / "cleaned_transactions.csv")

    assert accounts["customer_id"].isin(customers["customer_id"]).all()
    assert accounts["branch_name"].isin(branches["branch_name"]).all()
    assert txns["account_id"].isin(accounts["account_id"]).all()


def test_scenario_reference_covers_all_rules():
    scenarios = pd.read_csv(PATHS.sample_data_dir / "scenario_reference.csv")
    issues = " ".join(scenarios["rule_or_issue"].unique().tolist())
    for token in ("R01", "R02", "R03", "R04", "R05", "R06", "R07", "INCIDENT_01", "INCIDENT_02", "INCIDENT_03", "INCIDENT_04"):
        assert token in issues, f"Scenario reference missing {token}"
