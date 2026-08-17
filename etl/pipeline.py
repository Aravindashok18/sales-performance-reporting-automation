"""
Consolidates the 9 regional weekly sales spreadsheets (each with its own
column order, currency formatting, and date format) plus the central
targets file into one clean, reconciled table, and loads it into a
database.

Reconciliation handled here:
  - normalizes region names (e.g. "NE", "Northeast" -> "North-East")
  - parses currency-formatted revenue strings
  - parses the "Week of <date>" text format some files use
  - resolves duplicate re-submissions by keeping the latest submitted_at
    per (region, week_ending, product_line, sales_rep)
  - drops the free-text Notes column (kept only as a correction flag)

Run:
    python etl/pipeline.py
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine

ROOT = Path(__file__).parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

REGION_CANONICAL = {
    "north": "North", "south": "South", "east": "East", "west": "West", "central": "Central",
    "north-east": "North-East", "northeast": "North-East", "ne": "North-East",
    "north-west": "North-West", "northwest": "North-West", "nw": "North-West",
    "south-east": "South-East", "southeast": "South-East", "se": "South-East",
    "south-west": "South-West", "southwest": "South-West", "sw": "South-West",
}


def _clean_region(value: str) -> str:
    return REGION_CANONICAL.get(str(value).strip().lower(), str(value).strip())


def _clean_revenue(value) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    digits = re.sub(r"[^\d.]", "", str(value))
    return float(digits) if digits else 0.0


def _clean_week_ending(value) -> pd.Timestamp:
    if isinstance(value, str) and value.startswith("Week of"):
        return pd.to_datetime(value.replace("Week of ", ""), format="%b %d, %Y")
    return pd.to_datetime(value)


def load_regional_files() -> pd.DataFrame:
    frames = []
    for path in sorted(RAW_DIR.glob("*_weekly_sales.xlsx")):
        df = pd.read_excel(path)
        if "notes" not in df.columns:
            df["notes"] = ""
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def reconcile(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = df.copy()
    df["region"] = df["region"].map(_clean_region)
    df["revenue"] = df["revenue"].map(_clean_revenue)
    df["week_ending"] = df["week_ending"].map(_clean_week_ending)
    df["submitted_at"] = pd.to_datetime(df["submitted_at"])
    df["is_corrected"] = df["notes"].fillna("").str.len() > 0

    before = len(df)
    key = ["region", "week_ending", "product_line", "sales_rep"]
    df = df.sort_values("submitted_at").drop_duplicates(subset=key, keep="last")
    after = len(df)

    df = df.drop(columns=["notes"])
    stats = {"rows_before_reconcile": before, "duplicate_resubmissions_resolved": before - after, "rows_final": after}
    return df, stats


def load_targets() -> pd.DataFrame:
    df = pd.read_csv(RAW_DIR / "targets.csv", parse_dates=["week_ending"])
    return df


def load_to_database(sales: pd.DataFrame, targets: pd.DataFrame) -> str:
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        sqlite_path = PROCESSED_DIR / "sales.db"
        db_url = f"sqlite:///{sqlite_path}"
        print(f"DATABASE_URL not set -> using local SQLite fallback: {sqlite_path}")
    engine = create_engine(db_url)
    sales.to_sql("sales_actuals", engine, if_exists="replace", index=False)
    targets.to_sql("sales_targets", engine, if_exists="replace", index=False)
    return db_url


def main():
    start = time.time()

    raw = load_regional_files()
    print(f"Loaded {len(raw):,} raw rows from {len(list(RAW_DIR.glob('*_weekly_sales.xlsx')))} regional spreadsheets")

    reconciled, stats = reconcile(raw)
    print(f"Resolved {stats['duplicate_resubmissions_resolved']:,} duplicate re-submissions "
          f"(kept latest by submitted_at)")
    print(f"Final consolidated dataset: {stats['rows_final']:,} rows")

    targets = load_targets()

    reconciled.to_csv(PROCESSED_DIR / "consolidated_actuals.csv", index=False)
    targets.to_csv(PROCESSED_DIR / "targets.csv", index=False)

    db_url = load_to_database(reconciled, targets)
    elapsed = time.time() - start
    print(f"Loaded into database ({db_url.split('://')[0]}) in {elapsed:.1f}s total pipeline runtime")

    return reconciled, targets, stats, elapsed


if __name__ == "__main__":
    main()
