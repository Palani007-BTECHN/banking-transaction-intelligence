# Hackathon Investigation Questions & Answers (All 10 Questions)

Simple, presentation-ready answers backed by actual code and SQL from this project.

---

### 1. How to identify duplicate transactions without deleting legitimate transactions?
Compare **both** the `transaction_id` and the full transaction payload (account, date, time, amount, mode, merchant, status).
- **Exact duplicate:** Same `transaction_id` AND identical payload → keep the first copy, quarantine extras in `data/rejected/duplicate_transactions.csv`.
- **ID collision conflict:** Same `transaction_id` but *different* amount/timestamp/merchant → never auto-delete! Quarantine as `ID_COLLISION_CONFLICT` for human review.

```sql
SELECT transaction_id, COUNT(*) AS cnt,
       COUNT(DISTINCT CONCAT(account_id, '|', transaction_amount, '|', transaction_date, '|', transaction_time)) AS distinct_payloads
FROM raw_transactions
GROUP BY transaction_id
HAVING COUNT(*) > 1;
```

---

### 2. How to distinguish refunds and reversals from invalid negative transactions?
Never assume every negative amount is valid — and never silently drop every negative amount. Check for **explicit reversal metadata** (e.g., `REFUND`, `REVERSAL`, `Chargeback`, `Auto Reversal`) and a matching credit/original context.
- Explicit refund/reversal → retained in `cleaned_transactions.csv` with `is_valid_reversal = True`.
- Unexplained negative debit → quarantined in `data/rejected/invalid_transactions.csv` with reason `INVALID_NEGATIVE_AMOUNT`.

```python
is_valid_reversal = (amount < 0) and any(k in merchant_name.lower() for k in ("refund", "reversal", "chargeback"))
```

---

### 3. How can SQL window functions identify multiple transactions within a short time interval?
Use `LAG()` partitioned by `account_id` and ordered chronologically to measure the exact minute gap between consecutive transactions (implemented in **R02** in `sql/05_suspicious_detection.sql`).

```sql
WITH seq AS (
  SELECT transaction_id, account_id,
         TIMESTAMP(transaction_date, transaction_time) AS txn_ts,
         LAG(TIMESTAMP(transaction_date, transaction_time))
           OVER (PARTITION BY account_id ORDER BY transaction_date, transaction_time) AS prev_ts
  FROM Transactions
)
SELECT * FROM seq
WHERE TIMESTAMPDIFF(MINUTE, prev_ts, txn_ts) BETWEEN 0 AND 10;
```

---

### 4. How to calculate the average transaction amount for each account?
Use `GROUP BY account_id` with `AVG(transaction_amount)` (and exclude reversals or use `ABS()` depending on whether you want net vs gross volume).

```sql
SELECT account_id,
       COUNT(*) AS txn_count,
       ROUND(AVG(ABS(transaction_amount)), 2) AS avg_amount_inr
FROM Transactions
WHERE transaction_status = 'Success'
GROUP BY account_id
ORDER BY avg_amount_inr DESC;
```

---

### 5. How can historical transaction patterns identify unusual behaviour?
Each account has its own normal baseline (average debit amount, standard deviation, typical daily frequency, home city). Comparing new activity against the account's **own** baseline catches spikes that global thresholds miss — for example, `ACC000070` normally spends ~₹2,100/txn, so a ₹38,500 debit is **18x above normal** even though it's below the global ₹1,00,000 rule! Our **R07** uses a leave-one-out mean and z-score (`>= 3.0`).

---

### 6. How to identify repeated failed transactions followed by successful transactions?
Sort each account's transactions chronologically and count `Failed` records within a rolling lookback window (e.g., 24 hours) before any `Success` transaction (implemented in **R05**).

```sql
WITH s AS (
  SELECT transaction_id, account_id, transaction_status,
         TIMESTAMP(transaction_date, transaction_time) AS ts,
         SUM(CASE WHEN transaction_status = 'Failed' THEN 1 ELSE 0 END) OVER (
           PARTITION BY account_id ORDER BY TIMESTAMP(transaction_date, transaction_time)
           RANGE BETWEEN INTERVAL 24 HOUR PRECEDING AND CURRENT ROW
         ) AS fails_last_24h
  FROM Transactions
)
SELECT * FROM s WHERE transaction_status = 'Success' AND fails_last_24h >= 3;
```

---

### 7. How to prevent transactions from inactive accounts being treated as normal?
Always join transactions against the authoritative **Account Master** table (`account_status`), enforce preventive blocks at the core banking authorization layer, and run **R06** automatically in monitoring so any transaction hitting an `Inactive` or `Blocked` account is immediately scored high priority (`Blocked` escalates directly to `HIGH RISK`).

---

### 8. What is the difference between a suspicious activity alert and confirmed fraud?
- **Suspicious Activity Alert:** An automated statistical or rule-based indicator that a transaction looks *unusual* (e.g., travelling customer, legitimate jewellery purchase, salary bonus). It requires **human review**.
- **Confirmed Fraud:** Established *only* after investigation (customer verification, merchant confirmation, device/IP logs, dispute record). Treating every alert as fraud damages customer trust and creates false blocks.

---

### 9. How to modify an ETL pipeline to handle millions of records?
1. **Chunked/Streaming reads** (`pd.read_csv(..., chunksize=100_000)`) or **PySpark / Polars / DuckDB** instead of loading the entire file into RAM.
2. **Partitioned storage** (Parquet partitioned by `year/month`).
3. **Checkpoint-based batch loading** with atomic writes and idempotent `INSERT IGNORE` / `MERGE` upserts (demonstrated in `src/etl_pipeline.py`).
4. **Database optimization:** disable secondary index updates during massive bulk loads, use `LOAD DATA INFILE` in MySQL, and partition `Transactions` by month.
5. **Orchestration:** Airflow/Prefect with retries, dead-letter queues, and data-quality gates.

---

### 10. How to validate the accuracy of the final transaction monitoring report?
Run multi-layer reconciliation:
1. **Row balance check:** `Raw Input = Valid + Duplicate + Incomplete + Invalid` (`49,947 = 49,797 + 18 + 57 + 75`).
2. **Database vs CSV/Dashboard match:** Verify exact row counts and status sums match (`reconciliation_report.csv`).
3. **Golden test scenarios:** Verify known synthetic records in `scenario_reference.csv` trigger their expected rule (automated via `tests/test_detection.py` and `tests/test_incidents.py`).
4. **Unique alert integrity:** Confirm multi-rule hits preserve all reasons without double-counting transactions.
5. **Precision sampling:** Manually audit a sample of flagged alerts and tune thresholds (`threshold_tuning_report.csv`) to keep false positives manageable.
