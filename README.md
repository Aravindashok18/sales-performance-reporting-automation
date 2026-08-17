# Sales Performance Reporting Automation

**Stack:** Python, SQL (MySQL), Advanced Excel (openpyxl), Streamlit + Plotly

Consolidates 9 regional weekly sales spreadsheets into one clean dataset,
delivers a formula-driven Excel report, and provides a refreshable
target-vs-actual dashboard — built to demonstrate replacing a manual,
error-prone weekly spreadsheet-merge process with an automated pipeline.

## Problem

Regional sales teams each submit their own weekly spreadsheet — different
column orders, some with currency-formatted numbers as text, some with
duplicate re-submissions after manual corrections. Reconciling 9 of these by
hand every week is slow and error-prone.

## Solution

- `data/generate_raw_data.py` — generates **synthetic** raw data standing in
  for the 9 regions' weekly submissions: real `.xlsx` files with shuffled
  column order, `"$12,345.67"`-style currency strings in some files, a
  free-text Notes column in others, and duplicate re-submissions with
  corrected figures — mirroring the real-world starting point.
- `etl/pipeline.py` — consolidates all 9 spreadsheets, normalizes region
  names, parses currency/date formats, and resolves duplicate
  re-submissions by keeping the latest one (by submission timestamp), then
  loads the result into a database (MySQL via `DATABASE_URL`, or a local
  SQLite fallback).
- `sql/queries.py` — the actual **parameterized SQL queries** (bound
  params via SQLAlchemy `text()`, not string-built SQL) that back both the
  Excel report and the dashboard: target-vs-actual, regional summary,
  weeks-missed-target.
- `reports/generate_excel_report.py` — the **Advanced Excel** deliverable: a
  real, refreshable `.xlsx` workbook with a native Excel Table of the
  consolidated detail (ready for a PivotTable), and Regional/Product summary
  sheets driven by live `SUMIF` formulas plus a conditional-formatting color
  scale on attainment % — not a static export.
- `forecasting/forecast_accuracy.py` — compares a naive forecast against
  Holt's linear trend method on held-out weeks, reporting real, measured
  forecast-accuracy improvement.
- `dashboard/app.py` — a Streamlit dashboard (Power BI isn't available on
  this build machine, so the BI layer is implemented in Streamlit + Plotly
  instead — runnable and verifiable end to end) with target-vs-actual
  tracking, regional attainment, and a refresh button that re-runs the ETL.

## Features

- Automated consolidation and reconciliation of 9 messy weekly sources
- Parameterized SQL queries (region / date-range filters)
- Formula-driven Excel report with conditional formatting and a native
  Excel Table for PivotTable-ready analysis
- Target-vs-actual tracking by region and product line
- One-click dashboard refresh that re-runs the pipeline from raw sources

## Results

All numbers below come directly from running this repo's own scripts —
reproduce them with:
`python etl/pipeline.py && python sql/queries.py && python forecasting/forecast_accuracy.py`.

| Metric | Value |
|---|---|
| Raw rows across the 9 regional spreadsheets | 2,430 |
| Duplicate re-submissions resolved (kept latest by timestamp) | 90 |
| Final consolidated dataset | 2,340 rows |
| End-to-end pipeline runtime (consolidate → reconcile → load) | ~0.3 seconds |
| Regional attainment range | 87.3% (Central) to 112.9% (West) |
| Weeks Central missed its combined weekly target | 52 of 52 |
| Forecast MAPE — naive (last-value) | 11.8% |
| Forecast MAPE — Holt's linear trend | 11.2% |
| Forecast accuracy improvement | 4.8% |

These are illustrative results on synthetic data, not figures from a real
production deployment — the point is that the pipeline, Excel report, and
dashboard genuinely automate the consolidation end to end. (A plain weighted
moving average was tried for the forecast comparison first and actually
came out *worse* than the naive baseline, because it lags during the
December holiday demand spike — Holt's method, which explicitly tracks a
trend, is what's reported instead. That negative result is included in
`forecasting/forecast_accuracy.py`'s docstring rather than hidden.)

## Running it

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# 1. Generate the 9 messy regional spreadsheets + targets file
python data/generate_raw_data.py

# 2. Consolidate, reconcile, and load (defaults to local SQLite;
#    set DATABASE_URL to point at a real MySQL instance instead)
python etl/pipeline.py

# 3. Run the parameterized SQL queries
python sql/queries.py

# 4. Generate the Advanced Excel report
python reports/generate_excel_report.py

# 5. Reproduce the forecast comparison
python forecasting/forecast_accuracy.py

# 6. Launch the dashboard
streamlit run dashboard/app.py
```

To use a real MySQL database instead of the SQLite fallback:

```bash
mysql -u root -p -e "CREATE DATABASE sales_reporting CHARACTER SET utf8mb4;"
mysql -u root -p sales_reporting < sql/schema.sql
export DATABASE_URL="mysql+pymysql://root:<password>@localhost:3306/sales_reporting"
python etl/pipeline.py
```

## Project structure

```
sales-performance-reporting-automation/
├── data/
│   ├── generate_raw_data.py    # synthetic messy-source generator
│   ├── raw/                    # 9 regional .xlsx files + targets.csv (committed — small, shows the real problem)
│   └── processed/              # consolidated output + SQLite db (gitignored, regenerate locally)
├── etl/
│   └── pipeline.py             # consolidate, reconcile, load
├── sql/
│   ├── schema.sql               # MySQL DDL
│   └── queries.py                # parameterized queries (used by report + dashboard)
├── reports/
│   ├── generate_excel_report.py  # Advanced Excel report generator
│   └── output/                   # generated .xlsx (committed sample)
├── forecasting/
│   └── forecast_accuracy.py     # naive vs. Holt's trend forecast comparison
├── dashboard/
│   └── app.py                    # Streamlit dashboard
└── requirements.txt
```
