"""Secure Text-to-SQL assistant using gpt-4o-mini + SELECT-only guard + read-only Snowflake role."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from config.settings import get_settings
from src.db import execute_readonly_query
from src.security.sql_guard import (
    DEFAULT_ALLOWED_TABLES,
    SQLSecurityError,
    validate_select_only,
)

SCHEMA_CONTEXT = """
You are a Snowflake SQL analyst for DinePulse AI (database: DINEPULSE_DB).
Generate ONLY a single read-only SELECT query (never DDL/DML/comments/explanations).
Use ONLY these authorized tables and columns:

1. GOLD.MART_CITY_DAILY_KPIS
   (ORDER_DATE, CITY_ID, CITY_NAME, STATE, DELIVERY_ZONE_TIER, TOTAL_ORDERS,
    DELIVERED_ORDERS, CANCELLED_ORDERS, REFUNDED_ORDERS, ON_TIME_ORDERS,
    GMV_USD, TOTAL_DISCOUNTS_USD, AVG_ORDER_VALUE_USD, AVG_DELIVERY_MINS,
    CANCELLATION_RATE, ON_TIME_DELIVERY_RATE, ACTIVE_CUSTOMERS, ACTIVE_RESTAURANTS)

2. GOLD.MART_RESTAURANT_PERFORMANCE
   (RESTAURANT_ID, RESTAURANT_NAME, CUISINE_TYPE, CITY_ID, CITY_NAME, STATE,
    PRICE_TIER, IS_CLOUD_KITCHEN, TOTAL_MENU_ITEMS, TOTAL_ORDERS, DELIVERED_ORDERS,
    CANCELLED_ORDERS, TOTAL_REVENUE_USD, AVG_ORDER_VALUE_USD, AVG_DELIVERY_MINS,
    CANCELLATION_RATE, UNIQUE_CUSTOMERS, TOTAL_REVIEWS, AVG_RATING,
    ENRICHED_REVIEWS, AVG_SENTIMENT_SCORE, NEGATIVE_REVIEWS, CHURN_RISK_REVIEWS)

3. GOLD.MART_CUSTOMER_RFM
   (CUSTOMER_ID, CITY_ID, CITY_NAME, LOYALTY_TIER, SIGNUP_DATE, LAST_ORDER_DATE,
    RECENCY_DAYS, FREQUENCY, MONETARY_USD, PROMO_ORDERS, RFM_SEGMENT)

4. GOLD.MART_REVIEW_INSIGHTS
   (REVIEW_DATE, CITY_NAME, CUISINE_TYPE, SENTIMENT, PRIMARY_TOPIC, URGENCY,
    REVIEW_COUNT, AVG_RATING, AVG_SENTIMENT_SCORE, CHURN_RISK_COUNT, AI_ENRICHED_COUNT)

5. SILVER.DIM_CITIES (CITY_ID, CITY_NAME, STATE, COUNTRY, TIMEZONE, DELIVERY_ZONE_TIER, POPULATION_BAND)
6. SILVER.DIM_RESTAURANTS (RESTAURANT_ID, RESTAURANT_NAME, CUISINE_TYPE, CITY_ID, CITY_NAME, STATE, PRICE_TIER, AVG_PREP_MINS, IS_CLOUD_KITCHEN, IS_ACTIVE)
7. SILVER.FCT_ORDERS (ORDER_ID, CUSTOMER_ID, RESTAURANT_ID, PARTNER_ID, CITY_ID, ORDER_TS, ORDER_DATE, DELIVERED_TS, DELIVERY_DURATION_MINS, IS_ON_TIME_DELIVERY, IS_DELIVERED, IS_CANCELLED, IS_REFUNDED, ORDER_STATUS, PAYMENT_METHOD, SUBTOTAL_USD, DELIVERY_FEE_USD, DISCOUNT_USD, TAX_USD, TOTAL_USD, PROMO_CODE, HAS_PROMO)
8. SILVER.FCT_REVIEWS (REVIEW_ID, ORDER_ID, CUSTOMER_ID, RESTAURANT_ID, RATING, REVIEW_TEXT, REVIEW_TS, REVIEW_DATE, SENTIMENT, SENTIMENT_SCORE, PRIMARY_TOPIC, URGENCY, IS_CHURN_RISK, AI_SUMMARY, RECOMMENDED_ACTION, IS_AI_ENRICHED)
""".strip()


@dataclass(frozen=True)
class TextToSQLResult:
    question: str
    raw_sql: str
    executed_sql: str
    columns: list[str]
    rows: list[tuple[Any, ...]]
    limit_applied: bool


def strip_markdown_fences(text: str) -> str:
    """Remove ```sql ... ``` markdown fences returned by an LLM."""
    cleaned = text.strip()
    match = re.search(r"```(?:sql)?\s*(.*?)\s*```", cleaned, flags=re.IGNORECASE | re.DOTALL)
    if match:
        return match.group(1).strip()
    return cleaned


def generate_sql(question: str, client: Any, model: str = "gpt-4o-mini") -> str:
    """Ask gpt-4o-mini to translate a business question into Snowflake SQL."""
    response = client.chat.completions.create(
        model=model,
        temperature=0.0,
        messages=[
            {"role": "system", "content": SCHEMA_CONTEXT},
            {
                "role": "user",
                "content": f"Write a Snowflake SELECT query to answer: {question}\nReturn SQL only.",
            },
        ],
    )
    return strip_markdown_fences(response.choices[0].message.content or "")


def run_text_to_sql(question: str) -> TextToSQLResult:
    """Translate natural language -> validate SELECT-only -> run with read-only Snowflake role."""
    from openai import OpenAI  # type: ignore

    settings = get_settings()
    if not settings.openai.api_key:
        raise ValueError("OPENAI_API_KEY is required for the Text-to-SQL assistant.")

    client = OpenAI(api_key=settings.openai.api_key)
    raw_sql = generate_sql(question, client=client, model=settings.openai.chat_model)

    guarded = validate_select_only(
        raw_sql,
        max_rows=settings.sql_max_row_limit,
        allowed_tables=DEFAULT_ALLOWED_TABLES,
    )
    columns, rows = execute_readonly_query(guarded.sanitized_sql)
    return TextToSQLResult(
        question=question,
        raw_sql=raw_sql,
        executed_sql=guarded.sanitized_sql,
        columns=columns,
        rows=rows,
        limit_applied=guarded.was_limit_applied,
    )


__all__ = [
    "SCHEMA_CONTEXT",
    "SQLSecurityError",
    "TextToSQLResult",
    "generate_sql",
    "run_text_to_sql",
    "strip_markdown_fences",
]
