"""CSV file loading and data normalization."""

import pandas as pd
import sys
from pathlib import Path


def _read_csv(path: str, required_cols: list[str], label: str) -> pd.DataFrame:
    """Read a CSV, normalize column names, and validate required columns."""
    p = Path(path)
    if not p.exists():
        print(f"Error: {label} file not found: {path}")
        sys.exit(1)
    df = pd.read_csv(p)
    # Normalize column names: strip whitespace, lowercase
    df.columns = [c.strip() for c in df.columns]
    # Try to match required columns case-insensitively
    col_map = {}
    for req in required_cols:
        matched = False
        for col in df.columns:
            if col.lower() == req.lower():
                col_map[col] = req
                matched = True
                break
        if not matched:
            # Try partial match
            for col in df.columns:
                if req.lower() in col.lower():
                    col_map[col] = req
                    matched = True
                    break
        if not matched:
            print(f"Warning: Column '{req}' not found in {label}. Available: {list(df.columns)}")
            df[req] = 0
    df = df.rename(columns=col_map)
    return df


def load_shopify_sales(path: str) -> pd.DataFrame:
    """Load Shopify sales CSV. Returns DataFrame with columns: SKU, Quantity."""
    df = _read_csv(path, ["SKU", "Quantity"], "Shopify Sales")
    df = df[["SKU", "Quantity"]].copy()
    df["SKU"] = df["SKU"].astype(str).str.strip()
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce").fillna(0).astype(int)
    # Aggregate in case of duplicate SKUs
    df = df.groupby("SKU", as_index=False)["Quantity"].sum()
    df = df.rename(columns={"Quantity": "shopify_30d"})
    return df


def load_extensiv_inventory(path: str) -> pd.DataFrame:
    """Load Extensiv inventory CSV. Returns DataFrame with columns: SKU, Available Quantity."""
    df = _read_csv(path, ["SKU", "Available Quantity"], "Extensiv Inventory")
    df = df[["SKU", "Available Quantity"]].copy()
    df["SKU"] = df["SKU"].astype(str).str.strip()
    df["Available Quantity"] = pd.to_numeric(df["Available Quantity"], errors="coerce").fillna(0).astype(int)
    df = df.groupby("SKU", as_index=False)["Available Quantity"].sum()
    df = df.rename(columns={"Available Quantity": "pd_stock"})
    return df


def load_amazon_data(path: str | None) -> pd.DataFrame:
    """Load Amazon CSV. Returns DataFrame with columns: SKU, amazon_30d, fba_stock, hold_qty."""
    if path is None:
        return pd.DataFrame(columns=["SKU", "amazon_30d", "fba_stock", "hold_qty"])
    df = _read_csv(path, ["SKU", "30D Sales", "FBA Stock", "Hold Quantity"], "Amazon Data")
    df = df[["SKU", "30D Sales", "FBA Stock", "Hold Quantity"]].copy()
    df["SKU"] = df["SKU"].astype(str).str.strip()
    for col in ["30D Sales", "FBA Stock", "Hold Quantity"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)
    df = df.rename(columns={
        "30D Sales": "amazon_30d",
        "FBA Stock": "fba_stock",
        "Hold Quantity": "hold_qty",
    })
    df = df.groupby("SKU", as_index=False).sum()
    return df


def load_incoming_shipments(path: str) -> pd.DataFrame:
    """Load incoming shipments CSV. Returns DataFrame with columns: SKU, incoming_stock."""
    df = _read_csv(path, ["SKU", "Quantity"], "Incoming Shipments")
    df = df[["SKU", "Quantity"]].copy()
    df["SKU"] = df["SKU"].astype(str).str.strip()
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce").fillna(0).astype(int)
    # Sum all shipments per SKU
    df = df.groupby("SKU", as_index=False)["Quantity"].sum()
    df = df.rename(columns={"Quantity": "incoming_stock"})
    return df


def load_cost_prices(path: str) -> pd.DataFrame:
    """Load cost price CSV. Returns DataFrame with columns: SKU, cost_price."""
    df = _read_csv(path, ["SKU", "Cost Price"], "Cost Prices")
    df = df[["SKU", "Cost Price"]].copy()
    df["SKU"] = df["SKU"].astype(str).str.strip()
    df["Cost Price"] = pd.to_numeric(df["Cost Price"], errors="coerce").fillna(0)
    df = df.rename(columns={"Cost Price": "cost_price"})
    # Take last (most recent) if duplicates
    df = df.drop_duplicates(subset="SKU", keep="last")
    return df


def merge_all_data(
    shopify: pd.DataFrame,
    extensiv: pd.DataFrame,
    amazon: pd.DataFrame,
    incoming: pd.DataFrame,
    costs: pd.DataFrame,
) -> pd.DataFrame:
    """Merge all data sources into a single DataFrame keyed on SKU."""
    # Get full SKU universe
    all_skus = set()
    for df in [shopify, extensiv, amazon, incoming, costs]:
        if not df.empty:
            all_skus.update(df["SKU"].unique())

    master = pd.DataFrame({"SKU": sorted(all_skus)})

    master = master.merge(shopify, on="SKU", how="left")
    master = master.merge(extensiv, on="SKU", how="left")
    master = master.merge(amazon, on="SKU", how="left")
    master = master.merge(incoming, on="SKU", how="left")
    master = master.merge(costs, on="SKU", how="left")

    # Fill NaN with 0 for numeric columns
    numeric_cols = ["shopify_30d", "pd_stock", "amazon_30d", "fba_stock",
                    "hold_qty", "incoming_stock", "cost_price"]
    for col in numeric_cols:
        if col not in master.columns:
            master[col] = 0
        master[col] = master[col].fillna(0)

    return master
