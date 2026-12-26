"""DinePulse AI - Streamlit Analytics & GenAI Dashboard Entrypoint."""

from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="DinePulse AI — Food-Delivery Analytics",
    page_icon="🍽️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("🍽️ DinePulse AI")
st.subheader("Food-Delivery Data Warehouse & GenAI Analytics Platform")

st.markdown(
    """
Welcome to **DinePulse AI**, powered by a **Medallion Architecture** on **Snowflake** (`BRONZE → SILVER → GOLD`),
transformed with **dbt**, orchestrated with **Apache Airflow**, and enriched by **OpenAI**.

Use the sidebar to explore each module:
- **Executive KPIs** — Daily GMV, order volume, AOV, cancellation rate, and on-time delivery SLA.
- **Restaurant Insights** — Top & bottom performers, cuisine trends, AI sentiment scores, and churn-risk flags.
- **RAG Review Q&A** — Ask natural-language questions over customer reviews retrieved via `text-embedding-3-small` with inline `[review_id]` citations.
- **Text-to-SQL Assistant** — Convert plain-English questions into Snowflake SQL secured by a strict **SELECT-only guard** and the **`DINEPULSE_AI_READONLY_ROLE`**.
"""
)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Warehouse Layers", "Bronze → Silver → Gold")
col2.metric("Source Datasets", "7 Relational CSVs")
col3.metric("Enrichment Model", "gpt-4o-mini (JSON)")
col4.metric("Embeddings Model", "text-embedding-3-small")

st.info(
    "All dashboard queries run under Snowflake's strictly read-only role (`DINEPULSE_AI_READONLY_ROLE`) "
    "with SELECT access restricted to curated `SILVER` and `GOLD` schemas."
)
