"""Restaurant Performance & AI Review Insights page."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src.db import execute_readonly_query

st.set_page_config(page_title="Restaurant Insights | DinePulse AI", page_icon="🏪", layout="wide")
st.title("🏪 Restaurant Performance & AI Review Insights")


@st.cache_data(ttl=300)
def load_restaurant_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    rest_sql = """
        SELECT
            RESTAURANT_ID, RESTAURANT_NAME, CUISINE_TYPE, CITY_NAME, PRICE_TIER,
            TOTAL_ORDERS, TOTAL_REVENUE_USD, AVG_ORDER_VALUE_USD, AVG_DELIVERY_MINS,
            CANCELLATION_RATE, TOTAL_REVIEWS, AVG_RATING, AVG_SENTIMENT_SCORE,
            NEGATIVE_REVIEWS, CHURN_RISK_REVIEWS
        FROM GOLD.MART_RESTAURANT_PERFORMANCE
        ORDER BY TOTAL_REVENUE_USD DESC
        LIMIT 1000
    """
    r_cols, r_rows = execute_readonly_query(rest_sql)

    insight_sql = """
        SELECT SENTIMENT, PRIMARY_TOPIC, URGENCY, REVIEW_COUNT, CHURN_RISK_COUNT
        FROM GOLD.MART_REVIEW_INSIGHTS
        LIMIT 5000
    """
    i_cols, i_rows = execute_readonly_query(insight_sql)
    return pd.DataFrame(r_rows, columns=r_cols), pd.DataFrame(i_rows, columns=i_cols)


try:
    rest_df, insights_df = load_restaurant_data()
except Exception as exc:
    st.warning(f"Could not connect to Snowflake ({exc}). Verify `.env` credentials and run `dbt build`.")
    st.stop()

cuisines = ["All"] + sorted(rest_df["CUISINE_TYPE"].dropna().unique().tolist())
selected_cuisine = st.sidebar.selectbox("Cuisine Type", cuisines)
filtered = rest_df if selected_cuisine == "All" else rest_df[rest_df["CUISINE_TYPE"] == selected_cuisine]

col_left, col_right = st.columns(2)
with col_left:
    cuisine_rev = (
        rest_df.groupby("CUISINE_TYPE", as_index=False)["TOTAL_REVENUE_USD"]
        .sum()
        .sort_values("TOTAL_REVENUE_USD", ascending=False)
    )
    st.plotly_chart(
        px.bar(cuisine_rev, x="CUISINE_TYPE", y="TOTAL_REVENUE_USD", title="Revenue by Cuisine"),
        use_container_width=True,
    )

with col_right:
    if not insights_df.empty:
        topic_df = (
            insights_df.groupby(["PRIMARY_TOPIC", "SENTIMENT"], as_index=False)["REVIEW_COUNT"]
            .sum()
        )
        st.plotly_chart(
            px.bar(
                topic_df,
                x="PRIMARY_TOPIC",
                y="REVIEW_COUNT",
                color="SENTIMENT",
                title="AI-Classified Review Topics & Sentiment",
            ),
            use_container_width=True,
        )

st.subheader("Leaderboard")
st.dataframe(filtered.head(50), use_container_width=True, hide_index=True)
