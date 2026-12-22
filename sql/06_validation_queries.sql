-- ============================================================
-- 06_validation_queries.sql
-- Post-load verification, FK integrity, duplicates & reconciliation
-- ============================================================

USE Banking_Transaction_System;

-- 1. Row counts across all production tables
SELECT 'Branches'     AS table_name, COUNT(*) AS row_count FROM Branches
UNION ALL
SELECT 'Customers'    AS table_name, COUNT(*) AS row_count FROM Customers
UNION ALL
SELECT 'Accounts'     AS table_name, COUNT(*) AS row_count FROM Accounts
UNION ALL
SELECT 'Transactions' AS table_name, COUNT(*) AS row_count FROM Transactions
UNION ALL
SELECT 'Rejected_Transactions' AS table_name, COUNT(*) AS row_count FROM Rejected_Transactions;

-- 2. Verify zero orphan accounts (missing customer)
SELECT COUNT(*) AS orphan_accounts_no_customer
FROM Accounts a
LEFT JOIN Customers c ON a.customer_id = c.customer_id
WHERE c.customer_id IS NULL;

-- 3. Verify zero orphan accounts (missing branch)
SELECT COUNT(*) AS orphan_accounts_no_branch
FROM Accounts a
LEFT JOIN Branches b ON a.branch_name = b.branch_name
WHERE b.branch_name IS NULL;

-- 4. Verify zero orphan transactions (missing account)
SELECT COUNT(*) AS orphan_transactions_no_account
FROM Transactions t
LEFT JOIN Accounts a ON t.account_id = a.account_id
WHERE a.account_id IS NULL;

-- 5. Verify zero duplicate transaction IDs in production table
SELECT transaction_id, COUNT(*) AS occurrences
FROM Transactions
GROUP BY transaction_id
HAVING COUNT(*) > 1;

-- 6. Transaction status reconciliation summary
SELECT
    transaction_status,
    COUNT(*) AS txn_count,
    ROUND(SUM(ABS(transaction_amount)), 2) AS total_amount_inr
FROM Transactions
GROUP BY transaction_status
ORDER BY txn_count DESC;

-- 7. Verify all invalid negative amounts excluded (only explicit reversals permitted)
SELECT COUNT(*) AS unauthorized_negative_amounts
FROM Transactions
WHERE transaction_amount < 0 AND is_valid_reversal = 0;

-- 8. Date range check
SELECT
    MIN(transaction_date) AS earliest_date,
    MAX(transaction_date) AS latest_date,
    COUNT(DISTINCT transaction_date) AS distinct_days
FROM Transactions;
