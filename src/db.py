"""Snowflake connection factory enforcing least-privilege roles.

- `readonly=False`: uses DINEPULSE_TRANSFORM_ROLE (Airflow, COPY INTO, enrichment jobs)
- `readonly=True` : uses DINEPULSE_AI_READONLY_ROLE (Streamlit, RAG Q&A, Text-to-SQL)
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

from config.settings import get_settings


def _require_connector():
    try:
        import snowflake.connector  # type: ignore

        return snowflake.connector
    except ImportError as exc:
        raise RuntimeError(
            "snowflake-connector-python is not installed. Run `pip install -r requirements.txt`."
        ) from exc


@contextmanager
def get_snowflake_connection(*, readonly: bool = True) -> Iterator[Any]:
    """Open and cleanly close a Snowflake connection for the requested role."""
    settings = get_settings()
    sf = settings.snowflake
    connector = _require_connector()

    if readonly:
        user = sf.ai_user or sf.user
        password = sf.ai_password or sf.password
        role = sf.ai_role
        warehouse = sf.ai_warehouse
        schema = sf.gold_schema
    else:
        user = sf.user
        password = sf.password
        role = sf.role
        warehouse = sf.warehouse
        schema = sf.bronze_schema

    if not all([sf.account, user, password]):
        raise ValueError(
            "Snowflake credentials are missing. Configure SNOWFLAKE_ACCOUNT, user, and password in .env."
        )

    conn = connector.connect(
        account=sf.account,
        user=user,
        password=password,
        role=role,
        warehouse=warehouse,
        database=sf.database,
        schema=schema,
        session_parameters={
            "STATEMENT_TIMEOUT_IN_SECONDS": settings.sql_statement_timeout_seconds,
            "QUERY_TAG": "dinepulse_ai_readonly" if readonly else "dinepulse_etl",
        },
    )
    try:
        yield conn
    finally:
        conn.close()


def execute_readonly_query(
    sql: str,
    params: tuple[Any, ...] | dict[str, Any] | None = None,
) -> tuple[list[str], list[tuple[Any, ...]]]:
    """Execute a query using the strictly read-only Snowflake role."""
    with get_snowflake_connection(readonly=True) as conn:
        cur = conn.cursor()
        try:
            cur.execute(sql, params) if params is not None else cur.execute(sql)
            columns = [col[0] for col in (cur.description or [])]
            rows = cur.fetchall()
            return columns, rows
        finally:
            cur.close()
