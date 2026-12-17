from pathlib import Path

import pytest

from olist import stock_snapshot as ss

FIXTURE = Path(__file__).parent / "fixtures" / "products.csv"  # the original 7-row dirty CSV


@pytest.fixture
def cleaned():
    return ss.clean_data(ss.load_data(FIXTURE))


def test_duplicate_mouse_removed_after_price_parsing(cleaned):
    assert len(cleaned) == 6
    assert cleaned["name"].is_unique


def test_category_whitespace_and_case_standardized(cleaned):
    assert set(cleaned["category"]) == {"Electronics", "Accessories"}


def test_missing_monitor_price_imputed_with_category_median_and_flagged(cleaned):
    monitor = cleaned.set_index("name").loc["Monitor"]
    assert monitor["price"] == pytest.approx(59.99)  # median of 899.99, 29.99, 59.99
    assert monitor["price_imputed"]
    assert cleaned["price_imputed"].sum() == 1


def test_cleaning_does_not_mutate_input():
    raw = ss.load_data(FIXTURE)
    before = raw.copy()
    ss.clean_data(raw)
    assert raw.equals(before)


def test_total_stock_value(cleaned):
    _, total, by_category, top, summary = ss.analyze_inventory(cleaned)
    expected = 899.99 * 5 + 29.99 * 12 + 59.99 * 4 + 79.99 * 8
    assert total == pytest.approx(expected)
    assert top["name"] == "Laptop"
    assert by_category.sum() == pytest.approx(total)
    assert summary["stock_value_share_percentage"].sum() == pytest.approx(100)


def test_out_of_stock_products(cleaned):
    assert set(ss.find_out_of_stock(cleaned)["name"]) == {"Keyboard", "Webcam"}
