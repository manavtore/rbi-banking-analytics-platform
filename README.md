# 🏦 RBI Banking Analytics Platform
### End-to-End ETL + SQL + Power BI | Policy Analytics — Department of Supervision

A production-style analytics platform that ingests multi-source banking data
(branch master, deposits, loans, NPA/asset-quality reports), cleans and
validates it through a Python ETL pipeline, models it in SQL, and surfaces it
through interactive dashboards (Power BI + a Streamlit companion app).

> ⚠️ **All data in this repository is synthetically generated** (see
> `data/generate_sample_data.py`) purely for demonstration purposes. No real
> RBI, bank, branch, or customer data is used anywhere in this project.

---

## Why this project

Built to demonstrate the core skill set required for policy/supervision
analytics roles at a central bank:

- **Extracting & analyzing large, multi-source datasets** — 4 independent
  source files (branch, deposits, loans, NPA) integrated into unified,
  analysis-ready marts.
- **Data cleaning & validation** — deduplication, null-imputation strategies,
  cross-field consistency checks (e.g. Net NPA % can never exceed Gross NPA %),
  referential integrity, and plausibility checks (e.g. implausible
  `established_year` values).
- **Python-driven ETL workflows** — a clean, testable `extract → transform →
  load` pipeline (not a single monolithic script).
- **SQL** — a star-schema warehouse, reusable views, and a library of
  supervision-style analytical queries (credit-deposit ratio, high-risk
  branch flagging, priority-sector lending compliance, YoY deposit growth).
- **Power BI (Advanced DAX, data modeling, drill-through)** — full data
  model + DAX measure library documented in `powerbi/POWERBI_GUIDE.md`, plus
  a functionally equivalent Streamlit dashboard included in-repo so the
  project is runnable and reviewable without Power BI Desktop.

---

## Architecture

```
                 ┌─────────────────────┐
 data/raw/  ───▶ │   EXTRACT (extract.py)  │
 (4 CSV sources)  └──────────┬──────────┘
                              ▼
                 ┌─────────────────────┐
                  │ TRANSFORM (transform.py) │
                  │  clean → validate → join │
                  └──────────┬──────────┘
                              ▼
                 ┌─────────────────────┐
                  │    LOAD (load.py)         │
                  │  → data/processed/*.csv   │
                  │  → data/rbi_banking.db    │
                  └──────────┬──────────┘
                              ▼
              ┌───────────────┴───────────────┐
              ▼                                 ▼
     SQL analysis layer                Power BI  /  Streamlit
     (sql/*.sql, views)                dashboards (drill-through,
                                        DAX measures, KPI cards)
```

---

## Repository Structure

```
rbi-banking-analytics-platform/
├── data/
│   ├── generate_sample_data.py   # Synthetic multi-source data generator
│   ├── raw/                      # 4 source CSVs (branch, deposits, loans, NPA)
│   └── processed/                # ETL output: clean marts + SQLite DB
├── etl/
│   ├── extract.py                # Extraction layer
│   ├── transform.py               # Cleaning, validation, integration
│   ├── load.py                     # Loads to CSV + SQLite
│   └── pipeline.py                 # Orchestrates E→T→L
├── sql/
│   ├── schema.sql                 # Star-schema DDL
│   ├── create_views.sql           # Reusable reporting views
│   └── analysis_queries.sql       # 7 supervision-style analytical queries
├── notebooks/
│   └── data_validation_eda.py     # Data-quality + EDA report (raw vs processed)
├── dashboard/
│   └── app.py                     # Streamlit dashboard (Power BI companion)
├── powerbi/
│   └── POWERBI_GUIDE.md           # Data model, relationships, DAX measures
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Quickstart

```bash
git clone <your-repo-url>
cd rbi-banking-analytics-platform
python -m venv venv && source venv/bin/activate   # optional but recommended
pip install -r requirements.txt

# 1. Generate the synthetic multi-source datasets
python data/generate_sample_data.py

# 2. Run the full ETL pipeline (extract -> clean/validate -> integrate -> load)
python -m etl.pipeline

# 3. (optional) Inspect data quality before/after cleaning
python notebooks/data_validation_eda.py

# 4. Launch the interactive dashboard
streamlit run dashboard/app.py
```

For the Power BI version: open Power BI Desktop → `Get Data` → point at the
CSVs in `data/processed/` (or the SQLite DB) → follow
`powerbi/POWERBI_GUIDE.md` for the data model and DAX measures.

To explore the SQL layer directly:
```bash
python3 -c "
import sqlite3
conn = sqlite3.connect('data/rbi_banking.db')
conn.executescript(open('sql/create_views.sql').read())
"
# then open data/rbi_banking.db in DB Browser for SQLite, or query via Python/CLI
```

---

## Key Metrics Modeled

| Metric | Description |
|---|---|
| **Deposit YoY Growth %** | State/bank-type deposit mobilisation trend |
| **Credit-Deposit Ratio** | Core RBI supervisory liquidity metric |
| **Gross / Net NPA %** | Asset quality, trended quarterly |
| **Provision Coverage Ratio** | Buffer adequacy against NPAs |
| **Priority Sector Lending Share** | Compliance vs. RBI's 40% PSL benchmark |
| **High-Risk Branch Flagging** | Branches breaching Gross NPA thresholds (Low/Watch/High Risk) |
| **Disbursement Efficiency** | Disbursed vs. sanctioned loan amounts by sector |

---

## Data Quality & Validation Approach

The raw synthetic data is deliberately seeded with realistic messiness
(nulls, duplicate rows, inconsistent state-name casing/whitespace, an
implausible `established_year`) to mirror how real regulatory submissions
arrive from disparate bank reporting systems. `etl/transform.py` documents
and logs every cleaning decision:

- **Deduplication** on natural/primary keys (`branch_id`, `loan_id`)
- **Text standardization** (trim, title-case) with validation against a
  known-states reference list
- **Statistical imputation** for missing numeric values, scoped to the
  relevant group (branch-level or sector-level medians, not global)
- **Cross-field business-rule validation** (e.g. Net NPA ≤ Gross NPA,
  Disbursed ≤ Sanctioned) with capping/flagging rather than silent deletion
- **Referential integrity** checks between fact and dimension tables

---

## Tech Stack

`Python (pandas, numpy)` · `SQL (SQLite, portable to PostgreSQL/SQL Server)` ·
`Power BI (DAX, data modeling, drill-through)` · `Streamlit + Plotly` (companion dashboard)

---

## License

MIT — free to use, adapt, and extend for portfolio or learning purposes.
