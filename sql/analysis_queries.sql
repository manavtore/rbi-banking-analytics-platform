-- ============================================================================
-- analysis_queries.sql
-- A library of policy/supervision-oriented analytical queries, written to run
-- against the tables loaded by the ETL pipeline (branch_master_clean,
-- deposit_mart, loan_mart, npa_mart, supervision_summary) in data/rbi_banking.db
--
-- Run with:  sqlite3 data/rbi_banking.db < sql/analysis_queries.sql
-- or open the .db file in DB Browser for SQLite / any SQL client.
-- ============================================================================

-- 1. State-wise deposit growth: latest month vs 12 months prior
WITH latest AS (
    SELECT state, SUM(total_deposits_cr) AS deposits_latest
    FROM deposit_mart
    WHERE report_month = (SELECT MAX(report_month) FROM deposit_mart)
    GROUP BY state
),
year_ago AS (
    SELECT state, SUM(total_deposits_cr) AS deposits_year_ago
    FROM deposit_mart
    WHERE report_month = date((SELECT MAX(report_month) FROM deposit_mart), '-12 months')
    GROUP BY state
)
SELECT
    l.state,
    y.deposits_year_ago,
    l.deposits_latest,
    ROUND(100.0 * (l.deposits_latest - y.deposits_year_ago) / NULLIF(y.deposits_year_ago, 0), 2) AS yoy_growth_pct
FROM latest l
JOIN year_ago y ON l.state = y.state
ORDER BY yoy_growth_pct DESC;


-- 2. Branches flagged High Risk on Gross NPA in the most recent quarter
SELECT
    n.branch_id, b.bank_name, b.bank_type, b.state,
    n.quarter, n.gross_npa_pct, n.net_npa_pct, n.provision_coverage_ratio_pct
FROM npa_mart n
JOIN branch_master_clean b ON b.branch_id = n.branch_id
WHERE n.quarter = (SELECT MAX(quarter) FROM npa_mart)
  AND n.npa_risk_flag = 'High Risk'
ORDER BY n.gross_npa_pct DESC;


-- 3. Priority-sector lending share by bank type (RBI PSL target monitoring)
SELECT
    bank_type,
    ROUND(100.0 * SUM(CASE WHEN priority_sector_flag = 1 THEN sanctioned_amount_lakh ELSE 0 END)
          / SUM(sanctioned_amount_lakh), 2) AS priority_sector_share_pct,
    ROUND(SUM(sanctioned_amount_lakh), 2) AS total_sanctioned_lakh
FROM loan_mart
GROUP BY bank_type
ORDER BY priority_sector_share_pct DESC;


-- 4. Asset quality trend over time by bank type (quarter-on-quarter)
SELECT
    bank_type,
    quarter,
    ROUND(AVG(gross_npa_pct), 2) AS avg_gross_npa_pct,
    ROUND(AVG(net_npa_pct), 2) AS avg_net_npa_pct,
    ROUND(AVG(provision_coverage_ratio_pct), 2) AS avg_pcr_pct
FROM npa_mart
GROUP BY bank_type, quarter
ORDER BY bank_type, quarter;


-- 5. Top 10 states by credit-deposit ratio (a key RBI supervisory metric)
WITH dep AS (
    SELECT state, SUM(total_deposits_cr) AS total_deposits_cr
    FROM deposit_mart
    WHERE report_month = (SELECT MAX(report_month) FROM deposit_mart)
    GROUP BY state
),
adv AS (
    SELECT state, SUM(gross_advances_cr) AS total_advances_cr
    FROM npa_mart
    WHERE quarter = (SELECT MAX(quarter) FROM npa_mart)
    GROUP BY state
)
SELECT
    d.state,
    d.total_deposits_cr,
    a.total_advances_cr,
    ROUND(100.0 * a.total_advances_cr / NULLIF(d.total_deposits_cr, 0), 2) AS credit_deposit_ratio_pct
FROM dep d
JOIN adv a ON a.state = d.state
ORDER BY credit_deposit_ratio_pct DESC
LIMIT 10;


-- 6. Sector-wise average interest rate and disbursement efficiency (disbursed/sanctioned)
SELECT
    sector,
    ROUND(AVG(interest_rate_pct), 2) AS avg_interest_rate_pct,
    ROUND(100.0 * SUM(disbursed_amount_lakh) / SUM(sanctioned_amount_lakh), 2) AS disbursement_efficiency_pct,
    COUNT(*) AS no_of_loans
FROM loan_mart
GROUP BY sector
ORDER BY disbursement_efficiency_pct ASC;


-- 7. District-tier level financial inclusion snapshot (accounts per branch)
SELECT
    b.district_tier,
    COUNT(DISTINCT d.branch_id) AS branches,
    ROUND(AVG(d.no_of_accounts), 0) AS avg_accounts_per_branch,
    ROUND(SUM(d.total_deposits_cr), 2) AS total_deposits_cr
FROM deposit_mart d
JOIN branch_master_clean b ON b.branch_id = d.branch_id
WHERE d.report_month = (SELECT MAX(report_month) FROM deposit_mart)
GROUP BY b.district_tier
ORDER BY avg_accounts_per_branch DESC;
