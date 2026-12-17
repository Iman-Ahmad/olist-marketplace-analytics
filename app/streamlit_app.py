"""Olist marketplace analytics dashboard.  Run:  streamlit run app/streamlit_app.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd  # noqa: E402
import plotly.express as px  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402
from plotly.subplots import make_subplots  # noqa: E402

from olist import config  # noqa: E402
from olist.inventory import reorder_policy  # noqa: E402

MARTS = ROOT / "data" / "marts"
INK, TEAL, RED, AMBER, GREY = "#16212C", "#0E7C86", "#D1495B", "#EDAE49", "#9AA5B1"
TIER_COLORS = {"Strong": TEAL, "Average": GREY, "At risk": RED}
BUCKET_COLORS = {"On time or early": TEAL, "1-3 days late": AMBER, "4-7 days late": "#E07A3F", "8+ days late": RED}

st.set_page_config(page_title="Olist marketplace analytics", page_icon=None, layout="wide")

if not (MARTS / "mart_kpis.parquet").exists():
    st.error("No data found. Run `python -m olist.pipeline` first (see the README).")
    st.stop()


@st.cache_data
def load(name: str) -> pd.DataFrame:
    df = pd.read_parquet(MARTS / f"{name}.parquet")
    if "month" in df.columns:
        df["month"] = pd.to_datetime(df["month"])
    return df


@st.cache_data
def load_json(name: str) -> dict:
    return json.loads((MARTS / name).read_text())


def style(fig: go.Figure, height: int = 400) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=40, b=10), font=dict(color=INK, size=13),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", y=-0.15, x=0),
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#E6EAEE")
    return fig


def brl(value: float) -> str:
    return f"R$ {value / 1e6:,.1f}M" if abs(value) >= 1e6 else f"R$ {value:,.0f}"


meta = load_json("run_metadata.json")
kpi = load("mart_kpis").iloc[0]

st.sidebar.title("Olist marketplace analytics")
st.sidebar.caption(
    f"Orders from {meta['window_start']} to {meta['window_end']}. "
    "Amounts are in Brazilian reais (R$)."
)
page = st.sidebar.radio(
    "Section",
    ["Overview", "Categories", "Delivery and reviews", "Sellers", "Inventory planning", "Data and method"],
)
st.sidebar.caption(
    "Data: Olist Brazilian E-Commerce Public Dataset (Kaggle), CC BY-NC-SA 4.0."
)

# ------------------------------------------------------------------ Overview
if page == "Overview":
    st.title("How the marketplace grew, and where service slipped")
    c = st.columns(6)
    c[0].metric("Product revenue", brl(kpi["gmv"]))
    c[1].metric("Orders", f"{int(kpi['orders']):,}")
    c[2].metric("Avg order value", f"R$ {kpi['gmv'] / kpi['orders']:,.0f}")
    c[3].metric("Late deliveries", f"{kpi['late_delivery_rate']:.1%}")
    c[4].metric("Avg review", f"{kpi['avg_review_score']:.2f} / 5")
    c[5].metric("Repeat customers", f"{kpi['repeat_customer_rate']:.1%}")

    sales, delivery = load("mart_monthly_sales"), load("mart_monthly_delivery")
    df = sales.merge(delivery[["month", "late_rate", "avg_review_score"]], on="month")
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=df["month"], y=df["gmv"], name="Product revenue (R$)", marker_color=TEAL, secondary_y=False)
    fig.add_scatter(
        x=df["month"], y=df["late_rate"], name="Late delivery rate", mode="lines+markers",
        line=dict(color=RED, width=3), secondary_y=True,
    )
    peak = df.loc[df["gmv"].idxmax()]
    fig.add_annotation(
        x=peak["month"], y=peak["gmv"], text=f"Peak month: {peak['month']:%b %Y}", showarrow=True,
        arrowhead=2, ay=-40, font=dict(color=INK),
    )
    fig.update_yaxes(title_text="Revenue (R$)", secondary_y=False)
    fig.update_yaxes(title_text="Late delivery rate", tickformat=".0%", secondary_y=True, showgrid=False)
    st.plotly_chart(style(fig, 440), use_container_width=True)

    worst = df.loc[df["late_rate"].idxmax()]
    st.markdown(
        f"- Revenue grew from {brl(df['gmv'].iloc[0])} in {df['month'].iloc[0]:%b %Y} to "
        f"{brl(peak['gmv'])} in {peak['month']:%b %Y}, the peak month.\n"
        f"- The late delivery rate was highest in {worst['month']:%b %Y} "
        f"({worst['late_rate']:.1%}), against {kpi['late_delivery_rate']:.1%} overall.\n"
        f"- Only {kpi['repeat_customer_rate']:.1%} of customers ordered more than once, "
        "so growth depended on winning new customers."
    )

# ---------------------------------------------------------------- Categories
elif page == "Categories":
    st.title("Revenue is concentrated in a few categories")
    cat = load("mart_category_sales")
    top_group = cat[cat["pareto_group"] == "Top 80% of revenue"]
    st.metric("Categories that make up 80% of revenue", f"{len(top_group)} of {len(cat)}")
    n = st.slider("Categories to show", 5, 30, 15)
    view = cat.head(n)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(x=view["category"], y=view["gmv"], name="Revenue (R$)", marker_color=TEAL, secondary_y=False)
    fig.add_scatter(
        x=view["category"], y=view["cum_share"], name="Cumulative share", mode="lines+markers",
        line=dict(color=AMBER, width=3), secondary_y=True,
    )
    fig.add_hline(y=0.8, line_dash="dot", line_color=GREY, secondary_y=True)
    fig.update_yaxes(title_text="Revenue (R$)", secondary_y=False)
    fig.update_yaxes(tickformat=".0%", range=[0, 1.02], secondary_y=True, showgrid=False)
    fig.update_xaxes(tickangle=-40)
    st.plotly_chart(style(fig, 460), use_container_width=True)
    st.dataframe(
        view[["rank", "category", "gmv", "gmv_share", "orders", "avg_price"]].rename(
            columns={"gmv": "revenue (R$)", "gmv_share": "revenue share", "avg_price": "avg price (R$)"}
        ),
        hide_index=True, use_container_width=True,
        column_config={
            "revenue (R$)": st.column_config.NumberColumn(format="%.0f"),
            "revenue share": st.column_config.NumberColumn(format="percent"),
            "avg price (R$)": st.column_config.NumberColumn(format="%.0f"),
        },
    )

# ------------------------------------------------------- Delivery and reviews
elif page == "Delivery and reviews":
    st.title("Late deliveries are what customers punish")
    d = load("mart_delivery_review")
    on_time, worst = d.iloc[0], d.iloc[-1]
    st.markdown(
        f"Orders that arrived on time scored **{on_time['avg_review_score']:.2f}** on average. "
        f"Orders that arrived more than a week late scored **{worst['avg_review_score']:.2f}**, and "
        f"{worst['share_one_star']:.0%} of them got a one-star review (against {on_time['share_one_star']:.0%} "
        "for on-time orders)."
    )
    fig = px.bar(
        d, x="bucket", y="avg_review_score", text=d["avg_review_score"].round(2),
        color="bucket", color_discrete_map=BUCKET_COLORS, custom_data=["orders", "share_one_star"],
    )
    fig.update_traces(
        textposition="outside",
        hovertemplate="%{x}<br>Avg review %{y:.2f}<br>%{customdata[0]:,} orders<br>"
        "One-star share %{customdata[1]:.1%}<extra></extra>",
    )
    fig.update_layout(showlegend=False, xaxis_title=None, yaxis_title="Average review score")
    fig.update_yaxes(range=[0, 5.2])
    st.plotly_chart(style(fig, 380), use_container_width=True)

    left, right = st.columns(2)
    states = load("mart_state_delivery").sort_values("late_rate", ascending=False).head(10)
    f1 = px.bar(
        states.sort_values("late_rate"), x="late_rate", y="state", orientation="h",
        text=states.sort_values("late_rate")["late_rate"].map("{:.0%}".format),
        custom_data=["avg_delivery_days", "delivered_orders"], color_discrete_sequence=[RED],
        title="States with the highest late-delivery rate",
    )
    f1.update_traces(
        hovertemplate="%{y}<br>Late rate %{x:.1%}<br>Avg delivery %{customdata[0]:.1f} days<br>"
        "%{customdata[1]:,} orders<extra></extra>"
    )
    f1.update_traces(textposition="outside")
    f1.update_layout(xaxis_title=None, yaxis_title=None)
    f1.update_xaxes(tickformat=".0%", range=[0, states["late_rate"].max() * 1.15])
    left.plotly_chart(style(f1, 380), use_container_width=True)

    m = load("mart_monthly_delivery")
    f2 = make_subplots(specs=[[{"secondary_y": True}]])
    f2.add_scatter(x=m["month"], y=m["late_rate"], name="Late rate", line=dict(color=RED, width=3), secondary_y=False)
    f2.add_scatter(x=m["month"], y=m["avg_review_score"], name="Avg review", line=dict(color=TEAL, width=3), secondary_y=True)
    f2.update_yaxes(tickformat=".0%", title_text="Late rate", secondary_y=False)
    f2.update_yaxes(title_text="Avg review", range=[3.5, 4.5], dtick=0.25, secondary_y=True, showgrid=False)
    f2.update_layout(title="Late rate and review score by month")
    right.plotly_chart(style(f2, 380), use_container_width=True)
    st.caption(
        "Late means the order arrived after the estimated delivery date shown at purchase. Remote states "
        "get longer estimates, so a state can be slow overall and still rarely late."
    )

# ------------------------------------------------------------------- Sellers
elif page == "Sellers":
    st.title("Seller scorecard")
    s = load("mart_seller_scorecard")
    min_orders = st.slider("Minimum orders per seller", 30, 300, 30)
    tiers = st.multiselect("Tier", ["Strong", "Average", "At risk"], default=["Strong", "Average", "At risk"])
    view = s[(s["orders"] >= min_orders) & s["tier"].isin(tiers)]

    risk = s[s["tier"] == "At risk"]
    c = st.columns(3)
    c[0].metric("Sellers shown", f"{len(view):,}")
    c[1].metric("At-risk sellers", f"{len(risk):,}")
    c[2].metric("Their share of all revenue", f"{risk['gmv'].sum() / s['gmv'].sum():.1%}")

    plot = view.dropna(subset=["late_delivery_rate", "avg_review_score"])
    fig = px.scatter(
        plot, x="late_delivery_rate", y="avg_review_score", size="gmv", color="tier",
        color_discrete_map=TIER_COLORS, size_max=28, opacity=0.75,
        hover_data={"seller_id": True, "orders": True, "gmv": ":,.0f", "seller_state": True},
        labels={"late_delivery_rate": "Late delivery rate", "avg_review_score": "Average review"},
    )
    fig.update_xaxes(tickformat=".0%")
    st.plotly_chart(style(fig, 460), use_container_width=True)
    st.caption(
        "Tiers are a simple rule, only for sellers with 30+ orders: At risk = average review below 3.8 or more "
        "than 15% late; Strong = average review of 4.3+ and at most 5% late."
    )
    table = view.sort_values("gmv", ascending=False).head(500)
    st.dataframe(
        table[["seller_id", "seller_state", "tier", "orders", "gmv", "late_delivery_rate",
               "late_handover_rate", "cancel_rate", "avg_review_score"]],
        hide_index=True, use_container_width=True,
        column_config={
            "gmv": st.column_config.NumberColumn("revenue (R$)", format="%.0f"),
            "late_delivery_rate": st.column_config.NumberColumn(format="percent"),
            "late_handover_rate": st.column_config.NumberColumn(format="percent"),
            "cancel_rate": st.column_config.NumberColumn(format="percent"),
            "avg_review_score": st.column_config.NumberColumn(format="%.2f"),
        },
    )
    st.download_button("Download scorecard (CSV)", view.to_csv(index=False).encode(), "seller_scorecard.csv", "text/csv")

# --------------------------------------------------------- Inventory planning
elif page == "Inventory planning":
    st.title("Reorder planning for products with enough history")
    stats = load("mart_inventory_stats")
    weeks = int(stats["weeks_observed"].iloc[0])
    st.info(
        "The dataset has sales but no stock levels or supplier lead times. These are planning "
        "recommendations computed from past demand, using the lead time and service levels you set below."
    )
    with st.expander("Assumptions", expanded=True):
        a, b, c3, d = st.columns(4)
        lead = a.slider("Lead time (days)", 3, 60, config.DEFAULT_LEAD_TIME_DAYS)
        sl = {
            "A": b.slider("Service level, class A", 0.80, 0.999, config.DEFAULT_SERVICE_LEVELS["A"]),
            "B": c3.slider("Service level, class B", 0.80, 0.999, config.DEFAULT_SERVICE_LEVELS["B"]),
            "C": d.slider("Service level, class C", 0.80, 0.999, config.DEFAULT_SERVICE_LEVELS["C"]),
        }
    plan = reorder_policy(stats, lead, sl)

    k = st.columns(3)
    k[0].metric("Products modelled", f"{len(plan):,}")
    k[1].metric("Intermittent or lumpy demand", f"{plan['demand_pattern'].isin(['intermittent', 'lumpy']).mean():.0%}")
    k[2].metric("Median weeks with sales", f"{int(plan['weeks_with_sales'].median())} of {weeks}")

    order = [p for p in ["smooth", "erratic", "intermittent", "lumpy"]]
    matrix = pd.crosstab(plan["abc"], plan["demand_pattern"]).reindex(columns=order, fill_value=0)
    fig = px.imshow(matrix, text_auto=True, color_continuous_scale=["#EAF4F5", TEAL], aspect="auto",
                    labels=dict(x="Demand pattern", y="Revenue class", color="Products"))
    fig.update_layout(coloraxis_showscale=False, title="Products by revenue class and demand pattern")
    st.plotly_chart(style(fig, 280), use_container_width=True)
    st.caption(
        "A = products that make up the first 80% of revenue, B = the next 15%, C = the last 5%. "
        "Intermittent and lumpy items sell in only a few weeks, so the normal-demand formula below is a rough guide for them."
    )

    f1, f2, f3 = st.columns(3)
    cats = f1.multiselect("Category", sorted(plan["category"].unique()))
    abcs = f2.multiselect("Revenue class", ["A", "B", "C"])
    pats = f3.multiselect("Demand pattern", order)
    view = plan
    if cats:
        view = view[view["category"].isin(cats)]
    if abcs:
        view = view[view["abc"].isin(abcs)]
    if pats:
        view = view[view["demand_pattern"].isin(pats)]
    view = view.sort_values("revenue", ascending=False)
    show = view.assign(product=view["product_id"].str[:8])[
        ["product", "category", "abc", "demand_pattern", "units", "weeks_with_sales",
         "mean_weekly_demand", "safety_stock", "reorder_point"]
    ]
    st.dataframe(
        show, hide_index=True, use_container_width=True,
        column_config={
            "mean_weekly_demand": st.column_config.NumberColumn("avg units / week", format="%.2f"),
            "reorder_point": st.column_config.NumberColumn("reorder point (units)"),
            "safety_stock": st.column_config.NumberColumn("safety stock (units)"),
        },
    )
    st.download_button("Download plan (CSV)", view.to_csv(index=False).encode(), "reorder_plan.csv", "text/csv")
    with st.expander("How the reorder point is calculated"):
        st.latex(r"\text{safety stock} = z \cdot \sigma_{week} \cdot \sqrt{L}")
        st.latex(r"\text{reorder point} = \mu_{week} \cdot L + \text{safety stock}")
        st.markdown(
            "L is the lead time in weeks, mu and sigma are the mean and standard deviation of weekly demand "
            "(weeks without sales count as zero), and z comes from the service level. "
            "Order again when stock on hand plus stock on order falls to the reorder point."
        )

# ------------------------------------------------------------ Data and method
else:
    st.title("Data and method")
    q = load_json("data_quality.json")
    st.markdown(
        f"**Window:** {meta['window_start']} to {meta['window_end']}. Earlier months have almost no orders and the "
        "last weeks of the dataset are incomplete.  \n"
        "**Revenue** is product price for orders that were not canceled or unavailable. Freight is reported separately.  \n"
        "**Customers** are counted by `customer_unique_id`; `customer_id` changes with every order."
    )
    st.subheader("Data quality issues found in the raw files")
    issues = pd.DataFrame(
        [
            ("Orders with no items", q["orders_without_items"]),
            ("Orders with no review", q["orders_without_review"]),
            ("Orders with more than one review (latest kept)", q["orders_with_multiple_reviews"]),
            ("Products with no category", q["products_missing_category"]),
            ("Categories missing an English name", len(q["categories_missing_translation"])),
            ("Orders where payments differ from items + freight by more than R$ 1", q["orders_payment_mismatch_over_1"]),
            ("Orders handed to the carrier before they were placed", q["carrier_date_before_purchase"]),
            ("Delivered orders with no delivery date", q["delivered_without_delivery_date"]),
            ("Order lines where freight costs more than the product", q["items_freight_above_price"]),
            ("Payments of zero value", q["zero_value_payments"]),
        ],
        columns=["Issue", "Rows"],
    )
    st.dataframe(issues, hide_index=True, use_container_width=True)
    st.subheader("Limitations")
    st.markdown(
        "- Olist is a marketplace: sellers hold the stock. Reorder points are planning guidance from demand, not actual inventory.\n"
        f"- Only {meta['products_in_planning']} products had at least {meta['min_units_for_planning']} units sold, "
        "so most of the catalogue is too sparse to model.\n"
        "- Seller metrics give each seller on an order the order's delivery outcome and review.\n"
        "- The data covers 2017 to 2018 and one marketplace, so patterns may not hold elsewhere."
    )
