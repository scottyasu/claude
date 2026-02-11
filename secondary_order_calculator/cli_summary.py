"""CLI summary display before generating the output file."""

import pandas as pd
from .product_groups import group_sort_key


def display_summary(
    group_summary: pd.DataFrame,
    manual_orders: pd.DataFrame,
    manual_overrides: dict,
):
    """Display a final summary in the CLI before generating the Excel file."""
    print("\n" + "=" * 70)
    print("ORDER SUMMARY")
    print("=" * 70)

    # Per-group breakdown
    print(f"\n{'Product Group':<25} {'US Qty':>10} {'INTL Qty':>10} {'Total $':>14}")
    print("-" * 62)

    total_us = 0
    total_intl = 0
    total_amount = 0.0

    for _, g in group_summary.iterrows():
        us = int(g["us_qty"])
        intl = int(g["intl_qty"])
        amt = g["total_order_amount"]
        if us > 0 or intl > 0:
            print(f"{g['product_group']:<25} {us:>10,} {intl:>10,} ${amt:>13,.2f}")
            total_us += us
            total_intl += intl
            total_amount += amt

    # Manual overrides
    if manual_overrides and not manual_orders.empty:
        for group in manual_overrides:
            grp_df = manual_orders[manual_orders["product_group"] == group]
            us = int(grp_df["us_qty"].sum())
            intl = int(grp_df["intl_qty"].sum())
            amt = grp_df["total_amount"].sum()
            print(f"{group + ' (Manual)':<25} {us:>10,} {intl:>10,} ${amt:>13,.2f}")
            total_us += us
            total_intl += intl
            total_amount += amt

    print("-" * 62)
    print(f"{'TOTAL':<25} {total_us:>10,} {total_intl:>10,} ${total_amount:>13,.2f}")

    # Sanity checks
    print("\n" + "-" * 70)
    print("SANITY CHECKS")
    print("-" * 70)

    # Largest orders by dollar amount
    top_groups = group_summary.nlargest(5, "total_order_amount")
    print("\nTop 5 product groups by order value:")
    for _, g in top_groups.iterrows():
        if g["total_order_amount"] > 0:
            print(f"  {g['product_group']}: ${g['total_order_amount']:,.2f} "
                  f"({int(g['us_qty'] + g['intl_qty']):,} units)")

    # Any groups with very high MOS to order
    print(f"\nTotal order cost: ${total_amount:,.2f}")
    print(f"Total units: {total_us + total_intl:,}")

    print("\n" + "=" * 70)
