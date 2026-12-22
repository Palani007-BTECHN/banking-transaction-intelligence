-- ============================================================
-- 05_suspicious_detection.sql
-- SQL implementations of all 7 Suspicious Activity Detection Rules
-- Reminder: Alerts require investigation, NOT confirmed fraud.
-- Compatible with MySQL 8+
-- ============================================================

USE Banking_Transaction_System;

-- R01: High-value transactions (> INR 1,00,000)
SELECT
    transaction_id, account_id, transaction_date, transaction_time,
    transaction_amount, 'R01' AS detection_rule,
    'Transaction exceeds INR 1,00,000 high-value threshold' AS reason
FROM Transactions
WHERE transaction_amount > 100000
ORDER BY transaction_amount DESC;

-- R02: Multiple transactions within 10 minutes from same account
WITH sequenced AS (
    SELECT
        transaction_id,
        account_id,
        transaction_date,
        transaction_time,
        transaction_amount,
        TIMESTAMP(transaction_date, transaction_time) AS txn_ts,
        LAG(TIMESTAMP(transaction_date, transaction_time))
            OVER (PARTITION BY account_id ORDER BY transaction_date, transaction_time, transaction_id) AS prev_ts
    FROM Transactions
)
SELECT
    transaction_id, account_id, transaction_date, transaction_time, transaction_amount,
    TIMESTAMPDIFF(MINUTE, prev_ts, txn_ts) AS minutes_since_prev,
    'R02' AS detection_rule
FROM sequenced
WHERE prev_ts IS NOT NULL
  AND TIMESTAMPDIFF(MINUTE, prev_ts, txn_ts) BETWEEN 0 AND 10
ORDER BY account_id, txn_ts;

-- R03: More than 10 transactions from same account in a single day
SELECT
    account_id, transaction_date,
    COUNT(*) AS daily_txn_count,
    ROUND(SUM(ABS(transaction_amount)), 2) AS daily_volume_inr,
    'R03' AS detection_rule
FROM Transactions
GROUP BY account_id, transaction_date
HAVING COUNT(*) > 10
ORDER BY daily_txn_count DESC;

-- R04: Distant geographical locations within 120 minutes (Haversine in SQL)
WITH geo_seq AS (
    SELECT
        transaction_id,
        account_id,
        transaction_date,
        transaction_time,
        transaction_amount,
        transaction_location,
        location_lat,
        location_lon,
        TIMESTAMP(transaction_date, transaction_time) AS txn_ts,
        LAG(transaction_location) OVER (PARTITION BY account_id ORDER BY transaction_date, transaction_time) AS prev_loc,
        LAG(location_lat) OVER (PARTITION BY account_id ORDER BY transaction_date, transaction_time) AS prev_lat,
        LAG(location_lon) OVER (PARTITION BY account_id ORDER BY transaction_date, transaction_time) AS prev_lon,
        LAG(TIMESTAMP(transaction_date, transaction_time)) OVER (PARTITION BY account_id ORDER BY transaction_date, transaction_time) AS prev_ts
    FROM Transactions
    WHERE location_lat IS NOT NULL AND location_lon IS NOT NULL
),
distances AS (
    SELECT
        *,
        TIMESTAMPDIFF(MINUTE, prev_ts, txn_ts) AS mins_diff,
        6371 * 2 * ASIN(SQRT(
            POWER(SIN(RADIANS(location_lat - prev_lat) / 2), 2) +
            COS(RADIANS(prev_lat)) * COS(RADIANS(location_lat)) *
            POWER(SIN(RADIANS(location_lon - prev_lon) / 2), 2)
        )) AS distance_km
    FROM geo_seq
    WHERE prev_lat IS NOT NULL AND prev_loc <> transaction_location
)
SELECT
    transaction_id, account_id, prev_loc, transaction_location,
    ROUND(distance_km, 1) AS distance_km, mins_diff, 'R04' AS detection_rule
FROM distances
WHERE distance_km >= 500 AND mins_diff BETWEEN 0 AND 120
ORDER BY distance_km DESC;

-- R05: Repeated failed transactions (>=3) followed by a successful transaction within 24h
WITH status_seq AS (
    SELECT
        transaction_id,
        account_id,
        transaction_date,
        transaction_time,
        transaction_amount,
        transaction_status,
        TIMESTAMP(transaction_date, transaction_time) AS txn_ts,
        SUM(CASE WHEN transaction_status = 'Failed' THEN 1 ELSE 0 END) OVER (
            PARTITION BY account_id
            ORDER BY TIMESTAMP(transaction_date, transaction_time)
            RANGE BETWEEN INTERVAL 24 HOUR PRECEDING AND CURRENT ROW
        ) AS fails_last_24h
    FROM Transactions
)
SELECT
    transaction_id, account_id, transaction_date, transaction_time,
    transaction_amount, fails_last_24h, 'R05' AS detection_rule
FROM status_seq
WHERE transaction_status = 'Success' AND fails_last_24h >= 3
ORDER BY fails_last_24h DESC;

-- R06: Transactions on Inactive or Blocked accounts
SELECT
    t.transaction_id, t.account_id, a.account_status,
    t.transaction_date, t.transaction_time, t.transaction_amount,
    'R06' AS detection_rule
FROM Transactions t
JOIN Accounts a ON t.account_id = a.account_id
WHERE a.account_status IN ('Inactive', 'Blocked')
ORDER BY a.account_status, t.transaction_amount DESC;

-- R07: Unusually high debit compared with historical account baseline
WITH account_debit_stats AS (
    SELECT
        account_id,
        COUNT(*) AS hist_debit_count,
        AVG(transaction_amount) AS avg_debit,
        STDDEV_POP(transaction_amount) AS std_debit
    FROM Transactions
    WHERE transaction_type = 'Debit' AND transaction_amount > 0
    GROUP BY account_id
    HAVING COUNT(*) >= 5
)
SELECT
    t.transaction_id, t.account_id, t.transaction_date, t.transaction_amount,
    ROUND(s.avg_debit, 2) AS avg_debit,
    ROUND((t.transaction_amount - s.avg_debit) / NULLIF(s.std_debit, 0), 2) AS z_score,
    'R07' AS detection_rule
FROM Transactions t
JOIN account_debit_stats s ON t.account_id = s.account_id
WHERE t.transaction_type = 'Debit'
  AND t.transaction_amount >= 15000
  AND t.transaction_amount >= s.avg_debit * 3
  AND s.std_debit > 0
  AND (t.transaction_amount - s.avg_debit) / s.std_debit >= 3.0
ORDER BY z_score DESC;
