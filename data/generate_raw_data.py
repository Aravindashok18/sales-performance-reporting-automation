"""
Synthetic data generator for the Sales Performance Reporting Automation
project.

Simulates the real-world starting point described in the README: 9 regional
teams each submitting their own weekly sales spreadsheet (inconsistent
column order/naming, currency-formatted numbers in some files, duplicate
re-submissions, a free-text Notes column) plus one centrally-maintained
targets file. etl/pipeline.py consolidates and reconciles these into one
clean table.

Run:
    python data/generate_raw_data.py
"""

import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

random.seed(11)

RAW_DIR = Path(__file__).parent / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

REGIONS = [
    "North", "South", "East", "West", "Central",
    "North-East", "North-West", "South-East", "South-West",
]
# Regional performance-vs-target bias baked in on purpose, so the
# target-vs-actual dashboard panel has a real story to tell.
REGION_PERFORMANCE_BIAS = {
    "North": 1.06, "South": 0.97, "East": 1.02, "West": 1.11, "Central": 0.88,
    "North-East": 1.00, "North-West": 0.93, "South-East": 1.04, "South-West": 0.90,
}
PRODUCT_LINES = ["Electronics", "Home & Kitchen", "Apparel", "Sports & Fitness", "Office Supplies"]
BASE_WEEKLY_TARGET = {
    "Electronics": 185000, "Home & Kitchen": 96000, "Apparel": 74000,
    "Sports & Fitness": 61000, "Office Supplies": 42000,
}
REPS_PER_REGION = 3
WEEK_START = date(2025, 1, 6)  # first Monday of FY2025
N_WEEKS = 52


def week_ending_dates():
    return [WEEK_START + timedelta(weeks=i) for i in range(N_WEEKS)]


def generate_targets():
    rows = []
    for region in REGIONS:
        for product in PRODUCT_LINES:
            for i, week in enumerate(week_ending_dates()):
                seasonal_growth = 1 + 0.004 * i  # slow ramp across the fiscal year
                holiday_bump = 1.35 if week.month == 12 and week.day >= 8 else 1.0
                target = round(BASE_WEEKLY_TARGET[product] * seasonal_growth * holiday_bump, -2)
                rows.append({
                    "region": region, "product_line": product,
                    "week_ending": week.isoformat(), "target_revenue": target,
                })
    df = pd.DataFrame(rows)
    path = RAW_DIR / "targets.csv"
    df.to_csv(path, index=False)
    print(f"  wrote {len(df):>6,} rows -> {path.name}")


def region_slug(region):
    return region.lower().replace("-", "_").replace(" ", "_")


def messy_region_name(region):
    variants = {
        "North": ["North", "north", " North"],
        "South": ["South", "south"],
        "East": ["East", " East"],
        "West": ["West", "west"],
        "Central": ["Central", "CENTRAL"],
        "North-East": ["North-East", "Northeast", "NE"],
        "North-West": ["North-West", "Northwest", "NW"],
        "South-East": ["South-East", "Southeast", "SE"],
        "South-West": ["South-West", "Southwest", "SW"],
    }[region]
    return random.choices(variants, weights=[0.75] + [0.25 / max(1, len(variants) - 1)] * (len(variants) - 1))[0]


def generate_region_file(region, seed_offset):
    random.seed(11 + seed_offset)
    reps = [f"{region[:2].upper()}-Rep{i}" for i in range(1, REPS_PER_REGION + 1)]
    bias = REGION_PERFORMANCE_BIAS[region]

    rows = []
    for week in week_ending_dates():
        for product in PRODUCT_LINES:
            week_idx = (week - WEEK_START).days // 7
            seasonal_growth = 1 + 0.004 * week_idx
            holiday_bump = 1.35 if week.month == 12 and week.day >= 8 else 1.0
            target = BASE_WEEKLY_TARGET[product] * seasonal_growth * holiday_bump

            noise = random.uniform(0.85, 1.15)
            actual_revenue = round(target * bias * noise, 2)
            units_sold = max(1, round(actual_revenue / random.uniform(35, 220)))
            rep = random.choice(reps)

            rows.append({
                "region": messy_region_name(region),
                "week_ending": week,
                "product_line": product,
                "sales_rep": rep,
                "units_sold": units_sold,
                "revenue": actual_revenue,
                "notes": "" if random.random() > 0.05 else "Manual correction applied",
                "submitted_at": pd.Timestamp(week) + pd.Timedelta(days=random.randint(1, 4), hours=random.randint(8, 18)),
            })

    df = pd.DataFrame(rows)

    # Re-submissions: a few rows get resubmitted later in the week with a
    # corrected revenue figure -- both versions land in the file, and the
    # ETL pipeline has to keep only the latest submission per row.
    resubmit_idx = df.sample(frac=0.04, random_state=seed_offset).index
    resubmits = df.loc[resubmit_idx].copy()
    resubmits["revenue"] = (resubmits["revenue"] * random.uniform(0.9, 1.1)).round(2)
    resubmits["submitted_at"] = resubmits["submitted_at"] + pd.Timedelta(days=1)
    resubmits["notes"] = "Manual correction applied"
    df = pd.concat([df, resubmits], ignore_index=True)
    df = df.sample(frac=1, random_state=seed_offset).reset_index(drop=True)  # shuffle row order

    # Per-file formatting quirks, as if each region built their own template.
    col_order = list(df.columns)
    if seed_offset % 3 == 0:
        random.shuffle(col_order)
        df = df[col_order]
    if seed_offset % 2 == 0:
        df["revenue"] = df["revenue"].map(lambda v: f"${v:,.2f}")
    if seed_offset % 4 != 0:
        df = df.drop(columns=["notes"])
    if seed_offset % 5 == 0:
        df["week_ending"] = df["week_ending"].apply(lambda d: d.strftime("Week of %b %d, %Y"))

    path = RAW_DIR / f"{region_slug(region)}_weekly_sales.xlsx"
    df.to_excel(path, index=False, engine="openpyxl")
    print(f"  wrote {len(df):>6,} rows -> {path.name}")


def main():
    print("Generating synthetic raw sales sources...")
    generate_targets()
    for i, region in enumerate(REGIONS, start=1):
        generate_region_file(region, seed_offset=i)


if __name__ == "__main__":
    main()
