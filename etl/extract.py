"""
extract.py
----------
Extraction layer of the ETL pipeline.

Responsible ONLY for pulling raw data from each source into memory as
pandas DataFrames. No cleaning or business logic happens here — that is
deliberately isolated in transform.py so each stage can be tested,
logged and re-run independently (a standard ETL separation-of-concerns
pattern used in production data-engineering pipelines).
"""

import logging
from pathlib import Path
import pandas as pd

logger = logging.getLogger(__name__)

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

SOURCE_FILES = {
    "branch_master": RAW_DIR / "branch_master.csv",
    "deposits": RAW_DIR / "deposits.csv",
    "loans": RAW_DIR / "loans.csv",
    "npa_reports": RAW_DIR / "npa_reports.csv",
}


def extract_source(name: str) -> pd.DataFrame:
    """Extract a single named source into a DataFrame."""
    if name not in SOURCE_FILES:
        raise ValueError(f"Unknown source '{name}'. Valid sources: {list(SOURCE_FILES)}")

    path = SOURCE_FILES[name]
    if not path.exists():
        raise FileNotFoundError(
            f"Source file not found: {path}. "
            f"Run `python data/generate_sample_data.py` first, or drop your own "
            f"CSV with the same schema into data/raw/."
        )

    logger.info("Extracting source '%s' from %s", name, path)
    df = pd.read_csv(path)
    logger.info("  -> %s rows, %s columns extracted", len(df), df.shape[1])
    return df


def extract_all() -> dict:
    """Extract every registered source. Returns {source_name: DataFrame}."""
    return {name: extract_source(name) for name in SOURCE_FILES}
