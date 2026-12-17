# Data

The raw data is **not** stored in this repository. The marts in `data/marts/` are small
aggregated tables derived from it, so the dashboard runs without downloading anything.

## Rebuild from the source data

1. Download the *Brazilian E-Commerce Public Dataset by Olist* from Kaggle:
   https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
2. Unzip it and copy these files into `data/raw/`:
   - `olist_orders_dataset.csv`
   - `olist_order_items_dataset.csv`
   - `olist_order_payments_dataset.csv`
   - `olist_order_reviews_dataset.csv`
   - `olist_customers_dataset.csv`
   - `olist_sellers_dataset.csv`
   - `olist_products_dataset.csv`
   - `product_category_name_translation.csv`

   (`olist_geolocation_dataset.csv` is not used.)
3. Run `python -m olist.pipeline`.

## License and attribution

The dataset was released by Olist under CC BY-NC-SA 4.0: use is non-commercial, requires
attribution and share-alike. The derived marts in `data/marts/` carry the same terms.
