"""Executive KPIs page backed by GOLD.MART_CITY_DAILY_KPIS."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.db import execute_readonly_query

st.set_page_config(page_title="Executive KPIs | DinePulse AI", page_icon="📊", layout="wide")
st.title("📊 Executive KPIs")


@st.cache_data(ttl=300)
def load_city_daily_kpis() -> pd.DataFrame:
    sql = """
        SELECT
            ORDER_DATE,
            CITY_NAME,
            STATE,
            DELIVERY_ZONE_TIER,
            TOTAL_ORDERS,
            DELIVERED_ORDERS,
            CANCELLED_ORDERS,
            ON_TIME_ORDERS,
            GMV_USD,
            AVG_ORDER_VALUE_USD,
            AVG_DELIVERY_MINS,
            CANCELLATION_RATE,
            ON_TIME_DELIVERY_RATE
        FROM GOLD.MART_CITY_DAILY_KPIS
        ORDER BY ORDER_DATE DESC
        LIMIT 5000
    """
    cols, rows = execute_readonly_query(sql)
    return pd.DataFrame(rows, columns=cols)


try:
    df = load_city_daily_kpis()
except Exception as exc:
    st.warning(f"Could not connect to Snowflake ({exc}). Verify `.env` credentials and run `dbt build`.")
    st.stop()

if df.empty:
    st.info("No data found in `GOLD.MART_CITY_DAILY_KPIS` yet.")
    st.stop()

cities = ["All"] + sorted(df["CITY_NAME"].dropna().unique().tolist())
selected_city = st.sidebar.selectbox("Filter by City", cities)
filtered = df if selected_city == "All" else df[df["CITY_NAME"] == selected_city]

total_gmv = float(filtered["GMV_USD"].sum())
total_orders = int(filtered["TOTAL_ORDERS"].sum())
delivered = int(filtered["DELIVERED_ORDERS"].sum())
cancelled = int(filtered["CANCELLED_ORDERS"].sum())
on_time = int(filtered["ON_TIME_ORDERS"].sum())
avg_delivery = float(filtered["AVG_DELIVERY_MINS"].mean())

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total GMV", f"${total_gmv:,.2f}")
c2.metric("Total Orders", f"{total_orders:,}")
c3.metric("Cancellation Rate", f"{(cancelled / total_orders * 100) if total_orders else 0:.1f}%")
c4.metric("On-Time SLA (≤45m)", f"{(on_time / delivered * 100) if delivered else 0:.1f}%")

daily_agg = (
    filtered.groupby("ORDER_DATE", as_index=False)[["GMV_USD", "TOTAL_ORDERS"]]
    .sum()
    .sort_values("ORDER_DATE")
)
st.plotly_chart(
    px.line(daily_agg, x="ORDER_DATE", y="GMV_USD", title="Daily GMV Trend (USD)"),
    use_container_width=True,
)

city_agg = (
    df.groupby("CITY_NAME", as_index=False)[["GMV_USD", "TOTAL_ORDERS"]]
    .sum()
    .sort_values("GMV_USD", ascending=False)
    .head(15)
)
st.plotly_chart(
    px.bar(city_agg, x="CITY_NAME", y="GMV_USD", title="Top 15 Cities by GMV"),
    use_container_width=True,
)

st.caption(f"Average delivery time across selection: **{avg_delivery:.1f} mins**")
