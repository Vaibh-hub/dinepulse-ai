"""Airflow DAG: DinePulse AI Daily Medallion Batch Pipeline.

Flow:
    verify_s3_stage
        -> load_bronze_copy_into
        -> dbt_deps
        -> dbt_build_silver_and_gold
        -> [enrich_reviews_openai, embed_reviews_openai]
        -> dbt_refresh_analytics_marts
        -> log_pipeline_summary

Idempotency guarantees:
- COPY INTO uses FORCE = FALSE (Snowflake skips already-loaded S3 files).
- dbt incremental models merge on primary keys with lookback windows.
- OpenAI enrichment & embedding jobs anti-join existing REVIEW_IDs so reruns
  skip already-processed reviews and avoid duplicate API spend.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator

from airflow import DAG

PROJECT_ROOT = "/opt/airflow/project"
DBT_DIR = f"{PROJECT_ROOT}/dbt_dinepulse"

default_args = {
    "owner": "dinepulse-data-eng",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "email_on_failure": False,
}


def _verify_s3_objects(**context) -> None:
    import boto3

    from config.settings import get_settings

    settings = get_settings()
    if not settings.aws.s3_bucket:
        raise ValueError("S3_BUCKET_NAME must be set in .env before running DAG.")
    s3 = boto3.client("s3", region_name=settings.aws.region)
    resp = s3.list_objects_v2(
        Bucket=settings.aws.s3_bucket,
        Prefix=settings.aws.s3_raw_prefix,
        MaxKeys=10,
    )
    if resp.get("KeyCount", 0) == 0:
        raise FileNotFoundError(
            f"No CSV files found under s3://{settings.aws.s3_bucket}/{settings.aws.s3_raw_prefix}"
        )


def _load_bronze(**context) -> None:
    from scripts.load_snowflake_bronze import load_all_bronze_tables

    run_id = context["run_id"]
    load_date = context["ds"]
    results = load_all_bronze_tables(run_id=run_id, load_date=load_date)
    context["ti"].xcom_push(key="bronze_load_summary", value=results)


def _enrich_reviews(**context) -> None:
    from src.genai.review_enrichment import run_enrichment_job

    summary = run_enrichment_job()
    context["ti"].xcom_push(key="enrichment_summary", value=summary)


def _embed_reviews(**context) -> None:
    from src.genai.embeddings import run_embedding_job

    summary = run_embedding_job()
    context["ti"].xcom_push(key="embedding_summary", value=summary)


def _log_summary(**context) -> None:
    ti = context["ti"]
    print("Bronze load:", ti.xcom_pull(task_ids="load_bronze_copy_into", key="bronze_load_summary"))
    print("Enrichment:", ti.xcom_pull(task_ids="enrich_reviews_openai", key="enrichment_summary"))
    print("Embeddings:", ti.xcom_pull(task_ids="embed_reviews_openai", key="embedding_summary"))


with DAG(
    dag_id="dinepulse_batch_pipeline",
    default_args=default_args,
    description="End-to-end S3 -> Snowflake Bronze -> dbt Silver/Gold -> OpenAI Enrichment & Embeddings",
    schedule="0 2 * * *",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["dinepulse", "medallion", "snowflake", "dbt", "openai"],
) as dag:
    verify_s3 = PythonOperator(
        task_id="verify_s3_stage",
        python_callable=_verify_s3_objects,
    )

    load_bronze = PythonOperator(
        task_id="load_bronze_copy_into",
        python_callable=_load_bronze,
    )

    dbt_deps = BashOperator(
        task_id="dbt_deps",
        bash_command=f"cd {DBT_DIR} && dbt deps --profiles-dir {DBT_DIR}",
    )

    dbt_build = BashOperator(
        task_id="dbt_build_silver_and_gold",
        bash_command=f"cd {DBT_DIR} && dbt build --profiles-dir {DBT_DIR}",
    )

    enrich_reviews = PythonOperator(
        task_id="enrich_reviews_openai",
        python_callable=_enrich_reviews,
    )

    embed_reviews = PythonOperator(
        task_id="embed_reviews_openai",
        python_callable=_embed_reviews,
    )

    dbt_refresh_gold = BashOperator(
        task_id="dbt_refresh_analytics_marts",
        bash_command=(
            f"cd {DBT_DIR} && "
            f"dbt build --select fct_reviews mart_restaurant_performance mart_review_insights "
            f"--profiles-dir {DBT_DIR}"
        ),
    )

    log_summary = PythonOperator(
        task_id="log_pipeline_summary",
        python_callable=_log_summary,
    )

    (
        verify_s3
        >> load_bronze
        >> dbt_deps
        >> dbt_build
        >> [enrich_reviews, embed_reviews]
        >> dbt_refresh_gold
        >> log_summary
    )
