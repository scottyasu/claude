"""Excel output generation with openpyxl formatting."""

from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, numbers
from openpyxl.utils import get_column_letter


HEADER_FILL = PatternFill(start_color="D9D9D9", end_color="D9D9D9", fill_type="solid")
HEADER_FONT = Font(bold=True)
MONEY_FMT = '#,##0.00'
QTY_FMT = '#,##0'
MOS_FMT = '0.0'
PCT_FMT = '0%'


def _auto_width(ws):
    """Auto-fit column widths based on content."""
    for col_idx in range(1, ws.max_column + 1):
        max_len = 0
        col_letter = get_column_letter(col_idx)
        for row in ws.iter_rows(min_col=col_idx, max_col=col_idx):
            for cell in row:
                if cell.value is not None:
                    max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = min(max_len + 3, 40)


def _write_header_row(ws, row, headers):
    """Write a styled header row."""
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=row, column=col_idx, value=header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center")


def _format_column(ws, col_idx, fmt, start_row=2):
    """Apply number format to an entire column starting from start_row."""
    for row in range(start_row, ws.max_row + 1):
        cell = ws.cell(row=row, column=col_idx)
        cell.number_format = fmt


def write_summary_sheet(
    ws,
    group_summary: pd.DataFrame,
    revenue_forecasts: dict,
    key_dates: dict,
    manual_overrides: dict,
    manual_orders: pd.DataFrame,
):
    """Write the Summary sheet."""
    ws.title = "Summary"

    headers = [
        "Product Group", "30D Sales (Raw)", "30D Sales (Adj)",
        "Current Stock", "Current MOS", "FUT Stock", "FUT MOS",
        "US Order Qty", "INTL Order Qty",
        "US Order $", "INTL Order $", "Total Order $",
        "Scaling Factor",
    ]
    _write_header_row(ws, 1, headers)

    row = 2
    for _, g in group_summary.iterrows():
        ws.cell(row=row, column=1, value=g["product_group"])
        ws.cell(row=row, column=2, value=int(g["raw_30d"]))
        ws.cell(row=row, column=3, value=int(g["adjusted_30d"]))
        ws.cell(row=row, column=4, value=int(g["current_stock"]))
        ws.cell(row=row, column=5, value=round(g["current_mos"], 1))
        ws.cell(row=row, column=6, value=int(g["fut_stock"]))
        ws.cell(row=row, column=7, value=round(g["fut_mos"], 1))
        ws.cell(row=row, column=8, value=int(g["us_qty"]))
        ws.cell(row=row, column=9, value=int(g["intl_qty"]))
        ws.cell(row=row, column=10, value=round(g["us_amount"], 2))
        ws.cell(row=row, column=11, value=round(g["intl_amount"], 2))
        ws.cell(row=row, column=12, value=round(g["total_order_amount"], 2))
        ws.cell(row=row, column=13, value=g["scaling_factor"])
        row += 1

    # Add manual override group totals
    if manual_overrides and not manual_orders.empty:
        for group, info in manual_overrides.items():
            grp_df = manual_orders[manual_orders["product_group"] == group]
            ws.cell(row=row, column=1, value=f"{group} (Manual)")
            ws.cell(row=row, column=8, value=int(grp_df["us_qty"].sum()))
            ws.cell(row=row, column=9, value=int(grp_df["intl_qty"].sum()))
            ws.cell(row=row, column=10, value=round(grp_df["us_amount"].sum(), 2))
            ws.cell(row=row, column=11, value=round(grp_df["intl_amount"].sum(), 2))
            ws.cell(row=row, column=12, value=round(grp_df["total_amount"].sum(), 2))
            row += 1

    # Totals row
    row += 1
    ws.cell(row=row, column=1, value="TOTAL").font = HEADER_FONT

    total_us_qty = int(group_summary["us_qty"].sum())
    total_intl_qty = int(group_summary["intl_qty"].sum())
    total_us_amt = group_summary["us_amount"].sum()
    total_intl_amt = group_summary["intl_amount"].sum()
    total_amt = group_summary["total_order_amount"].sum()

    if not manual_orders.empty:
        total_us_qty += int(manual_orders["us_qty"].sum())
        total_intl_qty += int(manual_orders["intl_qty"].sum())
        total_us_amt += manual_orders["us_amount"].sum()
        total_intl_amt += manual_orders["intl_amount"].sum()
        total_amt += manual_orders["total_amount"].sum()

    ws.cell(row=row, column=8, value=total_us_qty)
    ws.cell(row=row, column=9, value=total_intl_qty)
    ws.cell(row=row, column=10, value=round(total_us_amt, 2))
    ws.cell(row=row, column=11, value=round(total_intl_amt, 2))
    ws.cell(row=row, column=12, value=round(total_amt, 2))

    # Format money columns
    for col_idx in [10, 11, 12]:
        _format_column(ws, col_idx, MONEY_FMT)
    for col_idx in [2, 3, 4, 6, 8, 9]:
        _format_column(ws, col_idx, QTY_FMT)
    for col_idx in [5, 7]:
        _format_column(ws, col_idx, MOS_FMT)

    # Revenue and dates section
    row += 3
    ws.cell(row=row, column=1, value="REVENUE FORECASTS").font = HEADER_FONT
    row += 1
    ws.cell(row=row, column=1, value="Month 1")
    ws.cell(row=row, column=2, value=revenue_forecasts["month1"])
    ws.cell(row=row, column=2).number_format = MONEY_FMT
    row += 1
    ws.cell(row=row, column=1, value="Month 2")
    ws.cell(row=row, column=2, value=revenue_forecasts["month2"])
    ws.cell(row=row, column=2).number_format = MONEY_FMT
    row += 1
    ws.cell(row=row, column=1, value="Month 3")
    ws.cell(row=row, column=2, value=revenue_forecasts["month3"])
    ws.cell(row=row, column=2).number_format = MONEY_FMT
    row += 1
    ws.cell(row=row, column=1, value="Month 4")
    ws.cell(row=row, column=2, value=revenue_forecasts["month4"])
    ws.cell(row=row, column=2).number_format = MONEY_FMT
    row += 1
    ws.cell(row=row, column=1, value=f"Buffer ({revenue_forecasts['buffer_weeks']} weeks)")
    ws.cell(row=row, column=2, value=revenue_forecasts["buffer_amount"])
    ws.cell(row=row, column=2).number_format = MONEY_FMT
    row += 1
    ws.cell(row=row, column=1, value="Total Forecast").font = HEADER_FONT
    ws.cell(row=row, column=2, value=revenue_forecasts["total_forecast"])
    ws.cell(row=row, column=2).number_format = MONEY_FMT

    row += 2
    ws.cell(row=row, column=1, value="KEY DATES").font = HEADER_FONT
    row += 1
    ws.cell(row=row, column=1, value="Loading Date")
    ws.cell(row=row, column=2, value=str(key_dates["loading_date"]))
    row += 1
    ws.cell(row=row, column=1, value="ETA Date")
    ws.cell(row=row, column=2, value=str(key_dates["eta_date"]))
    row += 1
    ws.cell(row=row, column=1, value="Reach PD Date")
    ws.cell(row=row, column=2, value=str(key_dates["reach_pd_date"]))
    row += 1
    ws.cell(row=row, column=1, value="Last Until Date")
    ws.cell(row=row, column=2, value=str(key_dates["last_until_date"]))
    row += 1
    ws.cell(row=row, column=1, value="Days to Cover")
    ws.cell(row=row, column=2, value=key_dates["days_to_cover"])
    row += 1
    ws.cell(row=row, column=1, value="MOS Needed")
    ws.cell(row=row, column=2, value=round(key_dates["mos_needed"], 2))

    row += 2
    ws.cell(row=row, column=1, value="TOTAL ORDER COST").font = HEADER_FONT
    ws.cell(row=row, column=2, value=round(total_amt, 2))
    ws.cell(row=row, column=2).number_format = MONEY_FMT

    ws.freeze_panes = "A2"
    _auto_width(ws)


def write_sku_detail_sheet(ws, df: pd.DataFrame):
    """Write the SKU Detail sheet with full calculation columns."""
    ws.title = "SKU Detail"

    headers = [
        "SKU", "Product Group", "Shopify 30D", "Amazon 30D", "Total 30D",
        "Adjusted Sales", "PD Stock", "Amazon Hold", "Amazon Stock",
        "Current Stock", "Incoming Stock", "FUT Stock",
        "Current MOS", "FUT MOS", "MOS Needed", "MOS To Order",
        "Qty To Order", "Cost Price", "Order Amount",
    ]
    _write_header_row(ws, 1, headers)

    cols = [
        "SKU", "product_group", "shopify_30d", "amazon_30d", "total_30d",
        "adjusted_sales", "pd_stock", "hold_qty", "fba_stock",
        "current_stock", "incoming_stock", "fut_stock",
        "current_mos", "fut_mos", "mos_needed", "mos_to_order",
        "qty_to_order", "cost_price", "order_amount",
    ]

    for row_idx, (_, row) in enumerate(df.iterrows(), 2):
        for col_idx, col_name in enumerate(cols, 1):
            val = row.get(col_name, 0)
            if isinstance(val, float) and col_name in ("current_mos", "fut_mos", "mos_needed", "mos_to_order"):
                val = round(val, 1)
            elif isinstance(val, float) and col_name in ("cost_price", "order_amount", "adjusted_sales"):
                val = round(val, 2)
            elif isinstance(val, float):
                val = int(val)
            ws.cell(row=row_idx, column=col_idx, value=val)

    # Format columns
    for col_idx in [3, 4, 5, 7, 8, 9, 10, 11, 12, 17]:
        _format_column(ws, col_idx, QTY_FMT)
    for col_idx in [6]:
        _format_column(ws, col_idx, '#,##0.0')
    for col_idx in [13, 14, 15, 16]:
        _format_column(ws, col_idx, MOS_FMT)
    for col_idx in [18, 19]:
        _format_column(ws, col_idx, MONEY_FMT)

    ws.freeze_panes = "A2"
    _auto_width(ws)


def write_order_list_sheet(ws, order_list: pd.DataFrame):
    """Write the Order List sheet (SKUs with qty > 0)."""
    ws.title = "Order List"

    headers = [
        "SKU", "Product Group", "US Qty", "INTL Qty", "Total Qty",
        "Cost Price", "US $", "INTL $", "Total $",
    ]
    _write_header_row(ws, 1, headers)

    cols = [
        "SKU", "product_group", "us_qty", "intl_qty", "total_qty",
        "cost_price", "us_amount", "intl_amount", "total_amount",
    ]

    for row_idx, (_, row) in enumerate(order_list.iterrows(), 2):
        for col_idx, col_name in enumerate(cols, 1):
            val = row.get(col_name, 0)
            if isinstance(val, float) and col_name in ("cost_price", "us_amount", "intl_amount", "total_amount"):
                val = round(val, 2)
            elif isinstance(val, float):
                val = int(val)
            ws.cell(row=row_idx, column=col_idx, value=val)

    for col_idx in [3, 4, 5]:
        _format_column(ws, col_idx, QTY_FMT)
    for col_idx in [6, 7, 8, 9]:
        _format_column(ws, col_idx, MONEY_FMT)

    ws.freeze_panes = "A2"
    _auto_width(ws)


def write_manual_orders_sheet(ws, manual_orders: pd.DataFrame):
    """Write the Other Products (manual overrides) sheet."""
    ws.title = "Other Products"

    headers = [
        "SKU", "Product Group", "US Qty", "INTL Qty", "Total Qty",
        "Cost Price", "US $", "INTL $", "Total $",
    ]
    _write_header_row(ws, 1, headers)

    if manual_orders.empty:
        ws.cell(row=2, column=1, value="(No manual overrides)")
        _auto_width(ws)
        return

    cols = [
        "SKU", "product_group", "us_qty", "intl_qty", "total_qty",
        "cost_price", "us_amount", "intl_amount", "total_amount",
    ]

    for row_idx, (_, row) in enumerate(manual_orders.iterrows(), 2):
        for col_idx, col_name in enumerate(cols, 1):
            val = row.get(col_name, 0)
            if isinstance(val, float) and col_name in ("cost_price", "us_amount", "intl_amount", "total_amount"):
                val = round(val, 2)
            elif isinstance(val, float):
                val = int(val)
            ws.cell(row=row_idx, column=col_idx, value=val)

    for col_idx in [3, 4, 5]:
        _format_column(ws, col_idx, QTY_FMT)
    for col_idx in [6, 7, 8, 9]:
        _format_column(ws, col_idx, MONEY_FMT)

    ws.freeze_panes = "A2"
    _auto_width(ws)


def generate_excel(
    output_path: str,
    group_summary: pd.DataFrame,
    sku_detail: pd.DataFrame,
    order_list: pd.DataFrame,
    manual_orders: pd.DataFrame,
    revenue_forecasts: dict,
    key_dates: dict,
    manual_overrides: dict,
):
    """Generate the complete Excel workbook."""
    wb = Workbook()

    # Sheet 1: Summary
    ws_summary = wb.active
    write_summary_sheet(
        ws_summary, group_summary, revenue_forecasts,
        key_dates, manual_overrides, manual_orders,
    )

    # Sheet 2: SKU Detail
    ws_detail = wb.create_sheet()
    write_sku_detail_sheet(ws_detail, sku_detail)

    # Sheet 3: Order List
    ws_orders = wb.create_sheet()
    write_order_list_sheet(ws_orders, order_list)

    # Sheet 4: Other Products
    ws_manual = wb.create_sheet()
    write_manual_orders_sheet(ws_manual, manual_orders)

    wb.save(output_path)
    print(f"\nExcel file saved to: {output_path}")
