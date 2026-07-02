-- ============================================================================
-- create_views.sql
-- Reusable reporting views built on top of the ETL-loaded tables. These are
-- the kind of stable, documented views a BI tool (Power BI / Excel) should
-- connect to directly, instead of querying raw fact tables each time.
-- ============================================================================

DROP VIEW IF EXISTS vw_latest_npa_by_branch;
CREATE VIEW vw_latest_npa_by_branch AS
SELECT n.*
FROM npa_mart n
WHERE n.quarter = (SELECT MAX(quarter) FROM npa_mart);

DROP VIEW IF EXISTS vw_monthly_state_deposits;
CREATE VIEW vw_monthly_state_deposits AS
SELECT
    state,
    report_month,
    SUM(total_deposits_cr) AS total_deposits_cr,
    SUM(no_of_accounts) AS total_accounts
FROM deposit_mart
GROUP BY state, report_month;

DROP VIEW IF EXISTS vw_priority_sector_lending;
CREATE VIEW vw_priority_sector_lending AS
SELECT
    bank_type,
    state,
    sector,
    SUM(sanctioned_amount_lakh) AS sanctioned_amount_lakh,
    SUM(disbursed_amount_lakh) AS disbursed_amount_lakh,
    AVG(interest_rate_pct) AS avg_interest_rate_pct
FROM loan_mart
WHERE priority_sector_flag = 1
GROUP BY bank_type, state, sector;

DROP VIEW IF EXISTS vw_high_risk_branches;
CREATE VIEW vw_high_risk_branches AS
SELECT n.*, b.bank_name, b.bank_type, b.state
FROM npa_mart n
JOIN branch_master_clean b ON b.branch_id = n.branch_id
WHERE n.npa_risk_flag = 'High Risk';
