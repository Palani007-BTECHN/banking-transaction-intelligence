# Power BI Desktop Setup Guide (5 Minutes)

All star-schema datasets are pre-built and ready inside:
```text
output/power_bi_data/
```

| File | Role | Primary Key |
|------|------|-------------|
| `dim_branches.csv` | Branch Master (25 rows) | `branch_name` |
| `dim_customers.csv` | Customer Master (2,000 rows) | `customer_id` |
| `dim_accounts.csv` | Account Master (2,492 rows) | `account_id` |
| `fact_transactions.csv` | Cleaned Transactions (49,797 rows) | `transaction_id` |
| `fact_suspicious_alerts.csv` | Rule-level Alerts R01–R07 (1,044 rows) | *(many per txn)* |
| `fact_risk_classification.csv` | Unique Flagged Transactions (983 rows) | `transaction_id` |
| `dim_risk_accounts.csv` | Account Risk Summary (783 rows) | `account_id` |
| `agg_threshold_tuning.csv` | Incident 07 Sensitivity Data | `r01_threshold_inr` |

---

## Step 1 — Import into Power BI Desktop
1. Open **Power BI Desktop**.
2. Click **Get Data → Folder** → browse to `output\power_bi_data` (or import each CSV via **Get Data → Text/CSV**).
3. Click **Load**.

## Step 2 — Verify Star-Schema Relationships (**Model View**)
Create/confirm these one-to-many (`1:*`) links:
- `dim_branches[branch_name]` → `dim_accounts[branch_name]`
- `dim_customers[customer_id]` → `dim_accounts[customer_id]`
- `dim_accounts[account_id]` → `fact_transactions[account_id]`
- `fact_transactions[transaction_id]` → `fact_risk_classification[transaction_id]` (`1:0..1`)
- `fact_transactions[transaction_id]` → `fact_suspicious_alerts[transaction_id]` (`1:*`)
- `dim_accounts[account_id]` → `dim_risk_accounts[account_id]` (`1:0..1`)

## Step 3 — Copy-Paste DAX Measures
Right-click `fact_transactions` → **New Measure** and paste each measure:

```dax
Total Transactions = COUNTROWS(fact_transactions)

Total Debit Amount =
CALCULATE(SUM(fact_transactions[transaction_amount]), fact_transactions[transaction_type] = "Debit")

Total Credit Amount =
CALCULATE(SUM(fact_transactions[transaction_amount]), fact_transactions[transaction_type] = "Credit")

Successful Transactions =
CALCULATE(COUNTROWS(fact_transactions), fact_transactions[transaction_status] = "Success")

Failed Transactions =
CALCULATE(COUNTROWS(fact_transactions), fact_transactions[transaction_status] = "Failed")

Failure Rate % =
DIVIDE([Failed Transactions], [Total Transactions], 0)

Suspicious Transactions =
DISTINCTCOUNT(fact_risk_classification[transaction_id])

High-Risk Accounts =
CALCULATE(COUNTROWS(dim_risk_accounts), dim_risk_accounts[risk_category] = "HIGH RISK")
```

## Step 4 — Build the 10 Required Visuals (Mission 05)
1. **KPI Cards:** `Total Transactions`, `Total Debit Amount`, `Total Credit Amount`, `Failed Transactions`, `Suspicious Transactions`, `High-Risk Accounts`.
2. **Line Chart:** Daily trend (`transaction_date` vs `Total Transactions`).
3. **Clustered Column Chart:** Monthly trend (`Month` vs `Total Debit Amount`, `Total Credit Amount`).
4. **Horizontal Bar Chart:** Top 10 active accounts (`account_id` vs `Total Transactions` using Top N filter).
5. **Bar Chart:** Transaction mode (`transaction_mode` vs `Total Transactions`).
6. **Bar Chart:** Detection rules (`detection_rule` vs count of `fact_suspicious_alerts`).
7. **Donut Chart:** Risk category distribution (`risk_category` vs `Suspicious Transactions`).
8. **Bar Chart:** Branch-wise transaction activity (`dim_branches[branch_name]` vs `Total Transactions`).
9. **Slicers (Filters):** `transaction_date` (between), `dim_branches[branch_name]`, `transaction_mode`, `transaction_status`, `fact_risk_classification[risk_category]`.
10. **Table:** Investigation drill-down showing `transaction_id`, `account_id`, `transaction_amount`, `triggered_rules`, `risk_score`, `risk_category`, `reasons`.

> **Reminder:** Add a textbox noting *"SYNTHETIC DEMONSTRATION DATA — Alerts require investigation, NOT confirmed fraud."*
