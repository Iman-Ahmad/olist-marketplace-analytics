"""Load the raw Olist CSVs, fix known problems and report data quality.

Cleaning rules are deliberately conservative: rows are flagged rather than
dropped, except for duplicate reviews, where exactly one review per order is kept.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import RAW_FILES

# Categories that exist in products but are missing from the official translation file.
CATEGORY_FALLBACK = {
    "pc_gamer": "pc_gamer",
    "portateis_cozinha_e_preparadores_de_alimentos": "portable_kitchen_food_preparers",
}

ORDER_DATE_COLS = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
]


def load_raw(raw_dir: Path) -> dict[str, pd.DataFrame]:
    """Read every raw CSV into a dict of DataFrames, keyed by short table name."""
    raw_dir = Path(raw_dir)
    missing = [f for f in RAW_FILES.values() if not (raw_dir / f).exists()]
    if missing:
        raise FileNotFoundError(
            f"Missing files in {raw_dir}: {', '.join(missing)}. "
            "See data/README.md for download instructions."
        )
    return {name: pd.read_csv(raw_dir / fname) for name, fname in RAW_FILES.items()}


def clean_orders(orders: pd.DataFrame) -> pd.DataFrame:
    """Parse timestamps and flag impossible or inconsistent order dates."""
    df = orders.copy()
    for col in ORDER_DATE_COLS:
        df[col] = pd.to_datetime(df[col], errors="coerce")

    df["flag_carrier_before_purchase"] = (
        df["order_delivered_carrier_date"] < df["order_purchase_timestamp"]
    )
    df["flag_delivered_without_date"] = (
        df["order_status"].eq("delivered") & df["order_delivered_customer_date"].isna()
    )
    df["flag_date_on_undelivered"] = (
        df["order_status"].ne("delivered") & df["order_delivered_customer_date"].notna()
    )
    return df


def clean_order_items(items: pd.DataFrame) -> pd.DataFrame:
    df = items.copy()
    df["shipping_limit_date"] = pd.to_datetime(df["shipping_limit_date"], errors="coerce")
    return df


def clean_products(products: pd.DataFrame, translation: pd.DataFrame) -> pd.DataFrame:
    """Fix misspelled columns and attach English category names."""
    df = products.rename(
        columns={
            "product_name_lenght": "product_name_length",
            "product_description_lenght": "product_description_length",
        }
    ).copy()

    mapping = dict(
        zip(translation["product_category_name"], translation["product_category_name_english"])
    )
    mapping.update({k: v for k, v in CATEGORY_FALLBACK.items() if k not in mapping})

    df["category_missing"] = df["product_category_name"].isna()
    df["category_en"] = df["product_category_name"].map(mapping).fillna("unknown")
    return df


def clean_reviews(reviews: pd.DataFrame) -> pd.DataFrame:
    """Keep one review per order: the most recently answered one."""
    df = reviews.copy()
    for col in ["review_creation_date", "review_answer_timestamp"]:
        df[col] = pd.to_datetime(df[col], errors="coerce")
    df = df.sort_values(["order_id", "review_answer_timestamp", "review_creation_date"])
    return df.drop_duplicates(subset="order_id", keep="last").reset_index(drop=True)


def clean_payments(payments: pd.DataFrame) -> pd.DataFrame:
    df = payments.copy()
    df["flag_zero_value"] = df["payment_value"].eq(0)
    df["flag_type_not_defined"] = df["payment_type"].eq("not_defined")
    return df


def build_quality_report(raw: dict[str, pd.DataFrame]) -> dict:
    """Count the data quality issues found in the RAW tables (before cleaning)."""
    orders, items = raw["orders"], raw["order_items"]
    payments, reviews = raw["payments"], raw["reviews"]
    products, translation, customers = raw["products"], raw["translation"], raw["customers"]

    o = clean_orders(orders)

    totals = items.assign(t=items["price"] + items["freight_value"]).groupby("order_id")["t"].sum()
    paid = payments.groupby("order_id")["payment_value"].sum()
    joined = pd.concat([totals.rename("items"), paid.rename("paid")], axis=1).dropna()
    mismatch = int(((joined["items"] - joined["paid"]).abs() > 1.0).sum())

    known = set(translation["product_category_name"])
    unmapped = set(products["product_category_name"].dropna()) - known
    per_order_reviews = reviews.groupby("order_id").size()

    return {
        "table_rows": {name: int(len(df)) for name, df in raw.items()},
        "unique_customers": int(customers["customer_unique_id"].nunique()),
        "orders_without_items": int((~orders["order_id"].isin(items["order_id"])).sum()),
        "orders_without_payment": int((~orders["order_id"].isin(payments["order_id"])).sum()),
        "orders_without_review": int((~orders["order_id"].isin(reviews["order_id"])).sum()),
        "orders_with_multiple_reviews": int((per_order_reviews > 1).sum()),
        "duplicate_review_ids": int(reviews["review_id"].duplicated().sum()),
        "products_missing_category": int(products["product_category_name"].isna().sum()),
        "categories_missing_translation": sorted(unmapped),
        "orders_payment_mismatch_over_1": mismatch,
        "carrier_date_before_purchase": int(o["flag_carrier_before_purchase"].sum()),
        "delivered_without_delivery_date": int(o["flag_delivered_without_date"].sum()),
        "delivery_date_on_undelivered": int(o["flag_date_on_undelivered"].sum()),
        "items_freight_above_price": int((items["freight_value"] > items["price"]).sum()),
        "zero_value_payments": int((payments["payment_value"] == 0).sum()),
        "payment_type_not_defined": int((payments["payment_type"] == "not_defined").sum()),
    }


def clean_all(raw: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Return the cleaned tables used by the SQL layer."""
    return {
        "orders": clean_orders(raw["orders"]),
        "order_items": clean_order_items(raw["order_items"]),
        "payments": clean_payments(raw["payments"]),
        "reviews": clean_reviews(raw["reviews"]),
        "customers": raw["customers"].copy(),
        "sellers": raw["sellers"].copy(),
        "products": clean_products(raw["products"], raw["translation"]),
    }
