# Olist Marketplace Analytics

Sales, delivery performance, seller quality and inventory planning for a Brazilian e-commerce
marketplace, built end to end: raw CSVs, cleaning, SQL marts, a tested Python layer and an
interactive Streamlit dashboard.

![Overview](docs/screenshots/overview.png)

## What I found

The analysis covers about 98,000 orders from January 2017 to August 2018 (R$ 13.4M in product revenue).

- **Late delivery is what customers punish.** Orders that arrived on time averaged 4.29 stars. Orders
  more than a week late averaged 1.73, and 69% of them got a one-star review, against 7% for on-time orders.
- **Black Friday 2017 coincided with a service dip.** November 2017 was the peak revenue month
  (R$ 1.00M, up 52% on October), while the late-delivery rate rose from 5.3% to 14.3% and the average
  review fell from 4.21 to 3.99. The worst month was March 2018, with 21.4% of deliveries late.
- **Revenue is concentrated.** 18 of 74 product categories generate 80% of revenue.
- **A small group of sellers drags quality down.** Among the 633 sellers with at least 30 orders, 110 are
  flagged "at risk" (average review below 3.8 or more than 15% late). They account for 10.2% of all revenue,
  and their late rate averages 14.6% against 2.3% for the strongest sellers.
- **Customers rarely come back.** Only 3.0% ordered more than once, so growth depended on new customers.
- **Most products are too sparse to forecast.** Only 380 of 32,951 products sold 30 or more units
  (together 19% of revenue). Of those, 99% have intermittent or lumpy demand: the median product sold in
  23 of 86 weeks.

## The dashboard

| Delivery and reviews | Seller scorecard |
|---|---|
| ![Delivery](docs/screenshots/delivery.png) | ![Sellers](docs/screenshots/sellers.png) |

The inventory page has sliders for lead time and service level, so the reorder points update as you change the assumptions.

![Inventory](docs/screenshots/inventory.png)

## How it works

```
data/raw (Kaggle CSVs)
   │  cleaning.py       fix columns, parse dates, keep one review per order, flag anomalies
   ▼
data/processed (parquet)
   │  sql/*.sql         DuckDB: fact tables, then one mart per question
   ▼
data/marts (parquet)    revenue, categories, delivery, sellers, product demand
   │  inventory.py      weekly demand statistics, ABC class, demand pattern
   ▼
app/streamlit_app.py    dashboard; reorder points are computed live from the sliders
```

## Run it

```bash
pip install -r requirements.txt
streamlit run app/streamlit_app.py      # works immediately: the marts are included
```

To rebuild everything from the source data, follow [data/README.md](data/README.md), then:

```bash
python -m olist.pipeline
python -m pytest -q
```

Set `PYTHONPATH=src` if you have not installed the package (`pip install -e .` also works).

## Project structure

```
src/olist/
  cleaning.py         load and clean the raw tables, build the data-quality report
  pipeline.py         orchestrates cleaning, SQL and export
  inventory.py        demand statistics, ABC class, demand pattern, reorder policy
  stock_snapshot.py   the original stock-snapshot script, refactored (see "History")
sql/                  01 fact tables, 02 sales, 03 delivery, 04 sellers, 05 product demand
app/streamlit_app.py  the dashboard
tests/                36 tests, including the full SQL pipeline on a hand-built dataset
legacy/               the original first script, unchanged
```

## Method and decisions

- **Window:** January 2017 to August 2018. The marketplace barely had orders in 2016, and the last weeks of the data are incomplete.
- **Revenue** is product price on orders that were not canceled or unavailable. Freight is reported separately.
- **Customers** are counted by `customer_unique_id`. `customer_id` changes with every order, so using it
  gives 99,441 "customers" instead of the real 96,096.
- **Late** means delivered after the estimated delivery date shown at purchase.
- **Seller tiers** are a transparent rule on sellers with 30+ orders, not a model. An order's delivery
  outcome and review are attributed to every seller on it (about 10% of orders have more than one item).
- **Inventory planning.** Olist data has sales but no stock levels or supplier lead times, so this is not
  an inventory report. For products with 30+ units sold, the pipeline computes weekly demand
  (weeks without sales count as zero), classifies revenue (ABC) and demand pattern (Syntetos-Boylan:
  smooth, erratic, intermittent, lumpy), and derives
  `safety stock = z * sigma_week * sqrt(L)` and `reorder point = mu_week * L + safety stock`.
  Lead time and service levels are editable assumptions.
- **Why not ABC-XYZ?** I tried it. With weekly demand 376 of 380 products have a coefficient of variation
  above 1 (class Z), and with 4-week buckets still 343, so XYZ carried no information here. The demand
  pattern separates the products (215 intermittent, 160 lumpy), so I used it instead.
- **Limitation:** the reorder formula assumes roughly normal demand, which is a rough guide for intermittent items.

## Data quality issues found

| Issue | Rows |
|---|---|
| Orders with no items | 775 |
| Orders with more than one review (latest kept) | 547 |
| Products with no category | 610 |
| Orders where payments differ from items + freight by more than R$ 1 | 249 |
| Orders handed to the carrier before they were placed | 166 |
| Order lines where freight costs more than the product | 4,124 |
| Delivered orders with no delivery date | 8 |

The full list is in the dashboard ("Data and method") and in `data/marts/data_quality.json`.

## Tests

`python -m pytest -q` runs 36 tests. The key one runs the whole SQL pipeline on a 13-order dataset
built by hand, where the expected revenue, late rate, review buckets and product classes are known in
advance. I also checked the main marts against an independent pandas calculation on the full data
(revenue, order count, late rate, average review, customers and repeat rate all matched exactly).
A smoke test opens every dashboard section. CI runs everything on each push.

## History

This repository began as a 6-product stock script written while learning pandas. That code is kept
in `legacy/`, and its logic lives on in `src/olist/stock_snapshot.py`. Its messy sample CSV (a duplicate,
a `29.99 USD` price, a missing value) is now the test fixture for `tests/test_stock_snapshot.py`.

## Next steps

- Weekly demand forecasting with backtesting for the products that have enough history.
- A Vue frontend on a FastAPI backend serving the same marts.

## Data and license

Data: *Brazilian E-Commerce Public Dataset by Olist* (Kaggle), CC BY-NC-SA 4.0, non-commercial use.
Code: MIT.
