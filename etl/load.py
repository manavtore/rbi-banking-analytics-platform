"""
load.py
-------
Loading layer: persists cleaned/integrated DataFrames to
  (a) CSV files under data/processed/  (for Power BI / Excel to consume directly)
  (b) a local SQLite database (rbi_banking.db) so the SQL analytics layer
      (see /sql) can be run and demonstrated without needing a real DB server.
"""

import logging
import sqlite3
from pathlib import Path
import pandas as pd

logger = logging.getLogger(__name__)

PROCESSED_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"
DB_PATH = Path(__file__).resolve().parent.parent / "data" / "rbi_banking.db"


def load_to_csv(name: str, df: pd.DataFrame) -> Path:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    out_path = PROCESSED_DIR / f"{name}.csv"
    df.to_csv(out_path, index=False)
    logger.info("Loaded '%s' -> %s (%d rows)", name, out_path, len(df))
    return out_path


def load_to_sqlite(tables: dict, db_path: Path = DB_PATH) -> None:
    """tables: {table_name: DataFrame}"""
    conn = sqlite3.connect(db_path)
    try:
        for name, df in tables.items():
            df.to_sql(name, conn, if_exists="replace", index=False)
            logger.info("Loaded table '%s' into SQLite (%d rows)", name, len(df))
    finally:
        conn.close()
    logger.info("SQLite database ready at %s", db_path)
