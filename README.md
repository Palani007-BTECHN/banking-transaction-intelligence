# Banking Transaction Intelligence System

**Model Hackathon – Day 02 | Build a Transaction Monitoring and Suspicious Activity Investigation System**

> **Notice:** All datasets included in this project are **SYNTHETIC DEMONSTRATION DATA** with no real personal or banking information.  
> **Compliance Principle:** Every suspicious activity alert is an indicator requiring human investigation — **never confirmed fraud**.

---

## Project Objectives
1. Automatically generate four realistic, interconnected Indian banking datasets (25 branches, 2,000 customers, 2,500 accounts, ~50,000 transactions).
2. Process, standardize, validate, and quarantine bad records through a checkpointed Python ETL pipeline.
3. Design a relational MySQL 8+ schema (`Banking_Transaction_System`) with PKs, FKs, CHECK constraints, and analytical indexes — plus a zero-setup offline SQLite mirror.
4. Execute **all 15 SQL investigation queries** using `JOIN`, `GROUP BY`, `CASE`, CTEs, and Window Functions.
5. Run **all 7 suspicious activity detection rules (R01–R07)** with transparent account-level risk scoring (`LOW`, `MEDIUM`, `HIGH`).
6. Visualize everything in an interactive **4-page Streamlit + Plotly dashboard** with filters and CSV exports.
7. Demonstrate and test **all 7 live incident challenges** and answer **all 10 investigation questions**.

---

## Technology Stack
- **Backend & Data Engineering:** Python 3.11+, Pandas, NumPy, SQLAlchemy, PyMySQL, python-dotenv
- **Database:** MySQL 8+ (plus automatic offline SQLite demonstration mirror)
- **Frontend & Visualization:** Streamlit, Plotly, Matplotlib
- **Testing:** Pytest
- **Version Control:** Git & GitHub

---

## Folder Structure
```text
banking-transaction-intelligence/
├── app.py                          # Streamlit dashboard entry point
├── main.py                         # Central CLI (generate | etl | detect | reports | all)
├── pytest.ini                      # Pytest configuration
├── requirements.txt                # Stable Python dependencies
├── .env.example                    # Environment variable template (no real secrets)
├── .gitignore                      # Git ignore rules
├── config/
│   └── settings.py                 # Paths, thresholds, risk weights, Indian city coords
├── data/
│   ├── raw/                        # Original synthetic CSVs (kept unchanged)
│   ├── processed/                  # Cleaned CSVs + offline SQLite demo mirror
│   ├── rejected/                   # Quarantined duplicate/incomplete/invalid records
│   ├── checkpoints/                # ETL checkpoint JSON (Incident 05)
│   └── sample_data/
│       └── scenario_reference.csv  # Index of injected rule & incident scenarios
├── src/                            # Modular Python source code (Members 1–3)
├── sql/                            # 6 ordered MySQL 8+ scripts (DDL, constraints, 15 queries, R01–R07)
├── dashboard/                      # 4-page Streamlit UI modules (Member 4)
├── reports/
│   ├── data_quality_report.csv
│   ├── processing_summary.csv
│   ├── suspicious_activity_report.csv
│   ├── risk_classification_report.csv
│   ├── account_risk_summary.csv
│   ├── threshold_tuning_report.csv
│   ├── reconciliation_report.csv
│   └── sql_investigation_results/  # q01–q15 CSV outputs + execution summary
├── tests/                          # Automated Pytest suite (34 offline tests + 1 MySQL check)
├── docs/                           # Complete documentation & Q&A
├── screenshots/                    # Visual analytics previews generated from project data
└── output/
    ├── exports/
    └── Banking_Transaction_Intelligence.zip
```

---

## Quick Start (Windows)

```powershell
# 1. Activate virtual environment (or create one with Python 3.11+ / uv)
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Run the complete end-to-end pipeline
python main.py all

# 3. Launch the interactive dashboard
streamlit run app.py

# 4. Run automated tests
pytest -v
```

See [docs/execution_guide.md](docs/execution_guide.md) for full beginner instructions including **MySQL 8+ configuration**.

---

## Dataset Generation Summary (Seed = 42)
- `branches.csv` — **25** Indian bank branches
- `customers.csv` — **2,000** synthetic customers
- `accounts.csv` — **2,500** accounts (`2,492` valid, `8` orphan/missing customer refs quarantined)
- `transactions.csv` — **49,947** raw transactions (`49,797` valid, `75` invalid, `57` incomplete, `18` duplicate quarantined)
- `scenario_reference.csv` — **96** documented demonstration scenarios covering R01–R07 & Incidents 01–04

---

## Suspicious Activity Detection Rules (R01–R07)
| Rule | Condition | Alerts (Current Run) |
|------|-----------|----------------------|
| **R01** | Amount > ₹1,00,000 | 45 |
| **R02** | ≥ 3 transactions within 10 minutes | 40 |
| **R03** | > 10 transactions in 1 day | 111 |
| **R04** | ≥ 500 km distant cities in ≤ 120 minutes (Haversine) | 63 *(25 not evaluable)* |
| **R05** | ≥ 3 Failed followed by Success within 24 hours | 12 |
| **R06** | Transaction on Inactive or Blocked account | 70 |
| **R07** | Debit ≥ 3× account avg, z-score ≥ 3.0, ≥ ₹15,000 | 703 |

Consolidated into **983 unique flagged transactions** (`LOW RISK: 748`, `MEDIUM RISK: 158`, `HIGH RISK: 77`) across **783 accounts** (`HIGH RISK: 44`).

---

## Team Responsibilities & GitHub Collaboration Workflow
Four-member split (see [docs/team_responsibilities.md](docs/team_responsibilities.md)):
1. **Member 1 – Data Engineering:** `src/generate_data.py`, `data_loader.py`, `data_cleaning.py`, `data_validation.py`, `etl_pipeline.py`
2. **Member 2 – Database & SQL:** `src/database.py`, `sql/`
3. **Member 3 – Detection & Risk:** `src/suspicious_detection.py`, `risk_scoring.py`, `transaction_analysis.py`, `report_generator.py`
4. **Member 4 – Dashboard & Docs:** `app.py`, `dashboard/`, `tests/`, `docs/`

### Working Together on One GitHub Repository
```bash
# Main branch stays protected & runnable at all times
git checkout -b member1/data-pipeline      # Member 1
git checkout -b member2/mysql-sql          # Member 2
git checkout -b member3/detection-risk     # Member 3
git checkout -b member4/dashboard-docs     # Member 4

# Commit small changes, push, and open a Pull Request to main
git add .
git commit -m "feat(detection): add R04 Haversine distance rule"
git push -u origin member3/detection-risk
```
Every PR should pass `pytest -v` before merging to `main`.

---

## Documentation Index
- [Project Documentation](docs/project_documentation.md)
- [Execution Guide (Windows + MySQL)](docs/execution_guide.md)
- [Database Design & ERD](docs/database_design.md)
- [Detection Rules & Risk Scoring](docs/detection_rules.md)
- [Team Responsibilities](docs/team_responsibilities.md)
- [10 Investigation Questions & Answers](docs/hackathon_questions_answers.md)
- [Project Completion Report](docs/PROJECT_COMPLETION_REPORT.md)
