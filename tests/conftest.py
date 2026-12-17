"""A tiny hand-made Olist-shaped dataset where every expected result is known."""
import pandas as pd
import pytest


def make_raw() -> dict[str, pd.DataFrame]:
    purchase = {
        "o1": "2017-01-03 10:00:00", "o2": "2017-01-10 10:00:00", "o3": "2017-01-17 10:00:00",
        "o4": "2017-01-24 10:00:00", "o5": "2017-01-31 10:00:00", "o6": "2017-02-07 10:00:00",
        "o7": "2017-02-14 10:00:00", "o8": "2017-02-21 10:00:00", "o9": "2017-02-28 10:00:00",
        "o10": "2017-03-07 10:00:00", "o11": "2017-03-14 10:00:00", "o12": "2017-03-21 10:00:00",
        "o13": "2016-12-20 10:00:00",  # outside the analysis window
    }
    rows = []
    for oid, ts in purchase.items():
        t = pd.Timestamp(ts)
        status, delivered = "delivered", t + pd.Timedelta(days=8)
        if oid == "o2":
            delivered = t + pd.Timedelta(days=14)   # 4.4 days after the estimate
        if oid == "o3":
            delivered = t + pd.Timedelta(days=12)   # 2.4 days after the estimate
        if oid == "o11":
            status, delivered = "canceled", pd.NaT
        if oid == "o12":
            status, delivered = "shipped", pd.NaT
        rows.append(
            {
                "order_id": oid, "customer_id": f"c{oid[1:]}", "order_status": status,
                "order_purchase_timestamp": ts, "order_approved_at": ts,
                "order_delivered_carrier_date": str(t + pd.Timedelta(days=1)),
                "order_delivered_customer_date": None if pd.isna(delivered) else str(delivered),
                "order_estimated_delivery_date": str((t + pd.Timedelta(days=10)).normalize()),
            }
        )
    orders = pd.DataFrame(rows)

    # c1 and c2 are the same person -> one repeat customer
    customers = pd.DataFrame(
        {
            "customer_id": [f"c{i}" for i in range(1, 14)],
            "customer_unique_id": ["u1", "u1"] + [f"u{i}" for i in range(3, 14)],
            "customer_zip_code_prefix": 1000,
            "customer_city": "sao paulo",
            "customer_state": "SP",
        }
    )

    items = []
    for oid in purchase:                      # every order has one unit of P1 (price 100)
        items.append((oid, 1, "P1", "S1", 100.0, 10.0))
    for oid in ("o1", "o2", "o3"):            # three orders also have P2 (price 50)
        items.append((oid, 2, "P2", "S2", 50.0, 5.0))
    items.append(("o4", 2, "P3", "S2", 10.0, 2.0))
    order_items = pd.DataFrame(
        items, columns=["order_id", "order_item_id", "product_id", "seller_id", "price", "freight_value"]
    ).assign(shipping_limit_date="2017-12-31 00:00:00")

    payments = pd.DataFrame(
        {"order_id": list(purchase), "payment_sequential": 1, "payment_type": "credit_card",
         "payment_installments": 1, "payment_value": 110.0}
    )

    # o1 has two reviews: the later one (score 5) must win. o2 late -> 2, o3 late -> 3.
    reviews = pd.DataFrame(
        [
            ("r1a", "o1", 1, "2017-01-12 00:00:00", "2017-01-12 10:00:00"),
            ("r1b", "o1", 5, "2017-01-13 00:00:00", "2017-01-13 10:00:00"),
            ("r2", "o2", 2, "2017-01-25 00:00:00", "2017-01-25 10:00:00"),
            ("r3", "o3", 3, "2017-01-30 00:00:00", "2017-01-30 10:00:00"),
        ]
        + [(f"r{i}", f"o{i}", 5, "2017-03-01 00:00:00", "2017-03-01 10:00:00") for i in range(4, 11)],
        columns=["review_id", "order_id", "review_score", "review_creation_date", "review_answer_timestamp"],
    ).assign(review_comment_title=None, review_comment_message=None)

    sellers = pd.DataFrame(
        {"seller_id": ["S1", "S2"], "seller_zip_code_prefix": 1000,
         "seller_city": "campinas", "seller_state": "SP"}
    )
    products = pd.DataFrame(
        {
            "product_id": ["P1", "P2", "P3"],
            "product_category_name": ["cat_a", "pc_gamer", None],
            "product_name_lenght": [10.0, 10.0, None],
            "product_description_lenght": [100.0, 100.0, None],
            "product_photos_qty": [1.0, 1.0, None],
            "product_weight_g": 100.0, "product_length_cm": 10.0,
            "product_height_cm": 10.0, "product_width_cm": 10.0,
        }
    )
    translation = pd.DataFrame(
        {"product_category_name": ["cat_a"], "product_category_name_english": ["category_a"]}
    )
    return {
        "orders": orders, "order_items": order_items, "payments": payments, "reviews": reviews,
        "customers": customers, "sellers": sellers, "products": products, "translation": translation,
    }


@pytest.fixture
def raw():
    return make_raw()
