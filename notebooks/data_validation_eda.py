"""
data_validation_eda.py
-----------------------
Quick data-quality + exploratory analysis report, run against the RAW
sources before cleaning (to document what the ETL's transform.py step
actually had to fix) and against the PROCESSED marts (to sanity-check
the final output). Prints a plain-text report — designed to be pasted
into a policy note or copied into a Jupyter cell.

Run:  python notebooks/data_validation_eda.py
"""

import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT))

RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"


def section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def profile(df, name):
    print(f"\n--- {name} ---")
    print(f"rows={len(df):,}  cols={df.shape[1]}  duplicates={df.duplicated().sum()}")
    nulls = df.isna().sum()
    nulls = nulls[nulls > 0]
    if len(nulls):
        print("nulls per column:")
        print(nulls.to_string())
    else:
        print("no nulls")


def main():
    section("RAW SOURCE PROFILE (before cleaning)")
    for f in ["branch_master", "deposits", "loans", "npa_reports"]:
        df = pd.read_csv(RAW / f"{f}.csv")
        profile(df, f)

    section("PROCESSED MART PROFILE (after ETL)")
    if not (PROCESSED / "deposit_mart.csv").exists():
        print("Processed data not found — run `python -m etl.pipeline` first.")
        return

    for f in ["branch_master_clean", "deposit_mart", "loan_mart", "npa_mart", "supervision_summary"]:
        df = pd.read_csv(PROCESSED / f"{f}.csv")
        profile(df, f)

    section("KEY POLICY METRICS SNAPSHOT")
    npa = pd.read_csv(PROCESSED / "npa_mart.csv")
    latest_q = npa["quarter"].max()
    latest = npa[npa["quarter"] == latest_q]
    print(f"Latest quarter: {latest_q}")
    print(f"Avg Gross NPA %: {latest['gross_npa_pct'].mean():.2f}")
    print(f"High-risk branches: {(latest['npa_risk_flag'] == 'High Risk').sum()} "
          f"of {len(latest)} ({100*(latest['npa_risk_flag']=='High Risk').mean():.1f}%)")

    loans = pd.read_csv(PROCESSED / "loan_mart.csv")
    psl_share = 100 * loans.loc[loans["priority_sector_flag"], "sanctioned_amount_lakh"].sum() / \
        loans["sanctioned_amount_lakh"].sum()
    print(f"Overall Priority Sector Lending share: {psl_share:.2f}% "
          f"(RBI benchmark: 40%)")


if __name__ == "__main__":
    main()
