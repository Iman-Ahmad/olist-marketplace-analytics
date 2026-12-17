"""Run the full SQL pipeline on the tiny dataset and check the marts against hand-computed values."""
import json

import pytest

from olist import pipeline


@pytest.fixture
def marts(raw, tmp_path):
    return pipeline.run_from_frames(
        raw, tmp_path / "processed", tmp_path / "marts",
        window_start="2017-01-01", window_end="2017-03-31", min_units=5,
    )


def test_all_expected_marts_exist(marts):
    expected = {
        "mart_kpis", "mart_monthly_sales", "mart_category_sales", "mart_delivery_review",
        "mart_state_delivery", "mart_monthly_delivery", "mart_seller_scorecard",
        "mart_product_stats", "mart_product_weekly_demand", "mart_inventory_stats",
    }
    assert expected <= set(marts)


def test_kpis_exclude_canceled_and_out_of_window_orders(marts):
    k = marts["mart_kpis"].iloc[0]
    assert k["orders"] == 11                       # o1-o10 and o12; not canceled o11, not 2016 o13
    assert k["gmv"] == pytest.approx(11 * 100 + 3 * 50 + 10)
    assert k["customers"] == 10                    # c1 and c2 are one person
    assert k["repeat_customer_rate"] == pytest.approx(1 / 10)
    assert k["late_delivery_rate"] == pytest.approx(2 / 10)   # o2 and o3 of 10 delivered


def test_gmv_in_monthly_mart_sums_to_total(marts):
    assert marts["mart_monthly_sales"]["gmv"].sum() == pytest.approx(marts["mart_kpis"].iloc[0]["gmv"])


def test_delivery_buckets_and_review_dedup(marts):
    d = marts["mart_delivery_review"].set_index("bucket")
    assert d.loc["4-7 days late", "avg_review_score"] == 2
    assert d.loc["1-3 days late", "avg_review_score"] == 3
    assert d.loc["On time or early", "avg_review_score"] == 5       # o1 uses its LATEST review (5)
    assert d["orders"].sum() == 10


def test_category_pareto_flags_leading_category(marts):
    c = marts["mart_category_sales"]
    assert c.iloc[0]["category"] == "category_a"
    assert c.iloc[0]["pareto_group"] == "Top 80% of revenue"
    assert c["gmv_share"].sum() == pytest.approx(1.0)
    assert "unknown" in set(c["category"])                           # P3 has no category


def test_only_products_above_threshold_get_a_demand_model(marts):
    assert list(marts["mart_product_stats"]["product_id"]) == ["P1"]
    inv = marts["mart_inventory_stats"]
    assert len(inv) == 1 and inv.iloc[0]["abc"] == "A"


def test_seller_tiers_respect_minimum_volume(marts):
    assert (marts["mart_seller_scorecard"]["tier"] == "Too few orders").all()


def test_outputs_written_to_disk(marts, tmp_path):
    assert (tmp_path / "marts" / "mart_kpis.parquet").exists()
    assert (tmp_path / "processed" / "orders.parquet").exists()
    quality = json.loads((tmp_path / "marts" / "data_quality.json").read_text())
    assert quality["orders_without_review"] == 3
