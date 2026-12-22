# Database Design – Banking_Transaction_System

**Database Engine:** MySQL 8+ (InnoDB, `utf8mb4_unicode_ci`)  
**Offline Demo Mirror:** SQLite (`data/processed/banking_offline_demo.db` with `PRAGMA foreign_keys = ON`)  
**Data Label:** SYNTHETIC DEMONSTRATION DATA – NO REAL PERSONAL OR BANKING INFORMATION

---

## Entity-Relationship Diagram

```mermaid
erDiagram
    Branches ||--o{ Accounts : "hosts (branch_name)"
    Customers ||--o{ Accounts : "owns (customer_id)"
    Accounts ||--o{ Transactions : "performs (account_id)"

    Branches {
        varchar(16) branch_id PK
        varchar(120) branch_name UK
        varchar(80) city
        varchar(80) state
        varchar(120) branch_manager
    }

    Customers {
        varchar(20) customer_id PK
        varchar(120) customer_name
        varchar(160) email UK
        varchar(24) phone_number UK
        varchar(80) city
        varchar(80) state
        date registration_date
    }

    Accounts {
        varchar(20) account_id PK
        varchar(20) customer_id FK
        varchar(20) account_type
        varchar(120) branch_name FK
        date account_open_date
        varchar(20) account_status
        decimal available_balance
    }

    Transactions {
        varchar(24) transaction_id PK
        varchar(20) account_id FK
        date transaction_date
        time transaction_time
        varchar(10) transaction_type
        decimal transaction_amount
        varchar(10) transaction_mode
        varchar(160) merchant_name
        varchar(80) transaction_location
        decimal location_lat
        decimal location_lon
        varchar(20) location_quality
        varchar(10) transaction_status
        tinyint is_valid_reversal
        varchar(255) data_quality_note
    }
```

---

## Tables & Constraints

1. **`Branches`** — 25 Indian bank branches.
   - PK: `branch_id`
   - Unique: `branch_name` (enables 1:1 FK link from `Accounts.branch_name`)
2. **`Customers`** — 2,000 synthetic customers.
   - PK: `customer_id`
   - Unique: `email`, `phone_number`
3. **`Accounts`** — 2,492 valid accounts (8 orphan/missing customer refs quarantined in `data/rejected/invalid_accounts.csv`).
   - PK: `account_id`
   - FK: `customer_id → Customers(customer_id)`
   - FK: `branch_name → Branches(branch_name)`
   - CHECK: `account_type IN ('Savings', 'Current')`
   - CHECK: `account_status IN ('Active', 'Inactive', 'Blocked')`
4. **`Transactions`** — 49,797 validated transactions.
   - PK: `transaction_id` (prevents duplicates at DB layer!)
   - FK: `account_id → Accounts(account_id)`
   - CHECK: `transaction_type IN ('Credit', 'Debit')`
   - CHECK: `transaction_mode IN ('UPI', 'ATM', 'NEFT', 'IMPS', 'Card')`
   - CHECK: `transaction_status IN ('Success', 'Failed', 'Pending')`
   - CHECK: `transaction_amount <> 0`
   - CHECK: `transaction_amount > 0 OR is_valid_reversal = 1`
5. **`Rejected_Transactions`** (Audit Table) — stores invalid, incomplete, and duplicate payloads separately from production.

---

## Performance Indexes

- `idx_accounts_customer_id`, `idx_accounts_branch_name`, `idx_accounts_status`
- `idx_txn_account_datetime (account_id, transaction_date, transaction_time)` — accelerates R02, R04, R05 window scans
- `idx_txn_date`, `idx_txn_mode`, `idx_txn_status`, `idx_txn_type_amount`, `idx_txn_location`
- `idx_txn_account_status_date (account_id, transaction_status, transaction_date)`
- `idx_customers_city_state`, `idx_branches_city_state`

---

## SQL Execution Order

```bash
mysql -u root -p < sql/01_create_database.sql
mysql -u root -p < sql/02_create_tables.sql
mysql -u root -p < sql/03_constraints_indexes.sql
# Load cleaned CSVs via: python main.py etl
mysql -u root -p < sql/06_validation_queries.sql
mysql -u root -p < sql/04_investigation_queries.sql
mysql -u root -p < sql/05_suspicious_detection.sql
```
