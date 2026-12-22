# Team Responsibilities – Four-Member Hackathon Allocation

All four members collaborate inside **one shared repository**, **one shared dataset**, **one database schema**, and **consistent column/interface contracts**.

---

## Member 1 – Python Data Engineering
**Scope:** Synthetic dataset creation, ingestion, cleaning, validation, ETL checkpointing, and data-quality reporting.

| File | Responsibility |
|------|----------------|
| `src/generate_data.py` | Generate 25 branches, 2,000 customers, 2,500 accounts, ~50,000 transactions + `scenario_reference.csv`. |
| `src/data_loader.py` | Load raw/processed CSVs and profile missing values, types, and duplicates. |
| `src/data_cleaning.py` | Standardize dates/times/locations, distinguish explicit reversals vs invalid negatives, detect exact vs conflicting duplicates. |
| `src/data_validation.py` | Classify records into `VALID` / `INVALID` / `INCOMPLETE` / `DUPLICATE`, build quality report, and reconcile counts. |
| `src/etl_pipeline.py` | Orchestrate end-to-end ETL with checkpoint/restart recovery (Incident 05). |

**Deliverables:** `data/raw/*.csv`, `data/processed/*.csv`, `data/rejected/*.csv`, `reports/data_quality_report.csv`, `reports/processing_summary.csv`.

---

## Member 2 – Database & SQL Analytics
**Scope:** MySQL 8+ relational design, constraints, indexes, idempotent batch loading, and all 15 SQL investigation queries.

| File | Responsibility |
|------|----------------|
| `src/database.py` | SQLAlchemy MySQL 8+ engine, env-based credentials, batch upsert-ignore, FK enforcement, offline SQLite mirror. |
| `sql/01_create_database.sql` | Create `Banking_Transaction_System` database. |
| `sql/02_create_tables.sql` | Create `Branches`, `Customers`, `Accounts`, `Transactions`, `Rejected_Transactions`. |
| `sql/03_constraints_indexes.sql` | Add domain CHECK constraints and analytical indexes. |
| `sql/04_investigation_queries.sql` | All 15 investigation queries (JOIN, GROUP BY, CASE, CTEs, Window Functions). |
| `sql/05_suspicious_detection.sql` | SQL implementations of rules R01–R07. |
| `sql/06_validation_queries.sql` | Row count, orphan FK, duplicate, and reconciliation checks. |

**Deliverables:** Verified database schema + `reports/sql_investigation_results/q01–q15.csv`.

---

## Member 3 – Suspicious Activity & Risk Engine
**Scope:** R01–R07 anomaly detection rules, historical baseline modelling, risk scoring, and analytical reporting.

| File | Responsibility |
|------|----------------|
| `src/suspicious_detection.py` | Implement independently testable R01–R07 rules + Haversine geo-distance calculation. |
| `src/risk_scoring.py` | Transparent 1–100 scoring, Low/Medium/High bands, multi-rule consolidation, Incident 07 threshold tuning. |
| `src/transaction_analysis.py` | Run 15 SQL queries against active engine and compute dynamic KPI metrics. |
| `src/report_generator.py` | Produce suspicious activity, risk classification, account summary, tuning, and reconciliation CSVs. |

**Deliverables:** `reports/suspicious_activity_report.csv`, `reports/risk_classification_report.csv`, `reports/account_risk_summary.csv`, `reports/threshold_tuning_report.csv`.

---

## Member 4 – Dashboard, Integration & Documentation
**Scope:** Interactive Streamlit/Plotly UI, filters, exports, automated integration testing, documentation, screenshots, and final ZIP.

| File | Responsibility |
|------|----------------|
| `app.py` | Multi-page Streamlit entry point with sidebar navigation and global filters. |
| `dashboard/data_utils.py` | Shared data loader (MySQL / offline CSV), Plotly theme, INR formatter, filtering, CSV export. |
| `dashboard/overview.py` | Page 1 – Executive Overview. |
| `dashboard/transaction_analysis.py` | Page 2 – Transaction Analytics. |
| `dashboard/risk_monitoring.py` | Page 3 – Suspicious Activity Monitoring + Threshold Tuning. |
| `dashboard/branch_analysis.py` | Page 4 – Branch & Location Analytics. |
| `tests/` | Complete offline + DB + incident Pytest suite. |
| `docs/`, `README.md`, `screenshots/` | User guide, Q&A, architecture, screenshots, and verified ZIP package. |

---

## Shared Integration Contract
- **Primary keys:** `branch_id`, `customer_id`, `account_id`, `transaction_id`
- **Canonical column names:** exact match across CSVs, SQL tables, Python modules, and dashboard
- **Single CLI runner:** `python main.py all`
- **Single Dashboard runner:** `streamlit run app.py`
