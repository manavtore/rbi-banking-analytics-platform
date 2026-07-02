"""
generate_sample_data.py
------------------------
Generates synthetic, realistic multi-source banking datasets that mimic the
kind of data a Department of Supervision analyst at RBI would work with:

    1. branch_master.csv   -> Branch / bank master data (dimension table)
    2. deposits.csv         -> Monthly deposit mobilisation data (fact table)
    3. loans.csv             -> Loan sanction & disbursement data (fact table)
    4. npa_reports.csv       -> Non-Performing Asset (NPA) quarterly reports (fact table)

These are SYNTHETIC datasets (randomly generated but statistically realistic)
created purely for portfolio / demonstration purposes. No real bank, branch,
or customer data is used anywhere in this project.

Run:
    python generate_sample_data.py
"""

import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime

RNG = np.random.default_rng(42)
OUT_DIR = Path(__file__).parent / "raw"
OUT_DIR.mkdir(parents=True, exist_ok=True)

BANK_TYPES = ["Public Sector Bank", "Private Sector Bank", "Regional Rural Bank",
              "Small Finance Bank", "Cooperative Bank"]

BANKS = {
    "Public Sector Bank": ["State Bank of Bharat", "National Bank of India", "Union Trust Bank",
                            "Bharat Grameen Bank", "Central Federal Bank"],
    "Private Sector Bank": ["Horizon Private Bank", "Apex Commercial Bank", "Vertex Bank",
                             "Meridian Bank", "Zenith Financial Bank"],
    "Regional Rural Bank": ["Krishi Gramin Bank", "Uttar Kshetriya Bank", "Dakshin Rural Bank"],
    "Small Finance Bank": ["Nova Small Finance Bank", "Suraksha Finance Bank"],
    "Cooperative Bank": ["Sahakari Nagrik Bank", "Jan Sahakari Bank"],
}

STATES = ["Maharashtra", "Uttar Pradesh", "Karnataka", "Tamil Nadu", "West Bengal",
          "Gujarat", "Rajasthan", "Delhi", "Punjab", "Kerala", "Bihar", "Telangana",
          "Madhya Pradesh", "Odisha", "Assam"]

DISTRICT_TIER = ["Metro", "Urban", "Semi-Urban", "Rural"]

SECTORS = ["Agriculture", "MSME", "Retail/Personal", "Housing", "Education",
           "Corporate/Industry", "Trade & Services", "Infrastructure"]


def gen_branch_master(n_branches=250):
    rows = []
    branch_id = 1
    for _ in range(n_branches):
        bank_type = RNG.choice(BANK_TYPES, p=[0.32, 0.30, 0.12, 0.10, 0.16])
        bank_name = RNG.choice(BANKS[bank_type])
        state = RNG.choice(STATES)
        tier = RNG.choice(DISTRICT_TIER, p=[0.20, 0.30, 0.30, 0.20])
        est_year = int(RNG.integers(1975, 2023))
        rows.append({
            "branch_id": f"BR{branch_id:04d}",
            "bank_name": bank_name,
            "bank_type": bank_type,
            "state": state,
            "district_tier": tier,
            "ifsc_prefix": f"{bank_name[:4].upper().replace(' ', '')}0{branch_id:03d}",
            "established_year": est_year,
            "is_scheduled_bank": RNG.choice([True, False], p=[0.9, 0.1]),
        })
        branch_id += 1
    return pd.DataFrame(rows)


def gen_deposits(branch_df, months=24):
    rows = []
    month_range = pd.date_range(end=pd.Timestamp("2025-12-31"), periods=months, freq="ME")
    for _, branch in branch_df.iterrows():
        base_casa = RNG.uniform(50, 800)   # base in ₹ crore
        base_term = RNG.uniform(100, 1500)
        growth_drift = RNG.normal(0.01, 0.02)  # monthly drift per branch
        for m in month_range:
            seasonal = 1 + 0.05 * np.sin(2 * np.pi * m.month / 12)
            noise = RNG.normal(1, 0.04)
            casa = max(base_casa * seasonal * noise, 1)
            term = max(base_term * seasonal * noise, 1)
            base_casa *= (1 + growth_drift + RNG.normal(0, 0.01))
            base_term *= (1 + growth_drift + RNG.normal(0, 0.01))
            rows.append({
                "branch_id": branch["branch_id"],
                "report_month": m.strftime("%Y-%m-01"),
                "casa_deposits_cr": round(casa, 2),
                "term_deposits_cr": round(term, 2),
                "total_deposits_cr": round(casa + term, 2),
                "no_of_accounts": int(RNG.integers(500, 50000)),
            })
    return pd.DataFrame(rows)


def gen_loans(branch_df, months=24):
    rows = []
    month_range = pd.date_range(end=pd.Timestamp("2025-12-31"), periods=months, freq="ME")
    loan_id = 1
    for _, branch in branch_df.iterrows():
        n_loans_per_month = RNG.integers(2, 12)
        for m in month_range:
            for _ in range(n_loans_per_month):
                sector = RNG.choice(SECTORS)
                sanctioned = round(float(RNG.lognormal(mean=3.2, sigma=1.1)), 2)  # ₹ lakh
                disb_ratio = RNG.uniform(0.6, 1.0)
                disbursed = round(sanctioned * disb_ratio, 2)
                interest_rate = round(RNG.uniform(7.0, 15.5), 2)
                tenure_months = int(RNG.choice([12, 24, 36, 60, 84, 120, 180, 240]))
                rows.append({
                    "loan_id": f"LN{loan_id:07d}",
                    "branch_id": branch["branch_id"],
                    "sanction_month": m.strftime("%Y-%m-01"),
                    "sector": sector,
                    "sanctioned_amount_lakh": sanctioned,
                    "disbursed_amount_lakh": disbursed,
                    "interest_rate_pct": interest_rate,
                    "tenure_months": tenure_months,
                    "priority_sector_flag": sector in ["Agriculture", "MSME", "Education", "Housing"],
                })
                loan_id += 1
    return pd.DataFrame(rows)


def gen_npa(branch_df, quarters=8):
    rows = []
    q_range = pd.period_range(end="2025Q4", periods=quarters, freq="Q")
    for _, branch in branch_df.iterrows():
        base_gross_adv = RNG.uniform(200, 4000)  # ₹ crore
        base_npa_pct = RNG.uniform(1.5, 9.5)
        for q in q_range:
            drift = RNG.normal(0, 0.4)
            npa_pct = float(np.clip(base_npa_pct + drift, 0.3, 18))
            base_npa_pct = npa_pct
            gross_adv = base_gross_adv * RNG.uniform(0.97, 1.05)
            base_gross_adv = gross_adv
            gross_npa = gross_adv * npa_pct / 100
            net_npa_pct = round(npa_pct * RNG.uniform(0.45, 0.75), 2)
            rows.append({
                "branch_id": branch["branch_id"],
                "quarter": str(q),
                "gross_advances_cr": round(gross_adv, 2),
                "gross_npa_cr": round(gross_npa, 2),
                "gross_npa_pct": round(npa_pct, 2),
                "net_npa_pct": net_npa_pct,
                "provision_coverage_ratio_pct": round(RNG.uniform(45, 92), 2),
                "restructured_advances_cr": round(gross_adv * RNG.uniform(0, 0.06), 2),
            })
    return pd.DataFrame(rows)


def main():
    print("Generating branch_master.csv ...")
    branch_df = gen_branch_master()
    branch_df.to_csv(OUT_DIR / "branch_master.csv", index=False)

    print("Generating deposits.csv ...")
    deposits_df = gen_deposits(branch_df)
    deposits_df.to_csv(OUT_DIR / "deposits.csv", index=False)

    print("Generating loans.csv ...")
    loans_df = gen_loans(branch_df)
    loans_df.to_csv(OUT_DIR / "loans.csv", index=False)

    print("Generating npa_reports.csv ...")
    npa_df = gen_npa(branch_df)
    npa_df.to_csv(OUT_DIR / "npa_reports.csv", index=False)

    # Inject realistic data-quality issues so the ETL pipeline has real work to do
    print("Injecting data quality issues (nulls, dupes, bad formats) ...")
    inject_dq_issues()

    print(f"\nDone. Files written to: {OUT_DIR.resolve()}")
    print(f"  branch_master.csv : {len(branch_df):,} rows")
    print(f"  deposits.csv       : {len(deposits_df):,} rows")
    print(f"  loans.csv           : {len(loans_df):,} rows")
    print(f"  npa_reports.csv     : {len(npa_df):,} rows")


def inject_dq_issues():
    """Deliberately dirty the CSVs a little so extract/transform code has
    something meaningful to clean (nulls, duplicate rows, inconsistent casing,
    stray whitespace, out-of-range values) — mirrors real regulatory data
    coming from disparate bank submission formats."""
    for fname, cols_to_null in [
        ("deposits.csv", ["no_of_accounts"]),
        ("loans.csv", ["interest_rate_pct"]),
        ("npa_reports.csv", ["provision_coverage_ratio_pct"]),
    ]:
        path = OUT_DIR / fname
        df = pd.read_csv(path)
        n = len(df)
        idx_null = RNG.choice(n, size=max(1, n // 200), replace=False)
        for c in cols_to_null:
            df.loc[idx_null, c] = np.nan
        # duplicate a handful of rows
        dupes = df.sample(min(20, n), random_state=1)
        df = pd.concat([df, dupes], ignore_index=True)
        df.to_csv(path, index=False)

    # branch_master: mess up casing/whitespace in a few state names, one bad year
    path = OUT_DIR / "branch_master.csv"
    df = pd.read_csv(path)
    if len(df) > 5:
        df.loc[2, "state"] = "  maharashtra "
        df.loc[5, "state"] = "KARNATAKA"
        df.loc[7, "established_year"] = 1850  # implausible, for validation demo
    df.to_csv(path, index=False)


if __name__ == "__main__":
    main()
