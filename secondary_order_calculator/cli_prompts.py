"""Interactive CLI prompts for user inputs."""

from datetime import datetime, date
from collections import defaultdict
import pandas as pd

from .product_groups import classify_sku, GROUP_ORDER, group_sort_key


def _input_float(prompt: str, default: float | None = None) -> float:
    """Prompt for a float, with optional default."""
    while True:
        suffix = f" [{default}]" if default is not None else ""
        raw = input(f"{prompt}{suffix}: ").strip()
        if raw == "" and default is not None:
            return default
        # Strip $, commas
        raw = raw.replace("$", "").replace(",", "")
        try:
            return float(raw)
        except ValueError:
            print("  Please enter a valid number.")


def _input_int(prompt: str, default: int | None = None) -> int:
    """Prompt for an integer, with optional default."""
    while True:
        suffix = f" [{default}]" if default is not None else ""
        raw = input(f"{prompt}{suffix}: ").strip()
        if raw == "" and default is not None:
            return default
        raw = raw.replace(",", "")
        try:
            return int(float(raw))
        except ValueError:
            print("  Please enter a valid integer.")


def _input_date(prompt: str) -> date:
    """Prompt for a date in YYYY-MM-DD format."""
    while True:
        raw = input(f"{prompt} (YYYY-MM-DD): ").strip()
        try:
            return datetime.strptime(raw, "%Y-%m-%d").date()
        except ValueError:
            print("  Please enter a valid date in YYYY-MM-DD format.")


def _input_pct(prompt: str, default: float = 75.0) -> float:
    """Prompt for a percentage (0-100), return as fraction (0-1)."""
    while True:
        raw = input(f"{prompt} [{default}]: ").strip()
        if raw == "":
            return default / 100.0
        raw = raw.replace("%", "")
        try:
            val = float(raw)
            if 0 <= val <= 100:
                return val / 100.0
            print("  Please enter a value between 0 and 100.")
        except ValueError:
            print("  Please enter a valid number.")


def prompt_revenue_forecasts() -> dict:
    """Prompt for monthly revenue forecasts and buffer weeks."""
    print("\n" + "=" * 60)
    print("REVENUE FORECASTS")
    print("=" * 60)
    print("Enter your monthly revenue forecasts:")
    print("(These determine how many months of stock you need)\n")

    m1 = _input_float("  Month 1 forecast ($)")
    m2 = _input_float("  Month 2 forecast ($)")
    m3 = _input_float("  Month 3 forecast ($)")
    m4 = _input_float("  Month 4 forecast ($)")
    buffer_weeks = _input_float("  Extra buffer weeks", default=2.0)

    # Buffer amount = (month 4 daily rate) * buffer weeks * 7
    m4_daily = m4 / 30.0
    buffer_amount = m4_daily * buffer_weeks * 7

    total_forecast = m1 + m2 + m3 + m4 + buffer_amount

    print(f"\n  Total forecast: ${total_forecast:,.0f}")
    print(f"  (includes ${buffer_amount:,.0f} buffer from {buffer_weeks} extra weeks)")

    return {
        "month1": m1,
        "month2": m2,
        "month3": m3,
        "month4": m4,
        "buffer_weeks": buffer_weeks,
        "buffer_amount": buffer_amount,
        "total_forecast": total_forecast,
    }


def prompt_key_dates() -> dict:
    """Prompt for key shipment dates and calculate MOS needed."""
    print("\n" + "=" * 60)
    print("KEY DATES")
    print("=" * 60)

    loading_date = _input_date("  Loading date (ships from factory)")
    eta_date = _input_date("  ETA date (arrives at port)")
    reach_pd_date = _input_date("  Reach PD date (available to sell)")
    last_until_date = _input_date("  Last until date (next shipment arrives)")

    today = date.today()
    days_to_cover = (last_until_date - today).days
    mos_needed = days_to_cover / 30.0

    print(f"\n  Days to cover: {days_to_cover}")
    print(f"  MOS Needed: {mos_needed:.2f}")

    return {
        "loading_date": loading_date,
        "eta_date": eta_date,
        "reach_pd_date": reach_pd_date,
        "last_until_date": last_until_date,
        "days_to_cover": days_to_cover,
        "mos_needed": mos_needed,
    }


def prompt_scaling_factors(data: pd.DataFrame) -> dict[str, float]:
    """Show 30D sales per product group and ask for scaling factors."""
    print("\n" + "=" * 60)
    print("PRODUCT GROUP SCALING FACTORS")
    print("=" * 60)
    print("For each product group, enter a scaling factor:")
    print("  1.0 = no change, >1 = scaling up, <1 = scaling down\n")

    # Classify SKUs and aggregate sales
    data = data.copy()
    data["product_group"] = data["SKU"].apply(classify_sku)
    data["total_30d"] = data["shopify_30d"] + data.get("amazon_30d", 0)

    group_sales = data.groupby("product_group")["total_30d"].sum().to_dict()

    # Sort by canonical order
    sorted_groups = sorted(group_sales.keys(), key=group_sort_key)

    scaling_factors = {}
    for group in sorted_groups:
        if group == "Unknown":
            scaling_factors[group] = 1.0
            continue
        sales = group_sales[group]
        factor = _input_float(
            f"  {group}: 30D sales = {int(sales)} units. Scaling factor?",
            default=1.0,
        )
        scaling_factors[group] = factor

    return scaling_factors


def prompt_us_intl_split(groups_with_orders: list[str]) -> dict[str, float]:
    """Ask for US percentage for each product group that has an order."""
    print("\n" + "=" * 60)
    print("US vs INTERNATIONAL SPLIT")
    print("=" * 60)
    print("For each product group, enter the % of the order that is US.\n")

    us_pcts = {}
    sorted_groups = sorted(groups_with_orders, key=group_sort_key)
    for group in sorted_groups:
        pct = _input_pct(f"  {group}: What % of this order is US?", default=75.0)
        us_pcts[group] = pct

    return us_pcts


def prompt_manual_overrides(
    data: pd.DataFrame, scaling_factors: dict[str, float]
) -> dict:
    """Ask which product groups to set manually and get quantities."""
    print("\n" + "=" * 60)
    print("MANUAL OVERRIDE PRODUCTS")
    print("=" * 60)

    raw = input(
        "Any product groups to set order quantities manually?\n"
        "(comma-separated, or press Enter for none): "
    ).strip()

    if not raw:
        return {}

    manual_groups = [g.strip() for g in raw.split(",") if g.strip()]
    overrides = {}

    data = data.copy()
    data["product_group"] = data["SKU"].apply(classify_sku)

    # Get 9055 Main size distribution for proportional option
    main_9055 = data[data["product_group"] == "9055 Main"].copy()
    total_9055_sales = main_9055["shopify_30d"].sum()
    size_dist_9055 = {}
    if total_9055_sales > 0:
        for _, row in main_9055.iterrows():
            size_dist_9055[row["SKU"]] = row["shopify_30d"] / total_9055_sales

    for group in manual_groups:
        print(f"\n  --- {group} ---")
        us_qty = _input_int(f"  Total US order quantity for {group}")
        intl_qty = _input_int(f"  Total INTL order quantity for {group}")

        print(f"  Distribution method?")
        print(f"    1. 9055 distribution (use 9055 Main's size proportions)")
        print(f"    2. even (split evenly across sizes)")
        print(f"    3. custom (enter per-size quantities)")

        while True:
            method = input("  Choice [1/2/3]: ").strip()
            if method in ("1", "2", "3"):
                break
            print("  Please enter 1, 2, or 3.")

        group_skus = data[data["product_group"] == group]["SKU"].tolist()
        sku_us = {}
        sku_intl = {}

        if method == "1":
            # Proportional to 9055 Main's size distribution
            from .product_groups import extract_size, SIZE_ORDER

            # Build size-fraction map from 9055
            size_fracs = defaultdict(float)
            for sku, frac in size_dist_9055.items():
                sz = extract_size(sku)
                if sz:
                    size_fracs[sz] += frac

            # Normalize
            total_frac = sum(size_fracs.values())
            if total_frac > 0:
                size_fracs = {k: v / total_frac for k, v in size_fracs.items()}

            for sku in group_skus:
                sz = extract_size(sku)
                frac = size_fracs.get(sz, 0)
                sku_us[sku] = round(us_qty * frac)
                sku_intl[sku] = round(intl_qty * frac)

        elif method == "2":
            # Even distribution
            n = len(group_skus) if group_skus else 1
            per_sku_us = round(us_qty / n)
            per_sku_intl = round(intl_qty / n)
            for sku in group_skus:
                sku_us[sku] = per_sku_us
                sku_intl[sku] = per_sku_intl

        elif method == "3":
            # Custom per-size
            print(f"  Enter quantities for each SKU in {group}:")
            from .product_groups import size_sort_key
            group_skus_sorted = sorted(group_skus, key=size_sort_key)
            for sku in group_skus_sorted:
                u = _input_int(f"    {sku} US qty", default=0)
                i = _input_int(f"    {sku} INTL qty", default=0)
                sku_us[sku] = u
                sku_intl[sku] = i

        overrides[group] = {
            "us_total": us_qty,
            "intl_total": intl_qty,
            "method": method,
            "sku_us": sku_us,
            "sku_intl": sku_intl,
        }

    return overrides
