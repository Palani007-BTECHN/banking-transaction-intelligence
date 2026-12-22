# Project Documentation – Banking Transaction Intelligence System

**Hackathon:** Model Hackathon – Day 02 (22.12.2026)  
**Domain:** Banking | Data Engineering | Transaction Analytics  
**Data Classification:** SYNTHETIC DEMONSTRATION DATA – NO REAL PERSONAL OR BANKING INFORMATION

---

## 1. Executive Summary
Private banking operations detected rising unusual patterns: oversized transactions, burst activity, failed-then-successful sequences, activity on inactive/blocked accounts, inconsistent branch records, and count mismatches between database and reports.

The **Banking Transaction Intelligence System** implements the complete operational workflow:

```mermaid
flowchart LR
    A["Generate / Receive Raw CSVs"] --> B["Extract & Profile"]
    B --> C["Clean & Standardize"]
    C --> D["Validate & Quarantine"]
    D --> E["MySQL 8+ / SQLite Mirror"]
    E --> F["15 SQL Investigations"]
    E --> G["R01-R07 Detection Engine"]
    G --> H["Risk Scoring (1-100)"]
    F --> I["Reports & Reconciliation"]
    H --> I
    I --> J["Streamlit + Plotly Dashboard"]
```

---

## 2. Live Incident Challenges (All 7 Implemented & Tested)

| Incident | Scenario | Implementation | Verification Test |
|----------|----------|----------------|-------------------|
| **Incident 01** | Same `transaction_id` appears 3 times (`TXN9900001`) + payload collision (`TXN9900002`) | `detect_duplicate_transactions()` separates `EXACT_DUPLICATE` from `ID_COLLISION_CONFLICT`; PK blocks DB duplicates. | `test_incident_01_duplicate_id_three_times` |
| **Incident 02** | Missing or orphan `account_id` reference | Preserved and quarantined into `incomplete_transactions.csv` / `invalid_transactions.csv` with explicit reasons; never deleted. | `test_incident_02_missing_account_reference_quarantined` |
| **Incident 03** | Negative transaction amount | Explicit refunds/reversals retained with `is_valid_reversal=True`; unexplained negatives quarantined as `INVALID_NEGATIVE_AMOUNT`. | `test_incident_03_negative_amount_distinction` |
| **Incident 04** | Account normally does 2 txns/day, suddenly does 25 (`ACC000030`) | `R03` flags all 25 transactions on `2026-11-15` with clear deviation reason. | `test_incident_04_sudden_25_txn_spike_detected` |
| **Incident 05** | ETL pipeline fails mid-run | `run_batch_etl_with_checkpoint()` writes atomic JSON checkpoints and restarts cleanly without duplicate loads. | `test_incident_05_etl_checkpoint_crash_and_resume` |
| **Incident 06** | DB has 25,000 successful txns, dashboard shows 23,800 | `reconcile_counts()` identifies gaps, attributes known causes, and surfaces any unexplained variance. | `test_incident_06_count_mismatch_reconciliation` |
| **Incident 07** | Too many normal txns flagged high risk | `evaluate_threshold_tuning()` sweeps R01 thresholds (`₹25k`–`₹250k`) to guide false-positive reduction; shown in Dashboard Page 3. | `test_incident_07_threshold_tuning_reduces_false_positives` |

---

## 3. Data Pack & Actual Processing Results

| Dataset | Raw Rows | Valid Rows | Invalid | Incomplete | Duplicate | Success % |
|---------|----------|------------|---------|------------|-----------|-----------|
| `branches.csv` | 25 | 25 | 0 | 0 | 0 | 100.00% |
| `customers.csv` | 2,000 | 2,000 | 0 | 0 | 0 | 100.00% |
| `accounts.csv` | 2,500 | 2,492 | 8 | 0 | 0 | 99.68% |
| `transactions.csv` | 49,947 | 49,797 | 75 | 57 | 18 | 99.70% |

All 96 deliberate scenario & data-quality markers are indexed in `data/sample_data/scenario_reference.csv`.

---

## 4. Analytical Capabilities
- **15 SQL Investigation Queries** (`sql/04_investigation_queries.sql`) exported to `reports/sql_investigation_results/`.
- **7 Detection Rules (R01–R07)** in both Python (`src/suspicious_detection.py`) and SQL (`sql/05_suspicious_detection.sql`).
- **Transparent Risk Scoring** (`1–30` Low, `31–60` Medium, `61–100` High) consolidating multiple rules without double-counting.
- **Interactive 4-Page Streamlit Dashboard** (`app.py`) with date/branch/mode/status/risk filters and CSV downloads.

---

## 5. Known Limitations & Notes
- **Synthetic Data:** Generated deterministically (`seed=42`); contains zero real personal or banking data.
- **MySQL Live Connection:** SQL scripts and SQLAlchemy MySQL loading are fully implemented, and MySQL 8.0 is installed locally, but automated execution used the **offline SQLite mirror** because local MySQL credentials were not provided in `.env`. Run `sql/01–03` and set `.env` to switch seamlessly to live MySQL.
- **Streamlit UI vs Power BI:** The hackathon PDF mentions Power BI or Excel; this project delivers an interactive **Streamlit + Plotly** web application plus clean CSV exports ready for direct Power BI/Excel import if desired.
