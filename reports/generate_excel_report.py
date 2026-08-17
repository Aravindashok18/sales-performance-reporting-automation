"""
Generates the "Advanced Excel" weekly sales report: a real, refreshable
.xlsx workbook (not just an image/PDF export) with:
  - a "Weekly Detail" sheet holding consolidated data as a native Excel
    Table (ready for the recipient to build their own PivotTable on)
  - "Regional Summary" and "Product Summary" sheets that compute
    attainment via live SUMIFS formulas against the Weekly Detail table,
    so the report recalculates itself if the detail rows are refreshed
  - conditional formatting (color scale) on attainment %, currency number
    formats, frozen header rows, and autofilters

Run:
    python reports/generate_excel_report.py
"""

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

ROOT = Path(__file__).parent.parent
CONSOLIDATED_CSV = ROOT / "data" / "processed" / "consolidated_actuals.csv"
TARGETS_CSV = ROOT / "data" / "processed" / "targets.csv"
OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)


def build_weekly_detail() -> pd.DataFrame:
    actuals = pd.read_csv(CONSOLIDATED_CSV, parse_dates=["week_ending"])
    targets = pd.read_csv(TARGETS_CSV, parse_dates=["week_ending"])

    weekly = (
        actuals.groupby(["region", "product_line", "week_ending"])
        .agg(actual_revenue=("revenue", "sum"), units_sold=("units_sold", "sum"))
        .reset_index()
    )
    merged = weekly.merge(targets, on=["region", "product_line", "week_ending"], how="left")
    merged["week_ending"] = merged["week_ending"].dt.date
    return merged[["region", "product_line", "week_ending", "units_sold", "actual_revenue", "target_revenue"]]


def style_header(ws, n_cols):
    for col in range(1, n_cols + 1):
        cell = ws.cell(row=1, column=col)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
    ws.freeze_panes = "A2"


def autosize_columns(ws, df):
    for i, col in enumerate(df.columns, start=1):
        width = max(len(str(col)), df[col].astype(str).map(len).max() if len(df) else 0) + 2
        ws.column_dimensions[get_column_letter(i)].width = min(width, 28)


def write_weekly_detail(wb, df):
    ws = wb.create_sheet("Weekly Detail")
    ws.append(list(df.columns))
    for row in df.itertuples(index=False):
        ws.append(list(row))
    style_header(ws, len(df.columns))
    autosize_columns(ws, df)

    n_rows = len(df) + 1
    last_col = get_column_letter(len(df.columns))
    table = Table(displayName="WeeklyDetail", ref=f"A1:{last_col}{n_rows}")
    table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium9", showRowStripes=True)
    ws.add_table(table)

    for col_name in ("actual_revenue", "target_revenue"):
        col_idx = list(df.columns).index(col_name) + 1
        for r in range(2, n_rows + 1):
            ws.cell(row=r, column=col_idx).number_format = "$#,##0"
    return ws


def write_summary_sheet(wb, sheet_name, group_col, group_values):
    """Summary sheet driven entirely by live SUMIFS formulas against Weekly Detail."""
    ws = wb.create_sheet(sheet_name)
    headers = [group_col, "Actual Revenue", "Target Revenue", "Attainment %"]
    ws.append(headers)
    style_header(ws, len(headers))

    group_col_letter = {"region": "A", "product_line": "B"}[group_col]

    for i, value in enumerate(group_values, start=2):
        ws.cell(row=i, column=1, value=value)
        actual_formula = f"=SUMIF('Weekly Detail'!{group_col_letter}:{group_col_letter},A{i},'Weekly Detail'!E:E)"
        target_formula = f"=SUMIF('Weekly Detail'!{group_col_letter}:{group_col_letter},A{i},'Weekly Detail'!F:F)"
        ws.cell(row=i, column=2, value=actual_formula).number_format = "$#,##0"
        ws.cell(row=i, column=3, value=target_formula).number_format = "$#,##0"
        ws.cell(row=i, column=4, value=f"=B{i}/C{i}").number_format = "0.0%"

    last_row = len(group_values) + 1
    color_rule = ColorScaleRule(
        start_type="min", start_color="F8696B",
        mid_type="num", mid_value=1, mid_color="FFEB84",
        end_type="max", end_color="63BE7B",
    )
    ws.conditional_formatting.add(f"D2:D{last_row}", color_rule)
    for col, width in zip("ABCD", [16, 18, 18, 14]):
        ws.column_dimensions[col].width = width
    return ws


def main():
    weekly_detail = build_weekly_detail()

    wb = Workbook()
    wb.remove(wb.active)

    # Summary sheets first (so they're the tabs a reader sees first), formulas
    # reference 'Weekly Detail' by name regardless of tab order.
    write_summary_sheet(wb, "Regional Summary", "region", sorted(weekly_detail["region"].unique()))
    write_summary_sheet(wb, "Product Summary", "product_line", sorted(weekly_detail["product_line"].unique()))
    write_weekly_detail(wb, weekly_detail)

    out_path = OUTPUT_DIR / "weekly_sales_report.xlsx"
    wb.save(out_path)
    print(f"Wrote {out_path.relative_to(ROOT)} "
          f"({len(weekly_detail):,} detail rows, formula-driven Regional/Product summary sheets)")


if __name__ == "__main__":
    main()
