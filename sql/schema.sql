-- ============================================================================
-- schema.sql
-- Star-schema-style DDL for the RBI Banking Analytics Platform.
-- Compatible with SQLite (used by the ETL pipeline) and easily portable to
-- PostgreSQL / SQL Server (adjust data types: TEXT->VARCHAR, REAL->DECIMAL).
-- ============================================================================

-- Dimension: bank branch master
CREATE TABLE IF NOT EXISTS dim_branch (
    branch_id           TEXT PRIMARY KEY,
    bank_name           TEXT NOT NULL,
    bank_type           TEXT NOT NULL,
    state               TEXT NOT NULL,
    district_tier       TEXT NOT NULL,
    ifsc_prefix         TEXT,
    established_year    INTEGER,
    is_scheduled_bank   BOOLEAN
);

-- Fact: monthly deposit mobilisation
CREATE TABLE IF NOT EXISTS fact_deposits (
    branch_id            TEXT NOT NULL,
    report_month         DATE NOT NULL,
    casa_deposits_cr      REAL,
    term_deposits_cr      REAL,
    total_deposits_cr     REAL,
    no_of_accounts        INTEGER,
    FOREIGN KEY (branch_id) REFERENCES dim_branch(branch_id)
);

-- Fact: loan sanction & disbursement
CREATE TABLE IF NOT EXISTS fact_loans (
    loan_id                  TEXT PRIMARY KEY,
    branch_id                TEXT NOT NULL,
    sanction_month           DATE NOT NULL,
    sector                   TEXT NOT NULL,
    sanctioned_amount_lakh   REAL,
    disbursed_amount_lakh    REAL,
    interest_rate_pct        REAL,
    tenure_months             INTEGER,
    priority_sector_flag      BOOLEAN,
    FOREIGN KEY (branch_id) REFERENCES dim_branch(branch_id)
);

-- Fact: quarterly NPA / asset-quality reporting
CREATE TABLE IF NOT EXISTS fact_npa (
    branch_id                       TEXT NOT NULL,
    quarter                         TEXT NOT NULL,
    gross_advances_cr                REAL,
    gross_npa_cr                     REAL,
    gross_npa_pct                    REAL,
    net_npa_pct                      REAL,
    provision_coverage_ratio_pct     REAL,
    restructured_advances_cr         REAL,
    FOREIGN KEY (branch_id) REFERENCES dim_branch(branch_id)
);

CREATE INDEX IF NOT EXISTS idx_deposits_branch_month ON fact_deposits(branch_id, report_month);
CREATE INDEX IF NOT EXISTS idx_loans_branch_month ON fact_loans(branch_id, sanction_month);
CREATE INDEX IF NOT EXISTS idx_npa_branch_quarter ON fact_npa(branch_id, quarter);
