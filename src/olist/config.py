"""Central configuration: paths, analysis window and planning assumptions."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
MARTS_DIR = ROOT / "data" / "marts"
SQL_DIR = ROOT / "sql"

# The marketplace only ramps up in 2017 and the data thins out after August 2018,
# so the analysis window is limited to the months with reliable volume.
WINDOW_START = "2017-01-01"
WINDOW_END = "2018-08-31"  # inclusive

# Only products with enough sales history get a demand model.
MIN_UNITS_FOR_PLANNING = 30

# ABC: cumulative revenue share cut-offs (A = first 80% of revenue, B = next 15%, C = rest).
# XYZ was tested and dropped: at weekly and 4-week granularity ~99% / 90% of products fall
# in class Z, so it carries no information. The demand pattern below does separate them.
ABC_CUTOFFS = (0.80, 0.95)

# Syntetos-Boylan demand classification thresholds.
ADI_CUTOFF = 1.32
CV2_CUTOFF = 0.49

# Planning assumptions. Olist data has no supplier lead times or stock levels,
# so these are editable assumptions, not facts from the data.
DEFAULT_LEAD_TIME_DAYS = 14
DEFAULT_SERVICE_LEVELS = {"A": 0.98, "B": 0.95, "C": 0.90}

RAW_FILES = {
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "translation": "product_category_name_translation.csv",
}
