# Suspicious Activity Detection Rules & Risk Scoring

> **Important Compliance Principle:** A suspicious activity alert is an investigative signal requiring human review — **never confirmed fraud**.

---

## Seven Detection Rules (`src/suspicious_detection.py` & `sql/05_suspicious_detection.sql`)

| Rule ID | Name | Default Threshold | Base Weight | Logic |
|---------|------|-------------------|-------------|-------|
| **R01** | High-Value Transaction | `> ₹1,00,000` | `28` (+7 if ≥ ₹2L, +14 if ≥ ₹3L) | Flags unusually large single transactions. |
| **R02** | Rapid Consecutive Transactions | `>= 3 txns within 10 min` | `22` | Sliding-window scan per account for rapid bursts. |
| **R03** | High Daily Transaction Frequency | `> 10 txns / day` | `24` | Groups by `(account_id, transaction_date)`; catches Incident 04 (25 txns/day). |
| **R04** | Distant Geographical Locations | `>= 500 km in <= 120 min` | `34` | Uses WGS-84 Haversine distance across consecutive mapped city pairs. Missing/unmapped cities are marked **not evaluable** — distances are never invented. |
| **R05** | Repeated Failed Then Successful | `>= 3 Failed within 24h → Success` | `30` | Flags successful transactions immediately following repeated failures (credential/PIN guessing or retry attack indicator). |
| **R06** | Inactive or Blocked Account | `Inactive` / `Blocked` | `45` (+20 if Blocked) | Joins against Account Master; Blocked activity escalates straight to `HIGH RISK`. |
| **R07** | Unusually High Debit Activity | `z >= 3.0`, `>= 3x avg`, `>= ₹15,000`, `n >= 5` | `28` (+10 if ≥10x) | Leave-one-out account-specific historical baseline to avoid self-masking spikes. |

---

## Risk Scoring & Band Classification (`src/risk_scoring.py`)

When multiple rules flag the same transaction:
- All individual rule reasons are **preserved** in `suspicious_activity_report.csv` and concatenated in `risk_classification_report.csv`.
- Consolidated **transaction-level score** = sum of unique rule scores + multi-rule confluence bonus (`+6` per extra rule), capped at `100`.
- Transactions are **never double-counted** in KPI totals.

| Risk Band | Score Range | Action Guidance |
|-----------|-------------|-----------------|
| **LOW RISK** | `1 – 30` | Log for routine analyst review / pattern tracking |
| **MEDIUM RISK** | `31 – 60` | Escalate for secondary account-history verification |
| **HIGH RISK** | `61 – 100` | Priority investigation (hold/contact customer if corroborated) |

---

## Actual Pipeline Run Results (Seed = 42, 49,797 Valid Transactions)

- **R01:** `45` alerts
- **R02:** `40` alerts
- **R03:** `111` alerts (includes Incident 04 `ACC000030` with 25 txns on `2026-11-15`)
- **R04:** `63` alerts (`25` records marked *not evaluable* due to missing/unmapped locations)
- **R05:** `12` alerts
- **R06:** `70` alerts
- **R07:** `703` alerts
- **Total Rule Alert Rows:** `1,044`
- **Unique Flagged Transactions:** `983` (`1.97%` of valid volume)
- **Transaction Bands:** `LOW RISK: 748` | `MEDIUM RISK: 158` | `HIGH RISK: 77`
- **Account Bands:** `LOW RISK: 595` | `MEDIUM RISK: 144` | `HIGH RISK: 44`

---

## False-Positive Tuning (Incident 07)

All thresholds are configurable via `.env` (`HIGH_VALUE_THRESHOLD_INR`, `RAPID_TXN_WINDOW_MINUTES`, `HIGH_DAILY_TXN_THRESHOLD`, `DISTANT_LOCATION_KM_THRESHOLD`, `HIGH_DEBIT_ZSCORE_THRESHOLD`).  
See `reports/threshold_tuning_report.csv` and the **Threshold Tuning** tab inside Page 3 of the Streamlit dashboard.
