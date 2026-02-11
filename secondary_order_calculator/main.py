"""Main entry point for the Secondary Order Calculator CLI tool."""

import argparse
import sys
from datetime import date
from pathlib import Path

from .data_loader import (
    load_shopify_sales,
    load_extensiv_inventory,
    load_amazon_data,
    load_incoming_shipments,
    load_cost_prices,
    merge_all_data,
)
from .cli_prompts import (
    prompt_revenue_forecasts,
    prompt_key_dates,
    prompt_scaling_factors,
    prompt_us_intl_split,
    prompt_manual_overrides,
)
from .calculator import (
    calculate_orders,
    build_group_summary,
    build_order_list,
    build_manual_orders,
)
from .cli_summary import display_summary
from .excel_output import generate_excel
from .product_groups import classify_sku


def parse_args():
    parser = argparse.ArgumentParser(
        description="Secondary Stock Order Calculator — Months-of-Supply model",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Example usage:
  python -m secondary_order_calculator \\
    --shopify sales.csv \\
    --inventory extensiv.csv \\
    --incoming shipments.csv \\
    --costs costs.csv \\
    --amazon amazon.csv \\
    --output order_output.xlsx
""",
    )
    parser.add_argument(
        "--shopify", required=True,
        help="Path to Shopify 30-day sales CSV (columns: SKU, Quantity)",
    )
    parser.add_argument(
        "--inventory", required=True,
        help="Path to Extensiv inventory CSV (columns: SKU, Available Quantity)",
    )
    parser.add_argument(
        "--incoming", required=True,
        help="Path to incoming shipments CSV (columns: SKU, Quantity, Shipment Name)",
    )
    parser.add_argument(
        "--costs", required=True,
        help="Path to cost price CSV (columns: SKU, Cost Price)",
    )
    parser.add_argument(
        "--amazon", default=None,
        help="Path to Amazon data CSV (columns: SKU, 30D Sales, FBA Stock, Hold Quantity). Optional.",
    )
    parser.add_argument(
        "--output", default=None,
        help="Output Excel file path. Defaults to secondary_order_YYYY-MM-DD.xlsx",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    # Default output filename
    if args.output is None:
        args.output = f"secondary_order_{date.today().isoformat()}.xlsx"

    print("=" * 60)
    print("  SECONDARY STOCK ORDER CALCULATOR")
    print("=" * 60)

    # --- Load data ---
    print("\nLoading data files...")

    shopify = load_shopify_sales(args.shopify)
    print(f"  Shopify sales: {len(shopify)} SKUs loaded")

    extensiv = load_extensiv_inventory(args.inventory)
    print(f"  Extensiv inventory: {len(extensiv)} SKUs loaded")

    amazon = load_amazon_data(args.amazon)
    if args.amazon:
        print(f"  Amazon data: {len(amazon)} SKUs loaded")
    else:
        print("  Amazon data: not provided (defaulting to 0)")

    incoming = load_incoming_shipments(args.incoming)
    print(f"  Incoming shipments: {len(incoming)} SKUs loaded")

    costs = load_cost_prices(args.costs)
    print(f"  Cost prices: {len(costs)} SKUs loaded")

    # Merge everything
    data = merge_all_data(shopify, extensiv, amazon, incoming, costs)
    print(f"\n  Total unique SKUs: {len(data)}")

    # Classify and show counts
    data["_temp_group"] = data["SKU"].apply(classify_sku)
    group_counts = data["_temp_group"].value_counts()
    print(f"  Product groups found: {len(group_counts)}")
    unknown = group_counts.get("Unknown", 0)
    if unknown > 0:
        print(f"  WARNING: {unknown} SKUs could not be classified")
        unknown_skus = data[data["_temp_group"] == "Unknown"]["SKU"].tolist()
        for sku in unknown_skus[:10]:
            print(f"    - {sku}")
        if len(unknown_skus) > 10:
            print(f"    ... and {len(unknown_skus) - 10} more")
    data = data.drop(columns="_temp_group")

    # --- Interactive prompts ---
    revenue_forecasts = prompt_revenue_forecasts()
    key_dates = prompt_key_dates()
    scaling_factors = prompt_scaling_factors(data)
    manual_overrides = prompt_manual_overrides(data, scaling_factors)

    # --- Calculate orders ---
    print("\nCalculating orders...")

    sku_detail = calculate_orders(
        data=data,
        mos_needed=key_dates["mos_needed"],
        scaling_factors=scaling_factors,
        manual_override_groups=manual_overrides,
        us_pcts={},  # Will fill after we know which groups have orders
    )

    # Determine which groups have orders
    groups_with_orders = (
        sku_detail[sku_detail["qty_to_order"] > 0]["product_group"]
        .unique()
        .tolist()
    )
    # Add manual override groups
    groups_with_orders.extend(manual_overrides.keys())
    groups_with_orders = sorted(set(groups_with_orders))

    # Ask for US/INTL split
    us_pcts = prompt_us_intl_split(groups_with_orders)

    # Recalculate with US/INTL split
    sku_detail = calculate_orders(
        data=data,
        mos_needed=key_dates["mos_needed"],
        scaling_factors=scaling_factors,
        manual_override_groups=manual_overrides,
        us_pcts=us_pcts,
    )

    # Build derived tables
    group_summary = build_group_summary(sku_detail)
    order_list = build_order_list(sku_detail, manual_overrides)
    manual_orders = build_manual_orders(manual_overrides, costs)

    # --- Display summary ---
    display_summary(group_summary, manual_orders, manual_overrides)

    # --- Confirm and generate ---
    confirm = input("\nGenerate Excel file? [Y/n]: ").strip().lower()
    if confirm in ("n", "no"):
        print("Aborted.")
        sys.exit(0)

    generate_excel(
        output_path=args.output,
        group_summary=group_summary,
        sku_detail=sku_detail,
        order_list=order_list,
        manual_orders=manual_orders,
        revenue_forecasts=revenue_forecasts,
        key_dates=key_dates,
        manual_overrides=manual_overrides,
    )

    print("\nDone!")


if __name__ == "__main__":
    main()
