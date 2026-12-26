"""Typed configuration loader for DinePulse AI.

Uses standard library dataclasses so configuration works cleanly in every
environment (Airflow, Streamlit, CLI scripts, and unit tests).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    return int(raw)


@dataclass(frozen=True)
class AWSSettings:
    region: str = field(default_factory=lambda: os.getenv("AWS_REGION", "ap-south-1"))
    s3_bucket: str = field(default_factory=lambda: os.getenv("S3_BUCKET_NAME", ""))
    s3_raw_prefix: str = field(
        default_factory=lambda: os.getenv("S3_RAW_PREFIX", "raw/food_delivery").strip("/")
    )


@dataclass(frozen=True)
class SnowflakeSettings:
    account: str = field(default_factory=lambda: os.getenv("SNOWFLAKE_ACCOUNT", ""))
    user: str = field(default_factory=lambda: os.getenv("SNOWFLAKE_USER", ""))
    password: str = field(default_factory=lambda: os.getenv("SNOWFLAKE_PASSWORD", ""))
    role: str = field(
        default_factory=lambda: os.getenv("SNOWFLAKE_ROLE", "DINEPULSE_TRANSFORM_ROLE")
    )
    warehouse: str = field(default_factory=lambda: os.getenv("SNOWFLAKE_WAREHOUSE", "DINEPULSE_WH"))
    database: str = field(default_factory=lambda: os.getenv("SNOWFLAKE_DATABASE", "DINEPULSE_DB"))
    bronze_schema: str = field(
        default_factory=lambda: os.getenv("SNOWFLAKE_BRONZE_SCHEMA", "BRONZE")
    )
    silver_schema: str = field(
        default_factory=lambda: os.getenv("SNOWFLAKE_SILVER_SCHEMA", "SILVER")
    )
    gold_schema: str = field(default_factory=lambda: os.getenv("SNOWFLAKE_GOLD_SCHEMA", "GOLD"))
    storage_integration: str = field(
        default_factory=lambda: os.getenv("SNOWFLAKE_STORAGE_INTEGRATION", "DINEPULSE_S3_INT")
    )
    stage: str = field(
        default_factory=lambda: os.getenv("SNOWFLAKE_STAGE", "BRONZE.S3_FOOD_DELIVERY_STAGE")
    )

    # Read-only AI / Streamlit credentials
    ai_user: str = field(default_factory=lambda: os.getenv("SNOWFLAKE_AI_USER", ""))
    ai_password: str = field(default_factory=lambda: os.getenv("SNOWFLAKE_AI_PASSWORD", ""))
    ai_role: str = field(
        default_factory=lambda: os.getenv("SNOWFLAKE_AI_ROLE", "DINEPULSE_AI_READONLY_ROLE")
    )
    ai_warehouse: str = field(
        default_factory=lambda: os.getenv("SNOWFLAKE_AI_WAREHOUSE", "DINEPULSE_AI_WH")
    )


@dataclass(frozen=True)
class OpenAISettings:
    api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    chat_model: str = field(default_factory=lambda: os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini"))
    embedding_model: str = field(
        default_factory=lambda: os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
    )
    enrich_batch_size: int = field(default_factory=lambda: _get_int("OPENAI_ENRICH_BATCH_SIZE", 25))
    embed_batch_size: int = field(default_factory=lambda: _get_int("OPENAI_EMBED_BATCH_SIZE", 100))
    max_reviews_per_run: int = field(
        default_factory=lambda: _get_int("OPENAI_MAX_REVIEWS_PER_RUN", 500)
    )


@dataclass(frozen=True)
class Settings:
    aws: AWSSettings = field(default_factory=AWSSettings)
    snowflake: SnowflakeSettings = field(default_factory=SnowflakeSettings)
    openai: OpenAISettings = field(default_factory=OpenAISettings)
    sql_max_row_limit: int = field(default_factory=lambda: _get_int("SQL_MAX_ROW_LIMIT", 500))
    sql_statement_timeout_seconds: int = field(
        default_factory=lambda: _get_int("SQL_STATEMENT_TIMEOUT_SECONDS", 30)
    )
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("DINEPULSE_DATA_DIR", "data/raw")))


def get_settings() -> Settings:
    """Return a fresh Settings instance populated from environment variables."""
    return Settings()
