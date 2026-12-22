"""Synthetic Indian Banking Dataset Generator.

SYNTHETIC DEMONSTRATION DATA - NO REAL PERSONAL OR BANKING INFORMATION.

Generates four interconnected raw CSV datasets inside data/raw/:
  - branches.csv     (25 branches)
  - customers.csv    (2,000 customers)
  - accounts.csv     (2,500 accounts)
  - transactions.csv (~50,000 transactions + controlled anomalies)

And documents deliberately injected suspicious & data-quality scenarios in:
  - data/sample_data/scenario_reference.csv
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from config.settings import DATA_LABEL, INDIAN_CITY_COORDS, PATHS, RANDOM_SEED
from src.logging_config import get_logger

logger = get_logger(__name__)

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan",
    "Krishna", "Ishaan", "Rohan", "Karthik", "Siddharth", "Rahul", "Amit", "Suresh",
    "Vikram", "Nikhil", "Pranav", "Harsh", "Ananya", "Diya", "Saanvi", "Aadhya",
    "Isha", "Kavya", "Meera", "Priya", "Sneha", "Neha", "Pooja", "Divya",
    "Riya", "Shreya", "Anjali", "Lakshmi", "Nandini", "Tanvi", "Swati", "Rekha",
    "Manoj", "Deepak", "Rajesh", "Sanjay", "Varun", "Kunal", "Gaurav", "Ashish",
    "Pavithra", "Bhavana", "Keerthi", "Soundarya", "Harini", "Aishwarya", "Lavanya", "Gayathri",
]

LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Reddy", "Nair", "Iyer", "Rao", "Menon",
    "Gupta", "Singh", "Kumar", "Joshi", "Kulkarni", "Deshmukh", "Mehta", "Shah",
    "Chatterjee", "Banerjee", "Mukherjee", "Bose", "Pillai", "Subramanian", "Krishnan", "Sundaram",
    "Agarwal", "Bansal", "Malhotra", "Kapoor", "Bhat", "Hegde", "Shetty", "Gowda",
    "Mishra", "Pandey", "Tiwari", "Saxena", "Chauhan", "Thakur", "Yadav", "Verma",
]

MERCHANTS_DEBIT = [
    "BigBasket", "Swiggy", "Zomato", "Amazon India", "Flipkart", "Reliance Fresh",
    "Apollo Pharmacy", "HP Petrol Pump", "IndianOil Fuel", "IRCTC Rail",
    "MakeMyTrip", "IndiGo Airlines", "DMart Retail", "Croma Electronics",
    "Tata Power Bill", "Airtel Postpaid", "Jio Fiber", "Netflix India",
    "BookMyShow", "Decathlon Sports", "Myntra Fashion", "Nykaa Beauty",
    "Tanishq Jewellers", "HDFC Ergo Insurance", "LIC Premium", "State Electricity Board",
    "Local Grocery Mart", "Metro Card Recharge", "Uber India", "Ola Cabs",
    "Hospital Pharmacy", "School Tuition Fee", "Rent Payment", "ATM Cash Withdrawal",
]

MERCHANTS_CREDIT = [
    "Salary Credit - Payroll", "Dividend Payout", "Mutual Fund Redemption",
    "Freelance Consulting Fee", "Family Transfer Credit", "FD Interest Credit",
    "Bonus Payout", "Business Invoice Settlement", "Insurance Claim Payout",
    "Tax Refund Credit", "Rent Received", "Savings Interest",
]

REFUND_MERCHANTS = [
    "Amazon India - REFUND",
    "Flipkart - Auto Reversal",
    "Swiggy - REFUND",
    "IRCTC Rail - REVERSAL",
    "MakeMyTrip - Chargeback",
    "UPI - Auto Reversal",
]

BRANCH_SUFFIXES = [
    "Main Branch", "MG Road", "Tech Park", "Civil Lines", "Commercial Street",
    "Station Road", "Residency Road", "Jubilee Hills", "Banjara Hills", "Andheri West",
    "Koramangala", "Indiranagar", "Anna Nagar", "T Nagar", "Salt Lake",
    "Park Street", "Navrangpura", "SG Highway", "Malviya Nagar", "Marine Drive",
    "Koregaon Park", "Hitech City", "Sector 18", "Connaught Place", "Edappally",
]

CITY_LIST = list(INDIAN_CITY_COORDS.keys())


def _generate_branches(rng: np.random.Generator, n_branches: int = 25) -> pd.DataFrame:
    """Create 25 Indian bank branches with unique branch names."""
    cities = CITY_LIST[:n_branches]
    rows: list[dict[str, Any]] = []
    for idx in range(n_branches):
        city = cities[idx]
        state = INDIAN_CITY_COORDS[city][2]
        branch_id = f"BR{idx + 1:03d}"
        branch_name = f"{city} {BRANCH_SUFFIXES[idx]}"
        manager = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
        rows.append(
            {
                "branch_id": branch_id,
                "branch_name": branch_name,
                "city": city,
                "state": state,
                "branch_manager": manager,
            }
        )
    return pd.DataFrame(rows)


def _generate_customers(rng: np.random.Generator, n_customers: int = 2000) -> pd.DataFrame:
    """Create realistic synthetic Indian customers."""
    start_date = date(2020, 1, 1)
    max_days = (date(2026, 6, 30) - start_date).days
    rows: list[dict[str, Any]] = []
    used_phones: set[str] = set()

    for idx in range(n_customers):
        cust_id = f"CUST{idx + 1:05d}"
        fname = str(rng.choice(FIRST_NAMES))
        lname = str(rng.choice(LAST_NAMES))
        name = f"{fname} {lname}"
        domain = rng.choice(["example.in", "demo-mail.in", "synthbank.test", "maildemo.org"])
        email = f"{fname.lower()}.{lname.lower()}{idx + 1}@{domain}"
        while True:
            prefix = rng.choice(["98", "97", "96", "99", "91", "90", "88", "87", "70", "79"])
            phone = f"+91-{prefix}{int(rng.integers(10000000, 99999999))}"
            if phone not in used_phones:
                used_phones.add(phone)
                break
        city = str(rng.choice(CITY_LIST))
        state = INDIAN_CITY_COORDS[city][2]
        reg_date = start_date + timedelta(days=int(rng.integers(0, max_days)))
        rows.append(
            {
                "customer_id": cust_id,
                "customer_name": name,
                "email": email,
                "phone_number": phone,
                "city": city,
                "state": state,
                "registration_date": reg_date.isoformat(),
            }
        )
    return pd.DataFrame(rows)


def _generate_accounts(
    rng: np.random.Generator,
    customers_df: pd.DataFrame,
    branches_df: pd.DataFrame,
    n_accounts: int = 2500,
) -> tuple[pd.DataFrame, list[dict[str, str]]]:
    """Create 2,500 bank accounts linked to customers and branches, plus controlled orphan refs."""
    scenario_rows: list[dict[str, str]] = []
    cust_ids = customers_df["customer_id"].tolist()
    cust_reg_map = dict(
        zip(customers_df["customer_id"], pd.to_datetime(customers_df["registration_date"]).dt.date)
    )
    cust_city_map = dict(zip(customers_df["customer_id"], customers_df["city"]))
    city_to_branch = branches_df.groupby("city")["branch_name"].first().to_dict()
    all_branches = branches_df["branch_name"].tolist()

    rows: list[dict[str, Any]] = []
    # Guarantee every customer gets at least 1 account; remaining 500 get a second account
    assigned_customers = cust_ids.copy()
    extra_customers = rng.choice(cust_ids, size=n_accounts - len(cust_ids), replace=False).tolist()
    assigned_customers.extend(extra_customers)

    for idx in range(n_accounts):
        acc_id = f"ACC{idx + 1:06d}"
        cust_id = assigned_customers[idx]
        acc_type = str(rng.choice(["Savings", "Current"], p=[0.74, 0.26]))
        cust_city = cust_city_map[cust_id]
        if cust_city in city_to_branch and rng.random() < 0.72:
            branch_name = city_to_branch[cust_city]
        else:
            branch_name = str(rng.choice(all_branches))
        reg_dt = cust_reg_map[cust_id]
        max_offset = max(1, (date(2026, 6, 30) - reg_dt).days)
        open_dt = reg_dt + timedelta(days=int(rng.integers(0, min(max_offset, 365))))
        if open_dt > date(2026, 6, 30):
            open_dt = date(2026, 6, 30)

        # Deterministic status distribution: ~92% Active, ~5% Inactive, ~3% Blocked
        status = str(rng.choice(["Active", "Inactive", "Blocked"], p=[0.92, 0.05, 0.03]))
        if acc_type == "Savings":
            balance = round(float(rng.lognormal(mean=10.8, sigma=0.95)), 2)
            balance = float(np.clip(balance, 500.0, 2_500_000.0))
        else:
            balance = round(float(rng.lognormal(mean=12.1, sigma=1.0)), 2)
            balance = float(np.clip(balance, 5_000.0, 12_000_000.0))

        rows.append(
            {
                "account_id": acc_id,
                "customer_id": cust_id,
                "account_type": acc_type,
                "branch_name": branch_name,
                "account_open_date": open_dt.isoformat(),
                "account_status": status,
                "available_balance": balance,
            }
        )

    df = pd.DataFrame(rows)

    # Inject 8 controlled missing/orphan customer references in accounts.csv
    orphan_indices = list(range(n_accounts - 8, n_accounts))
    for i, row_idx in enumerate(orphan_indices):
        acc_id = df.at[row_idx, "account_id"]
        if i < 4:
            df.at[row_idx, "customer_id"] = ""
            note = "Missing customer_id (blank)"
        else:
            df.at[row_idx, "customer_id"] = f"CUST999{i:02d}"
            note = f"Orphan customer_id ({df.at[row_idx, 'customer_id']})"
        scenario_rows.append(
            {
                "scenario_id": f"DQ_CUST_{i + 1:02d}",
                "rule_or_issue": "DATA_QUALITY_MISSING_CUSTOMER_REF",
                "record_type": "account",
                "transaction_id": "",
                "account_id": acc_id,
                "expected_classification": "INCOMPLETE/INVALID",
                "description": note,
            }
        )

    # Make sure accounts used for normal baseline have Active status
    # Reserve specific accounts for deterministic scenarios:
    #   ACC000010 - R01 High value
    #   ACC000020 - R02 Rapid burst
    #   ACC000030 - R03 + INCIDENT 04 (25 txns in a single day vs 2-3 normal)
    #   ACC000040 - R04 Distant locations within short window
    #   ACC000050 - R05 Repeated failed followed by success
    #   ACC000060..062 - R06 Inactive; ACC000065..067 - R06 Blocked
    #   ACC000070 - R07 High debit vs historical baseline
    #   ACC000080..084 - Accounts with ZERO transactions (SQL Query #9)
    #   ACC000090 - INCIDENT 01 (same transaction_id appears 3 times)
    #   ACC000095 - MoM spike account (SQL Query #15)
    for aid in [
        "ACC000010", "ACC000020", "ACC000030", "ACC000040", "ACC000050",
        "ACC000070", "ACC000080", "ACC000081", "ACC000082", "ACC000083", "ACC000084",
        "ACC000090", "ACC000095",
    ]:
        df.loc[df["account_id"] == aid, "account_status"] = "Active"
    for aid in ["ACC000060", "ACC000061", "ACC000062"]:
        df.loc[df["account_id"] == aid, "account_status"] = "Inactive"
    for aid in ["ACC000065", "ACC000066", "ACC000067"]:
        df.loc[df["account_id"] == aid, "account_status"] = "Blocked"

    return df, scenario_rows


def _generate_transactions(
    rng: np.random.Generator,
    accounts_df: pd.DataFrame,
    branches_df: pd.DataFrame,
    n_base_txns: int = 49300,
) -> tuple[pd.DataFrame, list[dict[str, str]]]:
    """Generate ~50,000 transactions with realistic distributions and injected anomalies."""
    scenario_rows: list[dict[str, str]] = []
    zero_txn_accounts = {"ACC000080", "ACC000081", "ACC000082", "ACC000083", "ACC000084"}
    inactive_demo = ["ACC000060", "ACC000061", "ACC000062"]
    blocked_demo = ["ACC000065", "ACC000066", "ACC000067"]
    baseline_demo_accounts = {"ACC000030", "ACC000070"}

    # Only valid Active accounts (excluding zero-txn and dedicated inactive/blocked demo)
    valid_accounts = accounts_df[
        (~accounts_df["customer_id"].astype(str).str.startswith("CUST999"))
        & (accounts_df["customer_id"].astype(str).str.strip() != "")
        & (accounts_df["account_status"] == "Active")
        & (~accounts_df["account_id"].isin(zero_txn_accounts))
        & (~accounts_df["account_id"].isin(baseline_demo_accounts))
    ].copy()

    branch_city_map = dict(zip(branches_df["branch_name"], branches_df["city"]))
    valid_accounts["home_city"] = valid_accounts["branch_name"].map(branch_city_map).fillna("Mumbai")
    acc_ids = valid_accounts["account_id"].to_numpy()
    acc_home_city = valid_accounts["home_city"].to_numpy()

    # Date window: 2026-07-01 to 2026-12-20 (173 days)
    start_ts = datetime(2026, 7, 1, 0, 0, 0)
    total_days = 173

    # Vectorized base transaction generation for speed & realism
    n = n_base_txns
    acc_idx = rng.integers(0, len(acc_ids), size=n)
    chosen_acc = acc_ids[acc_idx]
    chosen_home = acc_home_city[acc_idx]

    day_offsets = rng.integers(0, total_days, size=n)
    hour_probs = np.array([
        0.008, 0.005, 0.004, 0.004, 0.006, 0.012,
        0.025, 0.045, 0.060, 0.075, 0.080, 0.078,
        0.075, 0.070, 0.068, 0.065, 0.068, 0.072,
        0.065, 0.045, 0.032, 0.020, 0.011, 0.007,
    ])
    hour_probs = hour_probs / hour_probs.sum()
    hours = rng.choice(24, size=n, p=hour_probs)
    minutes = rng.integers(0, 60, size=n)
    seconds = rng.integers(0, 60, size=n)

    txn_types = rng.choice(["Debit", "Credit"], size=n, p=[0.69, 0.31])
    txn_modes = rng.choice(
        ["UPI", "ATM", "NEFT", "IMPS", "Card"],
        size=n,
        p=[0.46, 0.14, 0.13, 0.11, 0.16],
    )
    txn_statuses = rng.choice(
        ["Success", "Failed", "Pending"],
        size=n,
        p=[0.895, 0.070, 0.035],
    )

    # Realistic INR amounts (normal range mostly ₹100 to ₹45,000, rare larger salary/NEFT)
    amounts = np.where(
        txn_types == "Debit",
        np.round(np.clip(rng.lognormal(mean=7.6, sigma=1.15, size=n), 50.0, 92000.0), 2),
        np.round(np.clip(rng.lognormal(mean=9.0, sigma=1.05, size=n), 100.0, 95000.0), 2),
    )

    merchants_debit_arr = rng.choice(MERCHANTS_DEBIT, size=n)
    merchants_credit_arr = rng.choice(MERCHANTS_CREDIT, size=n)
    merchants = np.where(txn_types == "Debit", merchants_debit_arr, merchants_credit_arr)

    # Ensure 96% transactions occur in home city to avoid false-positive R04 noise
    other_city_mask = rng.random(n) < 0.04
    random_cities = rng.choice(CITY_LIST, size=n)
    locations = np.where(other_city_mask, random_cities, chosen_home)

    dates = [(start_ts + timedelta(days=int(d))).date().isoformat() for d in day_offsets]
    times = [f"{int(h):02d}:{int(m):02d}:{int(s):02d}" for h, m, s in zip(hours, minutes, seconds)]

    # Generate sequential IDs
    txn_ids = [f"TXN{i + 1:07d}" for i in range(n)]

    rows_df = pd.DataFrame(
        {
            "transaction_id": txn_ids,
            "account_id": chosen_acc,
            "transaction_date": dates,
            "transaction_time": times,
            "transaction_type": txn_types,
            "transaction_amount": amounts,
            "transaction_mode": txn_modes,
            "merchant_name": merchants,
            "transaction_location": locations,
            "transaction_status": txn_statuses,
        }
    )

    # ------------------------------------------------------------------
    # Inject deterministic normal baselines for dedicated demo accounts
    # ------------------------------------------------------------------
    extra_rows: list[dict[str, Any]] = []
    next_id = n + 1

    def _add_txn(
        acc_id: str,
        dt_str: str,
        tm_str: str,
        t_type: str,
        amt: Any,
        mode: str,
        merchant: str,
        loc: str,
        status: str,
        explicit_id: str | None = None,
    ) -> str:
        nonlocal next_id
        tid = explicit_id if explicit_id else f"TXN{next_id:07d}"
        if explicit_id is None:
            next_id += 1
        extra_rows.append(
            {
                "transaction_id": tid,
                "account_id": acc_id,
                "transaction_date": dt_str,
                "transaction_time": tm_str,
                "transaction_type": t_type,
                "transaction_amount": amt,
                "transaction_mode": mode,
                "merchant_name": merchant,
                "transaction_location": loc,
                "transaction_status": status,
            }
        )
        return tid

    def _record(
        scenario_id: str,
        rule_or_issue: str,
        txn_id: str,
        acc_id: str,
        expected: str,
        desc: str,
    ) -> None:
        scenario_rows.append(
            {
                "scenario_id": scenario_id,
                "rule_or_issue": rule_or_issue,
                "record_type": "transaction",
                "transaction_id": txn_id,
                "account_id": acc_id,
                "expected_classification": expected,
                "description": desc,
            }
        )

    # Normal baseline for ACC000030 (2 txns/day over 10 days before Incident 04 spike)
    for d in range(1, 11):
        day_s = f"2026-11-{d:02d}"
        _add_txn("ACC000030", day_s, "09:15:00", "Debit", 1250.0, "UPI", "Swiggy", "Mumbai", "Success")
        _add_txn("ACC000030", day_s, "18:30:00", "Debit", 850.0, "Card", "BigBasket", "Mumbai", "Success")

    # Normal baseline for ACC000070 (30 historical small debits ~₹1,500–₹2,800)
    for d in range(30):
        day_dt = date(2026, 9, 1) + timedelta(days=d * 3)
        amt = round(float(rng.uniform(1400, 2900)), 2)
        _add_txn("ACC000070", day_dt.isoformat(), "11:20:00", "Debit", amt, "UPI", "Reliance Fresh", "Bengaluru", "Success")

    # Month-over-month spike for ACC000095 (Nov: 4 txns, Dec: 18 txns)
    for d in [3, 10, 17, 24]:
        _add_txn("ACC000095", f"2026-11-{d:02d}", "10:00:00", "Debit", 2200.0, "UPI", "DMart Retail", "Chennai", "Success")
    for d in range(1, 19):
        _add_txn("ACC000095", f"2026-12-{d:02d}", "12:15:00", "Debit", 3400.0, "Card", "Amazon India", "Chennai", "Success")

    # ------------------------------------------------------------------
    # R01: High-value transactions (> ₹1,00,000) — 45 deliberate records
    # ------------------------------------------------------------------
    r01_accounts = ["ACC000010", "ACC000011", "ACC000012", "ACC000013", "ACC000014"] + [
        f"ACC{100 + i:06d}" for i in range(40)
    ]
    for i, aid in enumerate(r01_accounts):
        amt = round(float(rng.uniform(125_000, 680_000)), 2)
        if i == 0:
            amt = 485_000.00
        dt_s = (date(2026, 10, 1) + timedelta(days=i % 75)).isoformat()
        tid = _add_txn(
            aid, dt_s, f"{10 + (i % 9):02d}:{15 + (i % 40):02d}:00",
            "Debit" if i % 4 != 0 else "Credit",
            amt,
            str(rng.choice(["NEFT", "IMPS", "Card"])),
            str(rng.choice(["Tanishq Jewellers", "Croma Electronics", "Business Invoice Settlement", "MakeMyTrip"])),
            "Mumbai",
            "Success",
        )
        if i < 10:
            _record(f"R01_{i + 1:02d}", "R01_HIGH_VALUE", tid, aid, "FLAGGED", f"High value INR {amt:,.2f} (> 100,000)")

    # ------------------------------------------------------------------
    # R02: Rapid consecutive transactions (within 10 minutes) — 12 bursts
    # ------------------------------------------------------------------
    r02_accounts = ["ACC000020"] + [f"ACC{200 + i:06d}" for i in range(11)]
    for b_idx, aid in enumerate(r02_accounts):
        base_dt = datetime(2026, 11, 5 + b_idx * 2, 14, 0, 0)
        burst_count = 4 if b_idx < 4 else 3
        for j in range(burst_count):
            cur = base_dt + timedelta(minutes=j * 2, seconds=j * 15)
            tid = _add_txn(
                aid,
                cur.date().isoformat(),
                cur.time().strftime("%H:%M:%S"),
                "Debit",
                round(float(rng.uniform(2500, 18000)), 2),
                "UPI",
                str(rng.choice(["Flipkart", "Amazon India", "ATM Cash Withdrawal", "Swiggy"])),
                "Delhi",
                "Success",
            )
            if b_idx < 5:
                _record(f"R02_{b_idx + 1:02d}_{j + 1}", "R02_RAPID_TRANSACTIONS", tid, aid, "FLAGGED", f"Burst txn {j + 1}/{burst_count} within 10 mins")

    # ------------------------------------------------------------------
    # R03 + INCIDENT 04: High daily frequency (> 10 txns in a day)
    # ACC000030 performs 25 transactions on 2026-11-15 (vs 2/day normal!)
    # ------------------------------------------------------------------
    for j in range(25):
        hour = 8 + (j // 2)
        minute = (j % 2) * 28 + 3
        tid = _add_txn(
            "ACC000030",
            "2026-11-15",
            f"{hour:02d}:{minute:02d}:00",
            "Debit",
            round(float(rng.uniform(800, 4500)), 2),
            str(rng.choice(["UPI", "Card", "IMPS"])),
            str(rng.choice(MERCHANTS_DEBIT)),
            "Mumbai",
            "Success",
        )
        if j < 3 or j == 24:
            _record(f"R03_INC04_{j + 1:02d}", "R03_HIGH_FREQUENCY_INCIDENT_04", tid, "ACC000030", "FLAGGED", "25 txns on 2026-11-15 vs 2/day normal baseline")

    # Additional 6 high-frequency accounts (12–15 txns in one day)
    for k in range(6):
        aid = f"ACC{300 + k:06d}"
        day_s = f"2026-12-{1 + k * 2:02d}"
        cnt = 13 + (k % 3)
        for j in range(cnt):
            tid = _add_txn(
                aid, day_s, f"{9 + (j % 11):02d}:{(j * 17) % 60:02d}:00",
                "Debit", round(float(rng.uniform(500, 3900)), 2),
                "UPI", str(rng.choice(MERCHANTS_DEBIT)), "Hyderabad", "Success",
            )
            if j == 0:
                _record(f"R03_EX_{k + 1:02d}", "R03_HIGH_FREQUENCY", tid, aid, "FLAGGED", f"{cnt} txns on {day_s} (> 10/day)")

    # ------------------------------------------------------------------
    # R04: Distant geographical locations within short time interval — 12 pairs
    # ------------------------------------------------------------------
    city_pairs = [
        ("Mumbai", "Delhi"), ("Bengaluru", "Kolkata"), ("Chennai", "Jaipur"),
        ("Hyderabad", "Chandigarh"), ("Kochi", "Guwahati"), ("Ahmedabad", "Patna"),
        ("Pune", "Lucknow"), ("Mumbai", "Bengaluru"), ("Delhi", "Chennai"),
        ("Kolkata", "Ahmedabad"), ("Indore", "Kochi"), ("Bhubaneswar", "Mumbai"),
    ]
    for idx, (c1, c2) in enumerate(city_pairs):
        aid = "ACC000040" if idx == 0 else f"ACC{400 + idx:06d}"
        dt1 = datetime(2026, 11, 20 + (idx % 10), 10, 15, 0)
        dt2 = dt1 + timedelta(minutes=35 + (idx % 5) * 10)
        t1 = _add_txn(aid, dt1.date().isoformat(), dt1.time().strftime("%H:%M:%S"), "Debit", 4200.0, "Card", "ATM Cash Withdrawal", c1, "Success")
        t2 = _add_txn(aid, dt2.date().isoformat(), dt2.time().strftime("%H:%M:%S"), "Debit", 6800.0, "Card", "Croma Electronics", c2, "Success")
        _record(f"R04_{idx + 1:02d}", "R04_DISTANT_LOCATION", t2, aid, "FLAGGED", f"{c1} -> {c2} in {int((dt2 - dt1).total_seconds() // 60)} mins (ref {t1})")

    # ------------------------------------------------------------------
    # R05: Repeated failed transactions followed by a successful one — 12 sequences
    # ------------------------------------------------------------------
    for idx in range(12):
        aid = "ACC000050" if idx == 0 else f"ACC{500 + idx:06d}"
        base_dt = datetime(2026, 12, 2 + (idx % 12), 16, 0, 0)
        n_fails = 3 if idx % 2 == 0 else 4
        for j in range(n_fails):
            cur = base_dt + timedelta(minutes=j * 6)
            _add_txn(aid, cur.date().isoformat(), cur.time().strftime("%H:%M:%S"), "Debit", 15000.0 + idx * 500, "Card", "Amazon India", "Pune", "Failed")
        succ_dt = base_dt + timedelta(minutes=n_fails * 6 + 5)
        t_succ = _add_txn(aid, succ_dt.date().isoformat(), succ_dt.time().strftime("%H:%M:%S"), "Debit", 15000.0 + idx * 500, "Card", "Amazon India", "Pune", "Success")
        _record(f"R05_{idx + 1:02d}", "R05_FAILED_THEN_SUCCESS", t_succ, aid, "FLAGGED", f"{n_fails} failed txns followed by Success on {aid}")

    # ------------------------------------------------------------------
    # R06: Transactions from Inactive or Blocked accounts — 30 records
    # ------------------------------------------------------------------
    for idx, aid in enumerate(inactive_demo):
        for j in range(5):
            tid = _add_txn(
                aid, f"2026-11-{10 + j * 3:02d}", "13:10:00",
                "Debit", round(float(rng.uniform(3500, 45000)), 2),
                "UPI", "BigBasket", "Mumbai", "Success",
            )
            if j == 0:
                _record(f"R06_INACT_{idx + 1:02d}", "R06_INACTIVE_ACCOUNT", tid, aid, "FLAGGED", f"Transaction on Inactive account {aid}")

    for idx, aid in enumerate(blocked_demo):
        for j in range(5):
            tid = _add_txn(
                aid, f"2026-12-{3 + j * 2:02d}", "19:45:00",
                "Debit", round(float(rng.uniform(8000, 75000)), 2),
                "Card", "ATM Cash Withdrawal", "Delhi", "Success",
            )
            if j == 0:
                _record(f"R06_BLOCK_{idx + 1:02d}", "R06_BLOCKED_ACCOUNT", tid, aid, "FLAGGED", f"Transaction on Blocked account {aid}")

    # ------------------------------------------------------------------
    # R07: Unusually high debit vs historical account baseline — 10 records
    # ------------------------------------------------------------------
    for idx in range(3):
        amt = 38500.0 + idx * 14000.0  # Baseline avg ~₹2,100 -> ~18x-30x spike!
        tid = _add_txn(
            "ACC000070", f"2026-12-{5 + idx * 4:02d}", "15:25:00",
            "Debit", amt, "IMPS", "Croma Electronics", "Bengaluru", "Success",
        )
        _record(f"R07_{idx + 1:02d}", "R07_UNUSUAL_DEBIT", tid, "ACC000070", "FLAGGED", f"Debit INR {amt:,.2f} vs historical avg ~INR 2,100")

    # Seed 5 extra accounts with low baseline and a big debit spike
    for k in range(5):
        aid = f"ACC{700 + k:06d}"
        for d in range(8):
            _add_txn(aid, (date(2026, 8, 1) + timedelta(days=d * 10)).isoformat(), "10:30:00", "Debit", 1500.0 + d * 100, "UPI", "Swiggy", "Jaipur", "Success")
        spike_amt = 48000.0 + k * 7500.0
        tid = _add_txn(aid, "2026-12-10", "17:40:00", "Debit", spike_amt, "NEFT", "Tanishq Jewellers", "Jaipur", "Success")
        _record(f"R07_EX_{k + 1:02d}", "R07_UNUSUAL_DEBIT", tid, aid, "FLAGGED", f"Debit INR {spike_amt:,.2f} vs ~INR 1,850 historical avg")

    # ------------------------------------------------------------------
    # Controlled Data-Quality Problems (Incidents 01, 02, 03 + more)
    # ------------------------------------------------------------------

    # INCIDENT 01: Same transaction_id appears 3 times (exact duplicate!)
    dup_id_inc01 = "TXN9900001"
    for copy_idx in range(3):
        _add_txn(
            "ACC000090", "2026-12-01", "11:05:12",
            "Debit", 12500.00, "UPI", "Amazon India", "Mumbai", "Success",
            explicit_id=dup_id_inc01,
        )
    _record("INC01_DUP_3X", "INCIDENT_01_DUPLICATE_ID_3X", dup_id_inc01, "ACC000090", "DUPLICATE", "Exact same transaction_id appears 3 times (1 kept, 2 quarantined)")

    # Near-duplicate ID collision (same ID, DIFFERENT amount -> requires manual review!)
    _add_txn("ACC000091", "2026-12-02", "14:20:00", "Debit", 4500.00, "Card", "Swiggy", "Pune", "Success", explicit_id="TXN9900002")
    _add_txn("ACC000091", "2026-12-02", "14:25:00", "Debit", 8900.00, "Card", "Zomato", "Pune", "Success", explicit_id="TXN9900002")
    _record("INC01_CONFLICT", "INCIDENT_01_ID_COLLISION_DIFF_PAYLOAD", "TXN9900002", "ACC000091", "DUPLICATE_CONFLICT", "Same transaction_id with different payload - needs human review")

    # 15 additional exact duplicate rows
    for i in range(15):
        src_row = rows_df.iloc[i * 100]
        _add_txn(
            str(src_row["account_id"]), str(src_row["transaction_date"]), str(src_row["transaction_time"]),
            str(src_row["transaction_type"]), float(src_row["transaction_amount"]),
            str(src_row["transaction_mode"]), str(src_row["merchant_name"]),
            str(src_row["transaction_location"]), str(src_row["transaction_status"]),
            explicit_id=str(src_row["transaction_id"]),
        )

    # INCIDENT 02: Missing / orphan account references (25 records)
    for i in range(25):
        if i < 12:
            acc_ref = ""
            note = "Blank account_id reference"
        else:
            acc_ref = f"ACC999{i:03d}"
            note = f"Non-existent account_id {acc_ref}"
        tid = _add_txn(acc_ref, f"2026-11-{1 + (i % 25):02d}", "12:00:00", "Debit", 2500.0 + i * 100, "UPI", "BigBasket", "Mumbai", "Success")
        if i < 3:
            _record(f"INC02_{i + 1:02d}", "INCIDENT_02_MISSING_ACCOUNT_REF", tid, acc_ref or "MISSING", "INCOMPLETE/INVALID", note)

    # INCIDENT 03: Negative transaction amounts — BOTH valid reversals AND invalid negatives
    for i in range(18):
        merch = REFUND_MERCHANTS[i % len(REFUND_MERCHANTS)]
        amt = -round(float(rng.uniform(250, 6500)), 2)
        tid = _add_txn("ACC000105" if i == 0 else f"ACC{120 + i:06d}", f"2026-12-{1 + (i % 15):02d}", "13:30:00", "Credit", amt, "UPI", merch, "Mumbai", "Success")
        if i < 3:
            _record(f"INC03_REF_{i + 1:02d}", "INCIDENT_03_REFUND_REVERSAL", tid, "ACC000105" if i == 0 else f"ACC{120 + i:06d}", "VALID_REVERSAL", f"Negative amount ({amt}) explicitly labelled refund/reversal: {merch}")

    for i in range(20):
        amt = -round(float(rng.uniform(500, 15000)), 2)
        tid = _add_txn(f"ACC{150 + i:06d}", f"2026-12-{1 + (i % 15):02d}", "14:45:00", "Debit", amt, "Card", "DMart Retail", "Delhi", "Success")
        if i < 3:
            _record(f"INC03_INV_{i + 1:02d}", "INCIDENT_03_INVALID_NEGATIVE", tid, f"ACC{150 + i:06d}", "INVALID", f"Unexplained negative debit ({amt}) on ordinary merchant")

    # Missing transaction values (amount, date, time, location, mode)
    for i in range(15):
        _add_txn(f"ACC{180 + i:06d}", "2026-11-18", "10:10:00", "Debit", np.nan, "UPI", "Swiggy", "Chennai", "Success")
    for i in range(10):
        _add_txn(f"ACC{190 + i:06d}", "", "10:10:00", "Debit", 1900.0, "UPI", "Swiggy", "Chennai", "Success")
    for i in range(10):
        _add_txn(f"ACC{210 + i:06d}", "2026-11-18", "", "Debit", 1900.0, "UPI", "Zomato", "Hyderabad", "Success")
    for i in range(15):
        _add_txn(f"ACC{220 + i:06d}", "2026-11-19", "11:25:00", "Debit", 2400.0, "Card", "Apollo Pharmacy", "", "Success")
    for i in range(10):
        _add_txn(f"ACC{230 + i:06d}", "2026-11-19", "11:25:00", "Debit", 2400.0, "", "Apollo Pharmacy", "Pune", "Success")

    # Incorrect date formats (some parseable/standardizable, some unparseable)
    bad_dates = ["25/11/2026", "2026.11.25", "15-Nov-2026", "32/13/2026", "invalid-date"]
    for i in range(25):
        dt_val = bad_dates[i % len(bad_dates)]
        _add_txn(f"ACC{240 + i:06d}", dt_val, "15:00:00", "Debit", 1750.0, "UPI", "Uber India", "Mumbai", "Success")

    # Invalid transaction types, modes, statuses
    for i in range(12):
        _add_txn(f"ACC{260 + i:06d}", "2026-11-22", "09:40:00", ["Transfer", "Withdraw", "UNKNOWN"][i % 3], 3200.0, "NEFT", "Rent Payment", "Bengaluru", "Success")
    for i in range(10):
        _add_txn(f"ACC{270 + i:06d}", "2026-11-22", "09:45:00", "Debit", 2100.0, ["Cheque", "Crypto", "Cash"][i % 3], "Local Grocery Mart", "Kolkata", "Success")
    for i in range(10):
        _add_txn(f"ACC{280 + i:06d}", "2026-11-22", "09:50:00", "Debit", 2100.0, "UPI", "Local Grocery Mart", "Kolkata", ["Cancelled", "Error", "Reversed?"][i % 3])

    # Inconsistent location formatting (casing, whitespace, unknown city)
    messy_locs = ["  mumbai  ", "BENGALURU", "new delhi", "UnknownCity", "N/A"]
    for i in range(25):
        _add_txn(f"ACC{290 + i:06d}", "2026-11-24", "16:30:00", "Debit", 1450.0, "UPI", "BigBasket", messy_locs[i % len(messy_locs)], "Success")

    extra_df = pd.DataFrame(extra_rows)
    full_df = pd.concat([rows_df, extra_df], ignore_index=True)

    # Shuffle deterministically so anomalies are interleaved realistically (keeping IDs intact)
    perm = rng.permutation(len(full_df))
    full_df = full_df.iloc[perm].reset_index(drop=True)
    return full_df, scenario_rows


def generate_all_datasets(seed: int = RANDOM_SEED, force: bool = True) -> dict[str, Any]:
    """Generate all four raw synthetic datasets plus scenario_reference.csv."""
    PATHS.ensure_dirs()
    raw_files = {
        "branches": PATHS.raw_dir / "branches.csv",
        "customers": PATHS.raw_dir / "customers.csv",
        "accounts": PATHS.raw_dir / "accounts.csv",
        "transactions": PATHS.raw_dir / "transactions.csv",
    }
    scenario_path = PATHS.sample_data_dir / "scenario_reference.csv"

    if not force and all(p.exists() for p in raw_files.values()) and scenario_path.exists():
        logger.info("Raw datasets already exist; skipping generation (force=False).")
        return {
            name: len(pd.read_csv(path)) for name, path in raw_files.items()
        } | {"scenarios": len(pd.read_csv(scenario_path)), "skipped": True}

    logger.info("Generating SYNTHETIC DEMONSTRATION DATA (seed=%s)...", seed)
    rng = np.random.default_rng(seed)

    branches_df = _generate_branches(rng, n_branches=25)
    customers_df = _generate_customers(rng, n_customers=2000)
    accounts_df, acc_scenarios = _generate_accounts(rng, customers_df, branches_df, n_accounts=2500)
    transactions_df, txn_scenarios = _generate_transactions(rng, accounts_df, branches_df, n_base_txns=49300)

    all_scenarios = pd.DataFrame(acc_scenarios + txn_scenarios)
    all_scenarios["data_label"] = DATA_LABEL

    branches_df.to_csv(raw_files["branches"], index=False)
    customers_df.to_csv(raw_files["customers"], index=False)
    accounts_df.to_csv(raw_files["accounts"], index=False)
    transactions_df.to_csv(raw_files["transactions"], index=False)
    all_scenarios.to_csv(scenario_path, index=False)

    summary = {
        "label": DATA_LABEL,
        "seed": seed,
        "branches": len(branches_df),
        "customers": len(customers_df),
        "accounts": len(accounts_df),
        "transactions": len(transactions_df),
        "scenarios": len(all_scenarios),
        "scenario_breakdown": all_scenarios["rule_or_issue"].value_counts().to_dict(),
    }

    print("=" * 68)
    print(DATA_LABEL)
    print("=" * 68)
    print(f"Branches generated     : {summary['branches']:,}")
    print(f"Customers generated    : {summary['customers']:,}")
    print(f"Accounts generated     : {summary['accounts']:,}")
    print(f"Transactions generated : {summary['transactions']:,}")
    print(f"Scenario reference rows: {summary['scenarios']:,}")
    print("-" * 68)
    print("Scenario Breakdown:")
    for rule, count in sorted(summary["scenario_breakdown"].items()):
        print(f"  - {rule:<38}: {count}")
    print("=" * 68)
    logger.info("Dataset generation complete: %s", summary)
    return summary


if __name__ == "__main__":
    generate_all_datasets(force=True)
