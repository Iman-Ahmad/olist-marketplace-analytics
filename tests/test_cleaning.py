import pandas as pd

from olist import cleaning


def test_clean_reviews_keeps_latest_review_per_order(raw):
    out = cleaning.clean_reviews(raw["reviews"])
    assert out["order_id"].is_unique
    assert out.set_index("order_id").loc["o1", "review_score"] == 5


def test_clean_products_translates_and_flags_categories(raw):
    out = cleaning.clean_products(raw["products"], raw["translation"]).set_index("product_id")
    assert out.loc["P1", "category_en"] == "category_a"
    assert out.loc["P2", "category_en"] == "pc_gamer"          # fallback for untranslated category
    assert out.loc["P3", "category_en"] == "unknown"
    assert out.loc["P3", "category_missing"]
    assert "product_name_length" in out.columns                 # misspelled source column fixed


def test_clean_orders_parses_dates_and_flags_anomalies(raw):
    orders = raw["orders"].copy()
    orders.loc[orders.order_id == "o1", "order_delivered_carrier_date"] = "2016-01-01 00:00:00"
    out = cleaning.clean_orders(orders).set_index("order_id")
    assert pd.api.types.is_datetime64_any_dtype(out["order_purchase_timestamp"])
    assert out.loc["o1", "flag_carrier_before_purchase"]
    assert not out.loc["o2", "flag_carrier_before_purchase"]
    assert not out["flag_delivered_without_date"].any()


def test_quality_report_counts(raw):
    report = cleaning.build_quality_report(raw)
    assert report["orders_without_review"] == 3                 # o11, o12, o13
    assert report["orders_with_multiple_reviews"] == 1          # o1
    assert report["products_missing_category"] == 1
    assert report["categories_missing_translation"] == ["pc_gamer"]
    assert report["unique_customers"] == 12                     # c1 and c2 are one person


def test_load_raw_reports_missing_files(tmp_path):
    import pytest

    with pytest.raises(FileNotFoundError, match="data/README.md"):
        cleaning.load_raw(tmp_path)
