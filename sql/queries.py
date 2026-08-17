"""
Parameterized SQL queries against the consolidated sales warehouse. Used by
both the Excel report generator and the dashboard, so the same bound-param
queries back every deliverable -- no ad-hoc string-built SQL anywhere.

Run directly for a quick manual check:
    python sql/queries.py
"""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text

ROOT = Path(__file__).parent.parent


def get_engine():
    db_url = os.environ.get("DATABASE_URL")
    if not db_url:
        db_url = f"sqlite:///{ROOT / 'data' / 'processed' / 'sales.db'}"
    return create_engine(db_url)


def target_vs_actual(engine, region: str | None = None, start_week: str | None = None, end_week: str | None = None) -> pd.DataFrame:
    """Weekly actual vs. target revenue, optionally filtered by region and date range."""
    query = """
        SELECT
            a.region,
            a.product_line,
            a.week_ending,
            SUM(a.revenue)  AS actual_revenue,
            MAX(t.target_revenue) AS target_revenue
        FROM sales_actuals a
        JOIN sales_targets t
          ON a.region = t.region AND a.product_line = t.product_line AND a.week_ending = t.week_ending
        WHERE (:region IS NULL OR a.region = :region)
          AND (:start_week IS NULL OR a.week_ending >= :start_week)
          AND (:end_week IS NULL OR a.week_ending <= :end_week)
        GROUP BY a.region, a.product_line, a.week_ending
        ORDER BY a.week_ending
    """
    params = {"region": region, "start_week": start_week, "end_week": end_week}
    return pd.read_sql(text(query), engine, params=params)


def regional_summary(engine, min_week: str | None = None) -> pd.DataFrame:
    """Region-level actual vs target totals and attainment %."""
    query = """
        SELECT
            a.region,
            SUM(a.revenue)         AS actual_revenue,
            SUM(t.target_revenue)  AS target_revenue
        FROM sales_actuals a
        JOIN sales_targets t
          ON a.region = t.region AND a.product_line = t.product_line AND a.week_ending = t.week_ending
        WHERE (:min_week IS NULL OR a.week_ending >= :min_week)
        GROUP BY a.region
        ORDER BY actual_revenue DESC
    """
    df = pd.read_sql(text(query), engine, params={"min_week": min_week})
    df["attainment_pct"] = (df["actual_revenue"] / df["target_revenue"] * 100).round(1)
    return df


def weeks_missed_target(engine, region: str) -> int:
    """Parameterized count of weeks a given region missed its combined target."""
    query = """
        SELECT a.week_ending, SUM(a.revenue) AS actual_revenue, SUM(t.target_revenue) AS target_revenue
        FROM sales_actuals a
        JOIN sales_targets t
          ON a.region = t.region AND a.product_line = t.product_line AND a.week_ending = t.week_ending
        WHERE a.region = :region
        GROUP BY a.week_ending
    """
    df = pd.read_sql(text(query), engine, params={"region": region})
    return int((df["actual_revenue"] < df["target_revenue"]).sum())


if __name__ == "__main__":
    engine = get_engine()
    summary = regional_summary(engine)
    print("Regional attainment (all weeks):")
    print(summary.to_string(index=False))

    worst_region = summary.sort_values("attainment_pct").iloc[0]["region"]
    missed = weeks_missed_target(engine, worst_region)
    print(f"\n{worst_region} missed its weekly target in {missed} of 52 weeks "
          f"(parameterized query, region='{worst_region}')")
