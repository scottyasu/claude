"""Core MOS calculation logic."""

import pandas as pd
from .product_groups import classify_sku, size_sort_key, group_sort_key

DEFAULT_MOS = 5.73  # Default MOS for SKUs with 0 adjusted sales


def calculate_orders(
    data: pd.DataFrame,
    mos_needed: float,
    scaling_factors: dict[str, float],
    manual_override_groups: dict,
    us_pcts: dict[str, float],
) -> pd.DataFrame:
    """
    Run the MOS calculation for every SKU and determine order quantities.

    Returns the data DataFrame with all calculation columns added.
    """
    df = data.copy()

    # Classify SKUs
    df["product_group"] = df["SKU"].apply(classify_sku)

    # Apply scaling factors
    df["scaling_factor"] = df["product_group"].map(scaling_factors).fillna(1.0)

    # Calculate totals
    df["total_30d"] = df["shopify_30d"] + df["amazon_30d"]
    df["adjusted_sales"] = df["total_30d"] * df["scaling_factor"]

    # Stock calculations
    df["current_stock"] = df["pd_stock"] + df["hold_qty"] + df["fba_stock"]
    df["fut_stock"] = df["current_stock"] + df["incoming_stock"]

    # MOS calculations
    df["current_mos"] = df.apply(
        lambda r: r["current_stock"] / r["adjusted_sales"]
        if r["adjusted_sales"] > 0
        else DEFAULT_MOS,
        axis=1,
    )
    df["fut_mos"] = df.apply(
        lambda r: r["fut_stock"] / r["adjusted_sales"]
        if r["adjusted_sales"] > 0
        else DEFAULT_MOS,
        axis=1,
    )

    # MOS needed and order calculation
    df["mos_needed"] = mos_needed
    df["mos_to_order"] = (df["mos_needed"] - df["fut_mos"]).clip(lower=0)
    df["qty_to_order_raw"] = df["mos_to_order"] * df["adjusted_sales"]
    df["qty_to_order"] = df["qty_to_order_raw"].round(0).astype(int)
    df["order_amount"] = df["qty_to_order"] * df["cost_price"]

    # Zero out orders for manual override groups — those are handled separately
    manual_groups = set(manual_override_groups.keys())
    df.loc[df["product_group"].isin(manual_groups), "qty_to_order"] = 0
    df.loc[df["product_group"].isin(manual_groups), "order_amount"] = 0.0

    # US / INTL split
    df["us_pct"] = df["product_group"].map(us_pcts).fillna(0.75)
    df["us_qty"] = (df["qty_to_order"] * df["us_pct"]).round(0).astype(int)
    df["intl_qty"] = df["qty_to_order"] - df["us_qty"]
    df["us_amount"] = df["us_qty"] * df["cost_price"]
    df["intl_amount"] = df["intl_qty"] * df["cost_price"]

    # Sort by product group order, then size
    df["_group_sort"] = df["product_group"].apply(group_sort_key)
    df["_size_sort"] = df["SKU"].apply(size_sort_key)
    df = df.sort_values(["_group_sort", "_size_sort"]).reset_index(drop=True)

    return df


def build_group_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Build a summary table aggregated by product group."""
    groups = df.groupby("product_group").agg(
        raw_30d=("total_30d", "sum"),
        adjusted_30d=("adjusted_sales", "sum"),
        current_stock=("current_stock", "sum"),
        fut_stock=("fut_stock", "sum"),
        us_qty=("us_qty", "sum"),
        intl_qty=("intl_qty", "sum"),
        us_amount=("us_amount", "sum"),
        intl_amount=("intl_amount", "sum"),
        order_amount=("order_amount", "sum"),
        scaling_factor=("scaling_factor", "first"),
    ).reset_index()

    # Calculate group-level MOS
    groups["current_mos"] = groups.apply(
        lambda r: r["current_stock"] / r["adjusted_30d"]
        if r["adjusted_30d"] > 0 else DEFAULT_MOS,
        axis=1,
    )
    groups["fut_mos"] = groups.apply(
        lambda r: r["fut_stock"] / r["adjusted_30d"]
        if r["adjusted_30d"] > 0 else DEFAULT_MOS,
        axis=1,
    )
    groups["total_order_amount"] = groups["us_amount"] + groups["intl_amount"]

    # Sort
    groups["_sort"] = groups["product_group"].apply(group_sort_key)
    groups = groups.sort_values("_sort").drop(columns="_sort").reset_index(drop=True)

    return groups


def build_order_list(
    df: pd.DataFrame,
    manual_overrides: dict,
) -> pd.DataFrame:
    """Build the final order list: SKUs with qty > 0 plus manual override SKUs."""
    # Standard (MOS-calculated) orders
    orders = df[df["qty_to_order"] > 0][
        ["SKU", "product_group", "us_qty", "intl_qty", "qty_to_order",
         "cost_price", "us_amount", "intl_amount", "order_amount"]
    ].copy()
    orders = orders.rename(columns={"qty_to_order": "total_qty", "order_amount": "total_amount"})

    return orders


def build_manual_orders(manual_overrides: dict, costs: pd.DataFrame) -> pd.DataFrame:
    """Build manual override order rows."""
    rows = []
    cost_map = dict(zip(costs["SKU"], costs["cost_price"])) if not costs.empty else {}

    for group, info in manual_overrides.items():
        for sku in sorted(info["sku_us"].keys(), key=size_sort_key):
            us = info["sku_us"].get(sku, 0)
            intl = info["sku_intl"].get(sku, 0)
            total = us + intl
            cost = cost_map.get(sku, 0)
            rows.append({
                "SKU": sku,
                "product_group": group,
                "us_qty": us,
                "intl_qty": intl,
                "total_qty": total,
                "cost_price": cost,
                "us_amount": us * cost,
                "intl_amount": intl * cost,
                "total_amount": total * cost,
            })

    return pd.DataFrame(rows) if rows else pd.DataFrame(
        columns=["SKU", "product_group", "us_qty", "intl_qty", "total_qty",
                 "cost_price", "us_amount", "intl_amount", "total_amount"]
    )
