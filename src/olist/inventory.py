"""Demand-based inventory planning for products with enough sales history.

The Olist data contains sales but NO stock levels or supplier lead times, so this
module does not describe actual stock. It computes planning recommendations
(ABC class, demand pattern, safety stock, reorder point) from observed demand,
using lead time and service level as explicit assumptions.
"""
from __future__ import annotations

from math import ceil, sqrt
from statistics import NormalDist

import numpy as np
import pandas as pd

from .config import (
    ABC_CUTOFFS,
    ADI_CUTOFF,
    CV2_CUTOFF,
    DEFAULT_LEAD_TIME_DAYS,
    DEFAULT_SERVICE_LEVELS,
)


def full_week_range(start: str, end: str) -> tuple[pd.Timestamp, pd.Timestamp]:
    """First and last Monday of the complete Mon-Sun weeks inside [start, end]."""
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    first = s if s.weekday() == 0 else s + pd.Timedelta(days=7 - s.weekday())
    last_sunday = e - pd.Timedelta(days=(e.weekday() + 1) % 7)
    last_monday = last_sunday - pd.Timedelta(days=6)
    if last_monday < first:
        raise ValueError("Window is shorter than one full week")
    return first, last_monday


def abc_classify(revenue: pd.Series, cutoffs=ABC_CUTOFFS) -> pd.Series:
    """A = products that start inside the first 80% of cumulative revenue, B = up to 95%, C = the rest."""
    a_cut, b_cut = cutoffs
    ordered = revenue.sort_values(ascending=False)
    share = ordered / ordered.sum()
    share_before = share.cumsum() - share  # a product belongs to the group it starts in
    labels = np.where(share_before < a_cut, "A", np.where(share_before < b_cut, "B", "C"))
    return pd.Series(labels, index=ordered.index).reindex(revenue.index)


def classify_demand_pattern(adi: float, cv2: float) -> str:
    """Syntetos-Boylan scheme: smooth, erratic, intermittent or lumpy."""
    if adi <= ADI_CUTOFF:
        return "smooth" if cv2 < CV2_CUTOFF else "erratic"
    return "intermittent" if cv2 < CV2_CUTOFF else "lumpy"


def demand_stats(weekly: pd.DataFrame, first_week, last_week) -> pd.DataFrame:
    """Per-product weekly demand statistics, with zero-demand weeks included.

    `weekly` needs columns: week_start, product_id, units (only weeks with sales).
    """
    weeks = pd.date_range(first_week, last_week, freq="7D")
    wide = (
        weekly.pivot_table(index="week_start", columns="product_id", values="units", aggfunc="sum")
        .reindex(pd.DatetimeIndex(weeks))
        .fillna(0.0)
    )
    rows = []
    for product_id, series in wide.items():
        n = len(series)
        nonzero = series[series > 0]
        mean, std = series.mean(), series.std(ddof=1)
        adi = n / len(nonzero) if len(nonzero) else float("inf")
        size_mean = nonzero.mean() if len(nonzero) else 0.0
        size_std = nonzero.std(ddof=1) if len(nonzero) > 1 else 0.0
        cv2 = (size_std / size_mean) ** 2 if size_mean else 0.0
        rows.append(
            {
                "product_id": product_id,
                "weeks_observed": n,
                "weeks_with_sales": int(len(nonzero)),
                "mean_weekly_demand": mean,
                "std_weekly_demand": 0.0 if np.isnan(std) else std,
                "cv": (std / mean) if mean else float("inf"),
                "adi": adi,
                "cv2_sizes": cv2,
            }
        )
    out = pd.DataFrame(rows)
    out["demand_pattern"] = [classify_demand_pattern(a, c) for a, c in zip(out["adi"], out["cv2_sizes"])]
    return out


def build_stats(
    weekly: pd.DataFrame, product_stats: pd.DataFrame, first_week, last_week
) -> pd.DataFrame:
    """Join demand statistics with revenue and add the ABC revenue class."""
    stats = demand_stats(weekly, first_week, last_week).merge(product_stats, on="product_id", how="left")
    stats = stats.set_index("product_id")
    stats["abc"] = abc_classify(stats["revenue"])
    return stats.reset_index()


def reorder_policy(
    stats: pd.DataFrame,
    lead_time_days: float = DEFAULT_LEAD_TIME_DAYS,
    service_levels: dict[str, float] | float = DEFAULT_SERVICE_LEVELS,
) -> pd.DataFrame:
    """Add safety stock and reorder point (in units) to the statistics table.

    safety_stock = z * sigma_week * sqrt(lead_time_weeks)
    reorder_point = mean_week * lead_time_weeks + safety_stock

    Assumes demand is roughly normal. For intermittent or lumpy items this is only a
    rough guide, which is why the demand pattern is reported next to the result.
    """
    lt_weeks = lead_time_days / 7.0
    out = stats.copy()
    if isinstance(service_levels, dict):
        out["service_level"] = out["abc"].map(service_levels)
    else:
        out["service_level"] = service_levels
    z = out["service_level"].map(lambda p: NormalDist().inv_cdf(p))
    out["lead_time_demand"] = out["mean_weekly_demand"] * lt_weeks
    out["safety_stock"] = z * out["std_weekly_demand"] * sqrt(lt_weeks)
    out["reorder_point"] = (out["lead_time_demand"] + out["safety_stock"]).map(
        lambda v: max(0, ceil(v - 1e-9))
    )
    out["safety_stock"] = out["safety_stock"].map(lambda v: max(0, ceil(v - 1e-9)))
    return out
