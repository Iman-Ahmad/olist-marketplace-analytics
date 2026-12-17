import math

import pandas as pd
import pytest

from olist import inventory as inv


def test_full_week_range_uses_only_complete_weeks():
    first, last = inv.full_week_range("2017-01-01", "2018-08-31")  # Sunday .. Friday
    assert first == pd.Timestamp("2017-01-02")                   # first Monday
    assert last == pd.Timestamp("2018-08-20")                    # week ending Sun Aug 26
    assert last.weekday() == 0


def test_abc_classification_follows_cumulative_revenue():
    # A product belongs to the group where its cumulative revenue share STARTS:
    # p2 starts at 70% (< 80%) -> A, p3 starts at 90% -> B, p4 starts at 97% -> C.
    revenue = pd.Series({"p1": 70, "p2": 20, "p3": 7, "p4": 3})
    out = inv.abc_classify(revenue)
    assert out.to_dict() == {"p1": "A", "p2": "A", "p3": "B", "p4": "C"}


def test_abc_largest_product_is_always_a():
    assert inv.abc_classify(pd.Series({"x": 1, "y": 1, "z": 98}))["z"] == "A"


def test_demand_stats_fills_zero_weeks():
    weekly = pd.DataFrame(
        {"week_start": pd.to_datetime(["2017-01-02", "2017-01-16"]), "product_id": "p", "units": [4, 2]}
    )
    stats = inv.demand_stats(weekly, "2017-01-02", "2017-01-23").iloc[0]  # 4 weeks: 4,0,2,0
    assert stats["weeks_observed"] == 4
    assert stats["weeks_with_sales"] == 2
    assert stats["mean_weekly_demand"] == pytest.approx(1.5)
    assert stats["adi"] == pytest.approx(2.0)


@pytest.mark.parametrize(
    "adi, cv2, expected",
    [(1.0, 0.1, "smooth"), (1.0, 0.9, "erratic"), (2.0, 0.1, "intermittent"), (2.0, 0.9, "lumpy")],
)
def test_demand_pattern(adi, cv2, expected):
    assert inv.classify_demand_pattern(adi, cv2) == expected


def test_reorder_policy_formula():
    stats = pd.DataFrame(
        {"abc": ["A"], "mean_weekly_demand": [2.0], "std_weekly_demand": [1.0]}
    )
    out = inv.reorder_policy(stats, lead_time_days=14, service_levels=0.95).iloc[0]
    z = 1.6448536269514722
    safety = z * 1.0 * math.sqrt(2)                               # 2 weeks of lead time
    assert out["safety_stock"] == math.ceil(safety)               # 3
    assert out["reorder_point"] == math.ceil(2.0 * 2 + safety)    # 7


def test_higher_service_level_never_lowers_reorder_point():
    stats = pd.DataFrame({"abc": ["A"], "mean_weekly_demand": [3.0], "std_weekly_demand": [2.0]})
    low = inv.reorder_policy(stats, 14, 0.90).iloc[0]["reorder_point"]
    high = inv.reorder_policy(stats, 14, 0.99).iloc[0]["reorder_point"]
    assert high >= low


def test_zero_variance_gives_zero_safety_stock():
    stats = pd.DataFrame({"abc": ["C"], "mean_weekly_demand": [1.0], "std_weekly_demand": [0.0]})
    out = inv.reorder_policy(stats, 7, 0.9).iloc[0]
    assert out["safety_stock"] == 0 and out["reorder_point"] == 1
