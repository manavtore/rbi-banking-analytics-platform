"""
transform.py
------------
Cleaning, validation and integration layer.

This is the heart of the "data cleaning, validation and integrating
large multi-source datasets" requirement in the job profile. Every
function does ONE clearly-named job and returns a DataFrame, so the
pipeline stays composable and unit-testable.
"""

import logging
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

VALID_STATES = {
    "Maharashtra", "Uttar Pradesh", "Karnataka", "Tamil Nadu", "West Bengal",
    "Gujarat", "Rajasthan", "Delhi", "Punjab", "Kerala", "Bihar", "Telangana",
    "Madhya Pradesh", "Odisha", "Assam",
}


# ---------------------------------------------------------------------------
# Individual cleaning functions (one per source)
# ---------------------------------------------------------------------------

def clean_branch_master(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    before = len(df)

    # Standardise text fields: strip whitespace, fix casing
    df["state"] = df["state"].astype(str).str.strip().str.title()
    df["bank_name"] = df["bank_name"].astype(str).str.strip()

    # Validate against known state list; flag rather than silently drop
    bad_states = ~df["state"].isin(VALID_STATES)
    if bad_states.any():
        logger.warning("  branch_master: %d rows had unrecognised state values after cleaning: %s",
                        bad_states.sum(), df.loc[bad_states, "state"].unique().tolist())

    # Validate established_year is plausible (RBI-regulated banking began post-1935 / RRBs post-1975)
    invalid_year = (df["established_year"] < 1900) | (df["established_year"] > pd.Timestamp.now().year)
    if invalid_year.any():
        logger.warning("  branch_master: %d rows have implausible established_year -> set to NaN",
                        invalid_year.sum())
        df.loc[invalid_year, "established_year"] = np.nan

    # Deduplicate on branch_id (primary key)
    df = df.drop_duplicates(subset=["branch_id"])

    logger.info("  branch_master cleaned: %d -> %d rows", before, len(df))
    return df


def clean_deposits(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    before = len(df)

    df = df.drop_duplicates()
    df["report_month"] = pd.to_datetime(df["report_month"], errors="coerce")

    # Impute missing account counts with branch-level median (robust to outliers)
    df["no_of_accounts"] = df.groupby("branch_id")["no_of_accounts"].transform(
        lambda s: s.fillna(s.median())
    )
    df["no_of_accounts"] = df["no_of_accounts"].fillna(df["no_of_accounts"].median()).astype(int)

    # Sanity check: total should equal casa + term (recompute to guarantee consistency)
    df["total_deposits_cr"] = (df["casa_deposits_cr"] + df["term_deposits_cr"]).round(2)

    # Drop rows with negative / impossible values
    invalid = (df["casa_deposits_cr"] < 0) | (df["term_deposits_cr"] < 0)
    if invalid.any():
        logger.warning("  deposits: dropping %d rows with negative deposit values", invalid.sum())
        df = df[~invalid]

    logger.info("  deposits cleaned: %d -> %d rows", before, len(df))
    return df


def clean_loans(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    before = len(df)

    df = df.drop_duplicates(subset=["loan_id"])
    df["sanction_month"] = pd.to_datetime(df["sanction_month"], errors="coerce")

    # Impute missing interest rate with sector-level median
    df["interest_rate_pct"] = df.groupby("sector")["interest_rate_pct"].transform(
        lambda s: s.fillna(s.median())
    )

    # Disbursed amount can never exceed sanctioned amount -> cap it
    over_disbursed = df["disbursed_amount_lakh"] > df["sanctioned_amount_lakh"]
    if over_disbursed.any():
        logger.warning("  loans: capping %d rows where disbursed > sanctioned", over_disbursed.sum())
        df.loc[over_disbursed, "disbursed_amount_lakh"] = df.loc[over_disbursed, "sanctioned_amount_lakh"]

    df["priority_sector_flag"] = df["priority_sector_flag"].astype(bool)

    logger.info("  loans cleaned: %d -> %d rows", before, len(df))
    return df


def clean_npa(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    before = len(df)

    df = df.drop_duplicates()

    df["provision_coverage_ratio_pct"] = df.groupby("branch_id")["provision_coverage_ratio_pct"].transform(
        lambda s: s.fillna(s.median())
    )
    df["provision_coverage_ratio_pct"] = df["provision_coverage_ratio_pct"].fillna(
        df["provision_coverage_ratio_pct"].median()
    )

    # Net NPA % can never exceed Gross NPA % by definition -> clip
    bad = df["net_npa_pct"] > df["gross_npa_pct"]
    if bad.any():
        logger.warning("  npa_reports: clipping %d rows where net NPA%% > gross NPA%%", bad.sum())
        df.loc[bad, "net_npa_pct"] = df.loc[bad, "gross_npa_pct"]

    logger.info("  npa_reports cleaned: %d -> %d rows", before, len(df))
    return df


# ---------------------------------------------------------------------------
# Integration: join multi-source datasets into analysis-ready marts
# ---------------------------------------------------------------------------

def build_deposit_mart(branch_df, deposits_df) -> pd.DataFrame:
    """Wide, analysis-ready mart combining branch attributes with deposit trends."""
    mart = deposits_df.merge(branch_df, on="branch_id", how="left")
    mart["report_month"] = pd.to_datetime(mart["report_month"])
    mart["quarter"] = mart["report_month"].dt.to_period("Q").astype(str)
    mart["year"] = mart["report_month"].dt.year
    return mart


def build_loan_mart(branch_df, loans_df) -> pd.DataFrame:
    mart = loans_df.merge(branch_df, on="branch_id", how="left")
    mart["sanction_month"] = pd.to_datetime(mart["sanction_month"])
    mart["quarter"] = mart["sanction_month"].dt.to_period("Q").astype(str)
    return mart


def build_npa_mart(branch_df, npa_df) -> pd.DataFrame:
    mart = npa_df.merge(branch_df, on="branch_id", how="left")

    # Flag branches that breach RBI's informal supervisory comfort threshold on Gross NPA
    mart["npa_risk_flag"] = pd.cut(
        mart["gross_npa_pct"],
        bins=[-0.01, 3, 6, 100],
        labels=["Low Risk", "Watch", "High Risk"],
    )
    return mart


def build_supervision_summary(deposit_mart, loan_mart, npa_mart) -> pd.DataFrame:
    """
    Final integrated, bank-type x state level summary — the kind of rolled-up
    table a Department of Supervision analyst would actually present in a
    policy note or feed into a Power BI drill-through dashboard.
    """
    dep_agg = (
        deposit_mart.groupby(["bank_type", "state"], observed=True)
        .agg(total_deposits_cr=("total_deposits_cr", "sum"),
             avg_accounts=("no_of_accounts", "mean"))
        .reset_index()
    )

    loan_agg = (
        loan_mart.groupby(["bank_type", "state"], observed=True)
        .agg(total_sanctioned_lakh=("sanctioned_amount_lakh", "sum"),
             total_disbursed_lakh=("disbursed_amount_lakh", "sum"),
             avg_interest_rate=("interest_rate_pct", "mean"),
             priority_sector_share=("priority_sector_flag", "mean"))
        .reset_index()
    )

    npa_agg = (
        npa_mart.groupby(["bank_type", "state"], observed=True)
        .agg(avg_gross_npa_pct=("gross_npa_pct", "mean"),
             avg_net_npa_pct=("net_npa_pct", "mean"),
             avg_pcr_pct=("provision_coverage_ratio_pct", "mean"))
        .reset_index()
    )

    summary = dep_agg.merge(loan_agg, on=["bank_type", "state"], how="outer")
    summary = summary.merge(npa_agg, on=["bank_type", "state"], how="outer")
    summary["priority_sector_share"] = (summary["priority_sector_share"] * 100).round(2)
    return summary.round(2)
