-- ============================================================
-- 02_create_tables.sql
-- Relational Schema: Branches, Customers, Accounts, Transactions
-- Plus Rejected_Transactions Audit Table
-- ============================================================

USE Banking_Transaction_System;

CREATE TABLE IF NOT EXISTS Branches (
    branch_id       VARCHAR(16)  NOT NULL,
    branch_name     VARCHAR(120) NOT NULL,
    city            VARCHAR(80)  NOT NULL,
    state           VARCHAR(80)  NOT NULL,
    branch_manager  VARCHAR(120) NOT NULL,
    PRIMARY KEY (branch_id),
    UNIQUE KEY uq_branches_branch_name (branch_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS Customers (
    customer_id       VARCHAR(20)  NOT NULL,
    customer_name     VARCHAR(120) NOT NULL,
    email             VARCHAR(160) NOT NULL,
    phone_number      VARCHAR(24)  NOT NULL,
    city              VARCHAR(80)  NOT NULL,
    state             VARCHAR(80)  NOT NULL,
    registration_date DATE         NOT NULL,
    PRIMARY KEY (customer_id),
    UNIQUE KEY uq_customers_email (email),
    UNIQUE KEY uq_customers_phone (phone_number)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS Accounts (
    account_id         VARCHAR(20)    NOT NULL,
    customer_id        VARCHAR(20)    NOT NULL,
    account_type       VARCHAR(20)    NOT NULL,
    branch_name        VARCHAR(120)   NOT NULL,
    account_open_date  DATE           NOT NULL,
    account_status     VARCHAR(20)    NOT NULL,
    available_balance  DECIMAL(15, 2) NOT NULL DEFAULT 0.00,
    PRIMARY KEY (account_id),
    CONSTRAINT fk_accounts_customer
        FOREIGN KEY (customer_id) REFERENCES Customers(customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_accounts_branch
        FOREIGN KEY (branch_name) REFERENCES Branches(branch_name)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS Transactions (
    transaction_id       VARCHAR(24)    NOT NULL,
    account_id           VARCHAR(20)    NOT NULL,
    transaction_date     DATE           NOT NULL,
    transaction_time     TIME           NOT NULL,
    transaction_type     VARCHAR(10)    NOT NULL,
    transaction_amount   DECIMAL(15, 2) NOT NULL,
    transaction_mode     VARCHAR(10)    NOT NULL,
    merchant_name        VARCHAR(160)   NOT NULL,
    transaction_location VARCHAR(80)    NULL,
    location_lat         DECIMAL(9, 6)  NULL,
    location_lon         DECIMAL(9, 6)  NULL,
    location_quality     VARCHAR(20)    NOT NULL DEFAULT 'MAPPED',
    transaction_status   VARCHAR(10)    NOT NULL,
    is_valid_reversal    TINYINT(1)     NOT NULL DEFAULT 0,
    data_quality_note    VARCHAR(255)   NULL,
    PRIMARY KEY (transaction_id),
    CONSTRAINT fk_transactions_account
        FOREIGN KEY (account_id) REFERENCES Accounts(account_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Audit table for quarantined / rejected records (kept separate from production)
CREATE TABLE IF NOT EXISTS Rejected_Transactions (
    audit_id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    transaction_id        VARCHAR(64)   NULL,
    account_id            VARCHAR(64)   NULL,
    raw_transaction_date  VARCHAR(64)   NULL,
    raw_transaction_time  VARCHAR(64)   NULL,
    transaction_type      VARCHAR(64)   NULL,
    raw_transaction_amount VARCHAR(64)  NULL,
    transaction_mode      VARCHAR(64)   NULL,
    merchant_name         VARCHAR(160)  NULL,
    raw_transaction_location VARCHAR(120) NULL,
    transaction_status    VARCHAR(64)   NULL,
    record_classification VARCHAR(20)   NOT NULL,
    rejection_reason      VARCHAR(255)  NOT NULL,
    quarantined_at        TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
