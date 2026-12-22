# Step-by-Step Execution Guide (Windows Beginner Friendly)

This guide assumes you are using **Windows** with **VS Code / Antigravity**.

---

## 1. Prerequisites
- **Python 3.11+** (or use `uv` which automatically manages Python)
- **MySQL 8.0+ & MySQL Workbench** *(optional — the system also runs cleanly in Offline Demo Mode without MySQL credentials)*
- **Git** *(optional, for team collaboration)*

---

## 2. Extract & Open the Project
1. Extract `Banking_Transaction_Intelligence.zip` to a folder (e.g., `C:\Projects\banking-transaction-intelligence`).
2. Open that folder in **VS Code** or **Antigravity**.
3. Open a PowerShell terminal inside the project folder.

---

## 3. Create Virtual Environment & Install Packages

### Option A — Standard Python
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Option B — Using `uv` (faster)
```powershell
uv venv .venv --python 3.12
.venv\Scripts\Activate.ps1
uv pip install -r requirements.txt
```

---

## 4. Run in Offline Demo Mode (Fastest — Zero Setup)
No database password needed! All 4 datasets are already included in `data/raw/`, and you can regenerate them anytime:

```powershell
# Run the complete pipeline end-to-end
python main.py all
```

Or run each stage individually:
```powershell
python main.py generate   # Regenerate synthetic datasets
python main.py etl        # Clean, validate, load DB & generate quality reports
python main.py detect     # Run R01-R07 rules & risk scoring
python main.py reports    # Run 15 SQL queries & reconciliation
```

---

## 5. Configure MySQL 8+ (Optional Live Database Mode)

1. Install **MySQL Server 8.0** and **MySQL Workbench** from https://dev.mysql.com/downloads/installer/.
2. During setup, note your `root` password and confirm port `3306`.
3. Create the database, tables, constraints, and indexes by running these scripts **in order** inside MySQL Workbench (or CLI):
   ```powershell
   mysql -u root -p < sql/01_create_database.sql
   mysql -u root -p < sql/02_create_tables.sql
   mysql -u root -p < sql/03_constraints_indexes.sql
   ```
4. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
5. Edit `.env` and fill in your real MySQL password (never commit `.env` to Git!):
   ```env
   DB_MODE=mysql
   MYSQL_HOST=localhost
   MYSQL_PORT=3306
   MYSQL_USER=root
   MYSQL_PASSWORD=YOUR_REAL_PASSWORD
   MYSQL_DATABASE=Banking_Transaction_System
   ```
6. Load the cleaned datasets and run the 15 SQL queries against MySQL:
   ```powershell
   python main.py etl
   python main.py reports
   ```
7. Run verification queries:
   ```powershell
   mysql -u root -p < sql/06_validation_queries.sql
   ```

---

## 6. Launch the Interactive Streamlit Dashboard
```powershell
streamlit run app.py
```
Your browser will open automatically at `http://localhost:8501`.

Pages available:
- **Executive Overview**
- **Transaction Analytics**
- **Suspicious Activity Monitoring** (includes Threshold Tuning tab)
- **Branch Analytics**

---

## 7. Run Automated Tests
```powershell
pytest -v
```
- Offline tests run automatically and verify datasets, cleaning, validation, R01–R07, risk scoring, all 7 incidents, offline SQLite DB, 15 SQL queries, and dashboard loading.
- `test_mysql_live_connection_if_configured` runs automatically if `.env` contains valid MySQL credentials; otherwise it is cleanly skipped.

---

## 8. Troubleshooting

| Issue | Fix |
|-------|-----|
| `python` points to Python 3.8 or older | Activate `.venv` or use `uv venv --python 3.12` |
| `ExecutionPolicy` blocks `Activate.ps1` | Run `.venv\Scripts\python.exe main.py all` directly, or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `Access denied for user 'root'@'localhost'` | Check `MYSQL_PASSWORD` inside `.env`, or set `DB_MODE=offline` |
| Streamlit shows "Could not load processed datasets" | Run `python main.py all` first |
| Port `8501` already in use | Run `streamlit run app.py --server.port 8502` |
