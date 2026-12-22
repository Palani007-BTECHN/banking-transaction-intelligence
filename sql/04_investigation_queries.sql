-- ============================================================
-- 04_investigation_queries.sql
-- Mission 03: All 15 Banking Transaction Investigation Queries
-- Uses JOIN, GROUP BY, ORDER BY, CASE, CTEs, and Window Functions
-- Compatible with MySQL 8+
-- ============================================================

USE Banking_Transaction_System;

-- Q01: Total transactions performed by each account
SELECT
    a.account_id,
    a.customer_id,
    a.branch_name,
    a.account_status,
    COUNT(t.transaction_id) AS total_transactions,
    ROUND(COALESCE(SUM(CASE WHEN t.transaction_type = 'Debit'  THEN t.transaction_amount ELSE 0 END), 0), 2) AS total_debit,
    ROUND(COALESCE(SUM(CASE WHEN t.transaction_type = 'Credit' THEN t.transaction_amount ELSE 0 END), 0), 2) AS total_credit
FROM Accounts a
LEFT JOIN Transactions t ON a.account_id = t.account_id
GROUP BY a.account_id, a.customer_id, a.branch_name, a.account_status
ORDER BY total_transactions DESC, a.account_id;

-- Q02: Top 10 accounts based on transaction count
SELECT
    a.account_id,
    c.customer_name,
    a.branch_name,
    a.account_type,
    COUNT(t.transaction_id) AS transaction_count,
    ROUND(SUM(ABS(t.transaction_amount)), 2) AS total_volume_inr,
    DENSE_RANK() OVER (ORDER BY COUNT(t.transaction_id) DESC) AS activity_rank
FROM Accounts a
JOIN Customers c ON a.customer_id = c.customer_id
JOIN Transactions t ON a.account_id = t.account_id
GROUP BY a.account_id, c.customer_name, a.branch_name, a.account_type
ORDER BY transaction_count DESC
LIMIT 10;

-- Q03: Total debit amount for each customer
SELECT
    c.customer_id,
    c.customer_name,
    c.city,
    COUNT(t.transaction_id) AS debit_count,
    ROUND(SUM(t.transaction_amount), 2) AS total_debit_inr
FROM Customers c
JOIN Accounts a ON c.customer_id = a.customer_id
JOIN Transactions t ON a.account_id = t.account_id
WHERE t.transaction_type = 'Debit'
GROUP BY c.customer_id, c.customer_name, c.city
ORDER BY total_debit_inr DESC;

-- Q04: Total credit amount for each customer
SELECT
    c.customer_id,
    c.customer_name,
    c.city,
    COUNT(t.transaction_id) AS credit_count,
    ROUND(SUM(t.transaction_amount), 2) AS total_credit_inr
FROM Customers c
JOIN Accounts a ON c.customer_id = a.customer_id
JOIN Transactions t ON a.account_id = t.account_id
WHERE t.transaction_type = 'Credit'
GROUP BY c.customer_id, c.customer_name, c.city
ORDER BY total_credit_inr DESC;

-- Q05: Transaction activity based on payment mode
SELECT
    transaction_mode,
    COUNT(*) AS total_transactions,
    SUM(CASE WHEN transaction_status = 'Success' THEN 1 ELSE 0 END) AS successful_txns,
    SUM(CASE WHEN transaction_status = 'Failed'  THEN 1 ELSE 0 END) AS failed_txns,
    SUM(CASE WHEN transaction_status = 'Pending' THEN 1 ELSE 0 END) AS pending_txns,
    ROUND(SUM(ABS(transaction_amount)), 2) AS total_volume_inr,
    ROUND(AVG(ABS(transaction_amount)), 2) AS avg_amount_inr,
    ROUND(SUM(CASE WHEN transaction_status = 'Failed' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS failure_rate_pct
FROM Transactions
GROUP BY transaction_mode
ORDER BY total_transactions DESC;

-- Q06: Branch-wise transaction activity
SELECT
    b.branch_id,
    b.branch_name,
    b.city,
    b.state,
    COUNT(DISTINCT a.account_id) AS active_account_count,
    COUNT(t.transaction_id) AS total_transactions,
    ROUND(COALESCE(SUM(CASE WHEN t.transaction_type = 'Debit'  THEN t.transaction_amount ELSE 0 END), 0), 2) AS total_debit_inr,
    ROUND(COALESCE(SUM(CASE WHEN t.transaction_type = 'Credit' THEN t.transaction_amount ELSE 0 END), 0), 2) AS total_credit_inr,
    SUM(CASE WHEN t.transaction_status = 'Failed' THEN 1 ELSE 0 END) AS failed_txns
FROM Branches b
LEFT JOIN Accounts a ON b.branch_name = a.branch_name
LEFT JOIN Transactions t ON a.account_id = t.account_id
GROUP BY b.branch_id, b.branch_name, b.city, b.state
ORDER BY total_transactions DESC;

-- Q07: Failed transactions by account
SELECT
    a.account_id,
    c.customer_name,
    a.branch_name,
    COUNT(t.transaction_id) AS failed_count,
    ROUND(SUM(ABS(t.transaction_amount)), 2) AS failed_amount_inr,
    MIN(t.transaction_date) AS first_failed_date,
    MAX(t.transaction_date) AS latest_failed_date
FROM Accounts a
JOIN Customers c ON a.customer_id = c.customer_id
JOIN Transactions t ON a.account_id = t.account_id
WHERE t.transaction_status = 'Failed'
GROUP BY a.account_id, c.customer_name, a.branch_name
ORDER BY failed_count DESC, failed_amount_inr DESC;

-- Q08: Accounts with unusually high daily debit amounts
WITH daily_debits AS (
    SELECT
        account_id,
        transaction_date,
        COUNT(*) AS debit_txn_count,
        ROUND(SUM(transaction_amount), 2) AS daily_debit_total
    FROM Transactions
    WHERE transaction_type = 'Debit' AND transaction_amount > 0
    GROUP BY account_id, transaction_date
),
account_stats AS (
    SELECT
        account_id,
        AVG(daily_debit_total) AS avg_daily_debit,
        STDDEV_POP(daily_debit_total) AS std_daily_debit
    FROM daily_debits
    GROUP BY account_id
)
SELECT
    d.account_id,
    d.transaction_date,
    d.debit_txn_count,
    d.daily_debit_total,
    ROUND(s.avg_daily_debit, 2) AS avg_daily_debit,
    ROUND((d.daily_debit_total - s.avg_daily_debit) / NULLIF(s.std_daily_debit, 0), 2) AS z_score
FROM daily_debits d
JOIN account_stats s ON d.account_id = s.account_id
WHERE d.daily_debit_total > 100000
   OR (s.std_daily_debit > 0 AND (d.daily_debit_total - s.avg_daily_debit) / s.std_daily_debit > 3.0)
ORDER BY d.daily_debit_total DESC;

-- Q09: Accounts without any transactions
SELECT
    a.account_id,
    c.customer_name,
    a.branch_name,
    a.account_type,
    a.account_status,
    a.account_open_date,
    a.available_balance
FROM Accounts a
JOIN Customers c ON a.customer_id = c.customer_id
LEFT JOIN Transactions t ON a.account_id = t.account_id
WHERE t.transaction_id IS NULL
ORDER BY a.account_open_date;

-- Q10: Daily transaction trends
SELECT
    transaction_date,
    COUNT(*) AS total_transactions,
    ROUND(SUM(CASE WHEN transaction_type = 'Debit'  THEN transaction_amount ELSE 0 END), 2) AS debit_total_inr,
    ROUND(SUM(CASE WHEN transaction_type = 'Credit' THEN transaction_amount ELSE 0 END), 2) AS credit_total_inr,
    SUM(CASE WHEN transaction_status = 'Failed' THEN 1 ELSE 0 END) AS failed_txns,
    ROUND(AVG(COUNT(*)) OVER (ORDER BY transaction_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2) AS rolling_7d_avg_count
FROM Transactions
GROUP BY transaction_date
ORDER BY transaction_date;

-- Q11: Monthly transaction trends
SELECT
    DATE_FORMAT(transaction_date, '%Y-%m') AS txn_month,
    COUNT(*) AS total_transactions,
    ROUND(SUM(CASE WHEN transaction_type = 'Debit'  THEN transaction_amount ELSE 0 END), 2) AS debit_total_inr,
    ROUND(SUM(CASE WHEN transaction_type = 'Credit' THEN transaction_amount ELSE 0 END), 2) AS credit_total_inr,
    SUM(CASE WHEN transaction_status = 'Success' THEN 1 ELSE 0 END) AS success_count,
    SUM(CASE WHEN transaction_status = 'Failed'  THEN 1 ELSE 0 END) AS failed_count,
    SUM(CASE WHEN transaction_status = 'Pending' THEN 1 ELSE 0 END) AS pending_count
FROM Transactions
GROUP BY DATE_FORMAT(transaction_date, '%Y-%m')
ORDER BY txn_month;

-- Q12: Customers with the highest transaction activity
SELECT
    c.customer_id,
    c.customer_name,
    c.city,
    COUNT(DISTINCT a.account_id) AS account_count,
    COUNT(t.transaction_id) AS total_transactions,
    ROUND(SUM(ABS(t.transaction_amount)), 2) AS total_volume_inr,
    RANK() OVER (ORDER BY COUNT(t.transaction_id) DESC) AS customer_rank
FROM Customers c
JOIN Accounts a ON c.customer_id = a.customer_id
JOIN Transactions t ON a.account_id = t.account_id
GROUP BY c.customer_id, c.customer_name, c.city
ORDER BY total_transactions DESC
LIMIT 20;

-- Q13: Transactions performed in different locations
SELECT
    account_id,
    COUNT(DISTINCT transaction_location) AS distinct_locations,
    GROUP_CONCAT(DISTINCT transaction_location ORDER BY transaction_location SEPARATOR ', ') AS locations_visited,
    COUNT(*) AS total_transactions
FROM Transactions
WHERE transaction_location IS NOT NULL AND transaction_location <> ''
GROUP BY account_id
HAVING COUNT(DISTINCT transaction_location) > 1
ORDER BY distinct_locations DESC, total_transactions DESC;

-- Q14: Accounts with repeated failed transactions (>= 3 failures)
SELECT
    a.account_id,
    c.customer_name,
    a.branch_name,
    COUNT(*) AS failed_txn_count,
    ROUND(SUM(ABS(t.transaction_amount)), 2) AS failed_volume_inr,
    MIN(CONCAT(t.transaction_date, ' ', t.transaction_time)) AS first_failure_ts,
    MAX(CONCAT(t.transaction_date, ' ', t.transaction_time)) AS last_failure_ts
FROM Transactions t
JOIN Accounts a ON t.account_id = a.account_id
JOIN Customers c ON a.customer_id = c.customer_id
WHERE t.transaction_status = 'Failed'
GROUP BY a.account_id, c.customer_name, a.branch_name
HAVING COUNT(*) >= 3
ORDER BY failed_txn_count DESC;

-- Q15: Accounts whose transaction activity increased compared with the previous month
WITH monthly_activity AS (
    SELECT
        account_id,
        DATE_FORMAT(transaction_date, '%Y-%m') AS txn_month,
        COUNT(*) AS monthly_txn_count,
        ROUND(SUM(ABS(transaction_amount)), 2) AS monthly_volume_inr
    FROM Transactions
    GROUP BY account_id, DATE_FORMAT(transaction_date, '%Y-%m')
),
with_prev AS (
    SELECT
        account_id,
        txn_month,
        monthly_txn_count,
        monthly_volume_inr,
        LAG(monthly_txn_count) OVER (PARTITION BY account_id ORDER BY txn_month) AS prev_month_count
    FROM monthly_activity
)
SELECT
    account_id,
    txn_month,
    prev_month_count,
    monthly_txn_count,
    (monthly_txn_count - prev_month_count) AS count_increase,
    ROUND((monthly_txn_count - prev_month_count) * 100.0 / NULLIF(prev_month_count, 0), 2) AS pct_increase
FROM with_prev
WHERE prev_month_count IS NOT NULL
  AND monthly_txn_count > prev_month_count
ORDER BY count_increase DESC, pct_increase DESC
LIMIT 50;
