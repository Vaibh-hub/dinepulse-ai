"""Airflow DAG: DinePulse AI Daily Data Quality & Freshness Monitoring."""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator

from airflow import DAG

DBT_DIR = "/opt/airflow/project/dbt_dinepulse"

default_args = {
    "owner": "dinepulse-data-eng",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}


def _check_bronze_to_silver_reconciliation() -> None:
    from config.settings import get_settings
    from src.db import execute_readonly_query

    sf = get_settings().snowflake
    sql = f"""
        SELECT
            (SELECT COUNT(*) FROM {sf.database}.{sf.silver_schema}.FCT_ORDERS) AS order_count,
            (SELECT COUNT(*) FROM {sf.database}.{sf.silver_schema}.FCT_REVIEWS) AS review_count,
            (SELECT COUNT(*) FROM {sf.database}.{sf.silver_schema}.REVIEW_ENRICHMENTS) AS enriched_count
    """
    _, rows = execute_readonly_query(sql)
    order_count, review_count, enriched_count = rows[0]
    print(f"DQ Snapshot -> orders={order_count}, reviews={review_count}, enriched={enriched_count}")
    if order_count == 0:
        raise ValueError("FCT_ORDERS is unexpectedly empty.")


with DAG(
    dag_id="dinepulse_data_quality",
    default_args=default_args,
    description="Scheduled dbt source freshness, dbt test, and warehouse count reconciliation",
    schedule="0 6 * * *",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["dinepulse", "data-quality", "monitoring"],
) as dag:
    dbt_freshness = BashOperator(
        task_id="dbt_source_freshness",
        bash_command=f"cd {DBT_DIR} && dbt source freshness --profiles-dir {DBT_DIR}",
    )

    dbt_tests = BashOperator(
        task_id="dbt_test_all",
        bash_command=f"cd {DBT_DIR} && dbt test --profiles-dir {DBT_DIR}",
    )

    reconcile_counts = PythonOperator(
        task_id="reconcile_silver_counts",
        python_callable=_check_bronze_to_silver_reconciliation,
    )

    dbt_freshness >> dbt_tests >> reconcile_counts
