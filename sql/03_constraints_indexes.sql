-- ============================================================
-- 03_constraints_indexes.sql
-- Domain CHECK constraints and analytical indexes (MySQL 8+)
-- Safe to run once after 02_create_tables.sql
-- ============================================================

USE Banking_Transaction_System;

-- Account domain constraints
ALTER TABLE Accounts
    ADD CONSTRAINT chk_accounts_type
        CHECK (account_type IN ('Savings', 'Current')),
    ADD CONSTRAINT chk_accounts_status
        CHECK (account_status IN ('Active', 'Inactive', 'Blocked'));

-- Transaction domain constraints
ALTER TABLE Transactions
    ADD CONSTRAINT chk_transactions_type
        CHECK (transaction_type IN ('Credit', 'Debit')),
    ADD CONSTRAINT chk_transactions_mode
        CHECK (transaction_mode IN ('UPI', 'ATM', 'NEFT', 'IMPS', 'Card')),
    ADD CONSTRAINT chk_transactions_status
        CHECK (transaction_status IN ('Success', 'Failed', 'Pending')),
    ADD CONSTRAINT chk_transactions_amount_nonzero
        CHECK (transaction_amount <> 0),
    ADD CONSTRAINT chk_transactions_amount_reversal
        CHECK (transaction_amount > 0 OR is_valid_reversal = 1);

-- Performance indexes for joins, filtering, trends, and detection queries
CREATE INDEX idx_accounts_customer_id     ON Accounts (customer_id);
CREATE INDEX idx_accounts_branch_name     ON Accounts (branch_name);
CREATE INDEX idx_accounts_status          ON Accounts (account_status);

CREATE INDEX idx_txn_account_datetime     ON Transactions (account_id, transaction_date, transaction_time);
CREATE INDEX idx_txn_date                 ON Transactions (transaction_date);
CREATE INDEX idx_txn_mode                 ON Transactions (transaction_mode);
CREATE INDEX idx_txn_status               ON Transactions (transaction_status);
CREATE INDEX idx_txn_type_amount          ON Transactions (transaction_type, transaction_amount);
CREATE INDEX idx_txn_location             ON Transactions (transaction_location);
CREATE INDEX idx_txn_account_status_date  ON Transactions (account_id, transaction_status, transaction_date);

CREATE INDEX idx_customers_city_state     ON Customers (city, state);
CREATE INDEX idx_branches_city_state      ON Branches (city, state);
