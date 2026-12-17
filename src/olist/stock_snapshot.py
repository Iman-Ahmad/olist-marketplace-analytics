"""Stock-snapshot analysis: the original starting point of this project.

This is the first script from the project (see legacy/main.py), kept as a small
tested module. Changes from the original: cleaning no longer prints or mutates
its input, imputed prices are flagged instead of silently filled, and the
analysis functions return data so they can be tested.
"""
from __future__ import annotations

import sys

import pandas as pd


def load_data(file_path) -> pd.DataFrame:
    """Load product data from a CSV file."""
    return pd.read_csv(file_path)


def clean_data(products_df: pd.DataFrame) -> pd.DataFrame:
    """Standardize categories, parse prices, drop duplicates and impute missing prices."""
    df = products_df.copy()

    df["category"] = df["category"].str.strip().str.title()

    # "29.99 USD" -> 29.99
    df["price"] = pd.to_numeric(
        df["price"].astype(str).str.replace(" USD", "", regex=False), errors="coerce"
    )
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")

    # Duplicates are removed AFTER price parsing, otherwise "29.99" and "29.99 USD" differ.
    df = df.drop_duplicates().copy()

    # Flag estimated values so downstream users know which prices were not observed.
    df["price_imputed"] = df["price"].isna()
    category_medians = df.groupby("category")["price"].transform("median")
    df["price"] = df["price"].fillna(category_medians)
    return df.reset_index(drop=True)


def data_quality_summary(df: pd.DataFrame) -> dict:
    return {
        "missing_values": df.isna().sum().to_dict(),
        "duplicate_rows": int(df.duplicated().sum()),
        "imputed_prices": int(df["price_imputed"].sum()) if "price_imputed" in df else 0,
    }


def analyze_inventory(products_df: pd.DataFrame):
    """Calculate stock value and a per-category summary."""
    df = products_df.copy()
    df["stock_value"] = df["price"] * df["quantity"]
    total_stock_value = df["stock_value"].sum()
    stock_value_by_category = df.groupby("category")["stock_value"].sum()
    highest_value_product = df.loc[df["stock_value"].idxmax()]

    summary = df.groupby("category").agg(
        total_products=("name", "count"),
        total_quantity=("quantity", "sum"),
        average_price=("price", "mean"),
        total_stock_value=("stock_value", "sum"),
        in_stock_products=("quantity", lambda x: (x > 0).sum()),
        out_of_stock_products=("quantity", lambda x: (x == 0).sum()),
    )
    summary["in_stock_percentage"] = summary["in_stock_products"] / summary["total_products"] * 100
    summary["out_of_stock_percentage"] = (
        summary["out_of_stock_products"] / summary["total_products"] * 100
    )
    summary["stock_value_share_percentage"] = (
        summary["total_stock_value"] / total_stock_value * 100 if total_stock_value else 0.0
    )
    return df, total_stock_value, stock_value_by_category, highest_value_product, summary


def find_out_of_stock(products_df: pd.DataFrame) -> pd.DataFrame:
    """Return the products with zero quantity."""
    return products_df[products_df["quantity"] == 0]


def main(path: str = "legacy/products.csv") -> None:
    df = clean_data(load_data(path))
    df, total, by_cat, top, summary = analyze_inventory(df)
    print("Data quality:", data_quality_summary(df))
    print(f"\nTotal stock value: ${total:,.2f}")
    print("\nHighest-value product:\n", top[["name", "category", "stock_value"]])
    print("\nStock value by category:\n", by_cat.round(2))
    print("\nCategory summary:\n", summary.round(2))
    print("\nOut of stock:\n", find_out_of_stock(df)[["name", "category", "quantity"]])


if __name__ == "__main__":
    main(*sys.argv[1:])
