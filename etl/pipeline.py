"""
pipeline.py
-----------
Orchestrates the full Extract -> Transform -> Load run.

Usage:
    python -m etl.pipeline
    (run from the project root so relative imports resolve)
"""

import logging
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from etl import extract, transform, load  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def run():
    logger.info("=" * 70)
    logger.info("RBI BANKING ANALYTICS PLATFORM — ETL PIPELINE START")
    logger.info("=" * 70)

    # ---- EXTRACT ----
    logger.info("[1/3] EXTRACT")
    raw = extract.extract_all()

    # ---- TRANSFORM ----
    logger.info("[2/3] TRANSFORM")
    branch_clean = transform.clean_branch_master(raw["branch_master"])
    deposits_clean = transform.clean_deposits(raw["deposits"])
    loans_clean = transform.clean_loans(raw["loans"])
    npa_clean = transform.clean_npa(raw["npa_reports"])

    deposit_mart = transform.build_deposit_mart(branch_clean, deposits_clean)
    loan_mart = transform.build_loan_mart(branch_clean, loans_clean)
    npa_mart = transform.build_npa_mart(branch_clean, npa_clean)
    supervision_summary = transform.build_supervision_summary(deposit_mart, loan_mart, npa_mart)

    # ---- LOAD ----
    logger.info("[3/3] LOAD")
    processed = {
        "branch_master_clean": branch_clean,
        "deposit_mart": deposit_mart,
        "loan_mart": loan_mart,
        "npa_mart": npa_mart,
        "supervision_summary": supervision_summary,
    }
    for name, df in processed.items():
        load.load_to_csv(name, df)

    load.load_to_sqlite(processed)

    logger.info("=" * 70)
    logger.info("PIPELINE COMPLETE. Processed files in /data/processed, "
                "queryable DB at /data/rbi_banking.db")
    logger.info("=" * 70)
    return processed


if __name__ == "__main__":
    run()
