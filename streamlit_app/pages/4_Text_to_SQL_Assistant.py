"""Secure Text-to-SQL Assistant page with SELECT-only guard & read-only Snowflake role."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.genai.text_to_sql import SQLSecurityError, run_text_to_sql
from src.security.sql_guard import DEFAULT_ALLOWED_TABLES, validate_select_only

st.set_page_config(page_title="Text-to-SQL Assistant | DinePulse AI", page_icon="🧠", layout="wide")
st.title("🧠 Secure Text-to-SQL Assistant")
st.caption(
    "Defense-in-depth security: every generated query is validated by the **SELECT-only SQL guard** "
    "(blocking DDL/DML/multi-statements/system calls) AND executed under Snowflake's read-only "
    "`DINEPULSE_AI_READONLY_ROLE`."
)

tab_ask, tab_guard = st.tabs(["Ask in Natural Language", "Test SELECT-Only Guard"])

with tab_ask:
    st.markdown("**Example prompts:**")
    st.markdown(
        "- Top 10 cities by total GMV and average delivery time\n"
        "- Which cuisines have the highest cancellation rate?\n"
        "- Count customers by RFM segment and loyalty tier\n"
        "- Show the top complaint topics with churn-risk reviews"
    )
    question = st.text_area(
        "Your analytics question",
        placeholder="Top 10 restaurants by revenue with at least 10 reviews",
        height=90,
    )
    if st.button("Generate & Run SQL", type="primary") and question.strip():
        with st.spinner("Generating SQL, applying security guard, and querying Snowflake..."):
            try:
                res = run_text_to_sql(question.strip())
            except SQLSecurityError as exc:
                st.error(f"Blocked by SELECT-only guard: {exc}")
                st.stop()
            except Exception as exc:
                st.error(f"Query execution failed: {exc}")
                st.stop()

        st.success("Passed SELECT-only guard and executed on read-only role.")
        st.code(res.executed_sql, language="sql")
        if res.limit_applied:
            st.caption("A safety row LIMIT cap was automatically applied.")

        df = pd.DataFrame(res.rows, columns=res.columns)
        st.dataframe(df, use_container_width=True, hide_index=True)

with tab_guard:
    sample_sql = st.text_area(
        "Paste any SQL query to verify how the SELECT-only guard evaluates it",
        value="SELECT CITY_NAME, SUM(GMV_USD) AS TOTAL_GMV FROM GOLD.MART_CITY_DAILY_KPIS GROUP BY 1",
        height=120,
    )
    if st.button("Validate SQL"):
        try:
            checked = validate_select_only(
                sample_sql,
                max_rows=500,
                allowed_tables=DEFAULT_ALLOWED_TABLES,
            )
            st.success("ALLOWED — safe read-only query.")
            st.code(checked.sanitized_sql, language="sql")
        except SQLSecurityError as exc:
            st.error(f"BLOCKED — {exc}")
