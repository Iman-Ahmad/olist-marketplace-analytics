"""End-to-end pipeline: raw CSV -> cleaned parquet -> DuckDB SQL marts -> parquet marts.

Run:  python -m olist.pipeline            (expects the Kaggle CSVs in data/raw/)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import duckdb
import pandas as pd

from . import cleaning, config, inventory


def _run_sql_files(con: duckdb.DuckDBPyConnection, sql_dir: Path, params: dict) -> None:
    for path in sorted(sql_dir.glob("*.sql")):
        con.execute(path.read_text().format(**params))


def run_from_frames(
    raw: dict[str, pd.DataFrame],
    processed_dir: Path,
    marts_dir: Path,
    *,
    window_start: str = config.WINDOW_START,
    window_end: str = config.WINDOW_END,
    min_units: int = config.MIN_UNITS_FOR_PLANNING,
    sql_dir: Path = config.SQL_DIR,
) -> dict[str, pd.DataFrame]:
    """Run the whole pipeline on in-memory raw tables and write all outputs."""
    processed_dir, marts_dir = Path(processed_dir), Path(marts_dir)
    processed_dir.mkdir(parents=True, exist_ok=True)
    marts_dir.mkdir(parents=True, exist_ok=True)

    quality = cleaning.build_quality_report(raw)
    clean = cleaning.clean_all(raw)
    for name, df in clean.items():
        df.to_parquet(processed_dir / f"{name}.parquet", index=False)

    first_week, last_week = inventory.full_week_range(window_start, window_end)
    params = {
        "window_start": window_start,
        "window_end": window_end,
        "min_units": int(min_units),
        "first_week": first_week.date().isoformat(),
        "last_week": last_week.date().isoformat(),
    }

    con = duckdb.connect(":memory:")
    try:
        for name, df in clean.items():
            con.register(f"_{name}", df)
            con.execute(f"CREATE TABLE {name} AS SELECT * FROM _{name}")
        _run_sql_files(con, sql_dir, params)
        marts = {
            row[0]: con.execute(f"SELECT * FROM {row[0]}").df()
            for row in con.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_name LIKE 'mart_%' ORDER BY 1"
            ).fetchall()
        }
    finally:
        con.close()

    # Python step: demand statistics and ABC class and demand pattern for the qualifying products.
    weekly = marts["mart_product_weekly_demand"].assign(
        week_start=lambda d: pd.to_datetime(d["week_start"])
    )
    if len(weekly):
        marts["mart_inventory_stats"] = inventory.build_stats(
            weekly, marts["mart_product_stats"], first_week, last_week
        )
    else:
        marts["mart_inventory_stats"] = pd.DataFrame()

    for name, df in marts.items():
        df.to_parquet(marts_dir / f"{name}.parquet", index=False)

    metadata = {
        "window_start": window_start,
        "window_end": window_end,
        "first_full_week": params["first_week"],
        "last_full_week": params["last_week"],
        "min_units_for_planning": int(min_units),
        "products_in_planning": int(len(marts["mart_inventory_stats"])),
    }
    (marts_dir / "data_quality.json").write_text(json.dumps(quality, indent=2))
    (marts_dir / "run_metadata.json").write_text(json.dumps(metadata, indent=2))
    return marts


def run_pipeline(raw_dir: Path = config.RAW_DIR, **kwargs) -> dict[str, pd.DataFrame]:
    raw = cleaning.load_raw(raw_dir)
    return run_from_frames(
        raw,
        kwargs.pop("processed_dir", config.PROCESSED_DIR),
        kwargs.pop("marts_dir", config.MARTS_DIR),
        **kwargs,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the Olist analytics marts.")
    parser.add_argument("--raw", type=Path, default=config.RAW_DIR, help="folder with the Kaggle CSVs")
    parser.add_argument("--min-units", type=int, default=config.MIN_UNITS_FOR_PLANNING)
    args = parser.parse_args()
    marts = run_pipeline(args.raw, min_units=args.min_units)
    for name, df in marts.items():
        print(f"{name:32s} {len(df):>7,} rows")


if __name__ == "__main__":
    main()
