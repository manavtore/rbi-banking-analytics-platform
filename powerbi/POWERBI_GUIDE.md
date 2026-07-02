# Power BI Integration Guide

This project's ETL pipeline outputs clean, analysis-ready CSVs to
`data/processed/` (and a SQLite DB at `data/rbi_banking.db`) specifically so
they can be loaded straight into Power BI Desktop. This guide documents the
data model, relationships, and DAX measures used to build the supervisory
dashboard. A `.pbix` file isn't included in the repo (binary, not diff-able,
and not renderable outside Power BI Desktop) — follow the steps below to
build it in a few minutes, or import the DAX measures wholesale.

## 1. Getting Data In

**Option A — CSV (simplest):**
`Get Data → Text/CSV` → load each file from `data/processed/`:
- `branch_master_clean.csv`
- `deposit_mart.csv`
- `loan_mart.csv`
- `npa_mart.csv`
- `supervision_summary.csv`

**Option B — SQLite (closer to a real warehouse connection):**
Install the SQLite ODBC driver, then `Get Data → ODBC` and point at
`data/rbi_banking.db`. This mirrors how the platform would connect to a real
central-bank data warehouse in production.

## 2. Data Model / Relationships

Build a star schema in Power BI's Model view:

```
dim_branch (branch_master_clean)
   │ branch_id (1)
   ├──────────────< fact_deposits (deposit_mart)        [branch_id]
   ├──────────────< fact_loans (loan_mart)               [branch_id]
   └──────────────< fact_npa (npa_mart)                   [branch_id]
```

- All relationships: **one-to-many**, `dim_branch` (1) → fact tables (many).
- Cross-filter direction: **single** (branch filters facts).
- Also add a **Date table** (`Modeling → New Table`):

```DAX
DimDate =
ADDCOLUMNS (
    CALENDAR ( DATE(2023,1,1), DATE(2025,12,31) ),
    "Year", YEAR([Date]),
    "Quarter", "Q" & FORMAT([Date], "Q"),
    "MonthName", FORMAT([Date], "MMM YYYY"),
    "MonthNum", MONTH([Date])
)
```
Mark it as a **Date Table**, then relate `DimDate[Date]` → `deposit_mart[report_month]`
and `loan_mart[sanction_month]` (both single-direction, one-to-many).

## 3. Core DAX Measures

Create a dedicated measures table (`New Table` → name it `_Measures`, delete
its single column) and add these:

```DAX
Total Deposits (Cr) = SUM(deposit_mart[total_deposits_cr])

Total Deposits LY =
CALCULATE([Total Deposits (Cr)], SAMEPERIODLASTYEAR(DimDate[Date]))

Deposit YoY Growth % =
DIVIDE([Total Deposits (Cr)] - [Total Deposits LY], [Total Deposits LY])

Total Sanctioned (Lakh) = SUM(loan_mart[sanctioned_amount_lakh])

Total Disbursed (Lakh) = SUM(loan_mart[disbursed_amount_lakh])

Disbursement Efficiency % =
DIVIDE([Total Disbursed (Lakh)], [Total Sanctioned (Lakh)])

Priority Sector Sanctioned (Lakh) =
CALCULATE([Total Sanctioned (Lakh)], loan_mart[priority_sector_flag] = TRUE)

Priority Sector Share % =
DIVIDE([Priority Sector Sanctioned (Lakh)], [Total Sanctioned (Lakh)])

Avg Gross NPA % = AVERAGE(npa_mart[gross_npa_pct])

Avg Net NPA % = AVERAGE(npa_mart[net_npa_pct])

Avg Provision Coverage Ratio % = AVERAGE(npa_mart[provision_coverage_ratio_pct])

High Risk Branch Count =
CALCULATE(
    DISTINCTCOUNT(npa_mart[branch_id]),
    npa_mart[npa_risk_flag] = "High Risk",
    npa_mart[quarter] = MAX(npa_mart[quarter])
)

Credit Deposit Ratio % =
DIVIDE(
    CALCULATE(SUM(npa_mart[gross_advances_cr]), npa_mart[quarter] = MAX(npa_mart[quarter])),
    [Total Deposits (Cr)]
)

NPA Risk Rank =
RANKX(
    ALL(dim_branch[branch_id]),
    CALCULATE([Avg Gross NPA %], npa_mart[quarter] = MAX(npa_mart[quarter])),
    ,
    DESC
)
```

## 4. Recommended Report Pages (mirrors `dashboard/app.py`)

| Page | Visuals | Key measures used |
|---|---|---|
| **Executive Overview** | KPI cards, deposit trend line, state map (filled map on `state`) | Total Deposits, Deposit YoY Growth %, Avg Gross NPA % |
| **Deposits** | Line chart by month × bank type, stacked bar by state, matrix by district tier | Total Deposits, Deposit YoY Growth % |
| **Loans & Priority Sector** | Bar: Priority Sector Share by bank type (with 40% RBI benchmark reference line), donut: sector mix, scatter: interest rate vs disbursement efficiency | Priority Sector Share %, Disbursement Efficiency % |
| **Asset Quality (NPA)** | Line: Gross/Net NPA trend, table of High-Risk branches with conditional formatting, gauge: PCR % | Avg Gross NPA %, High Risk Branch Count, Avg PCR % |
| **Branch Drill-Through** | Right-click drill-through from any state/bank-type visual into a branch-level detail page (table + cards) | All measures, filtered to `branch_id` |

**Drill-through setup:** Add a new page named "Branch Detail", drag
`dim_branch[branch_id]` into the *Drill-through* filter well, add a table
visual with `fact_deposits`, `fact_loans`, `fact_npa` fields. Right-click any
branch on other pages → **Drill through → Branch Detail**.

## 5. Refresh / Automation

For a fully reproducible pipeline: schedule `python -m etl.pipeline` (e.g. via
cron / Task Scheduler / Airflow) to refresh `data/processed/*.csv`, then use
**Power BI Service scheduled refresh** (with the on-premises data gateway if
files are local) so the dashboard stays current without manual re-import —
this is the "automated reporting pipeline" pattern central banks care about.
