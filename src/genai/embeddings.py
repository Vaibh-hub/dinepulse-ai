"""OpenAI text-embedding-3-small batch embedding pipeline (idempotent).

Generates embeddings only for REVIEW_IDs missing from SILVER.REVIEW_EMBEDDINGS,
so Airflow reruns never re-pay for already-embedded customer reviews.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from config.settings import get_settings
from src.db import get_snowflake_connection

logger = logging.getLogger(__name__)


def chunk_records(items: list[dict[str, Any]], batch_size: int) -> list[list[dict[str, Any]]]:
    """Split a list into fixed-size batches."""
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    return [items[i : i + batch_size] for i in range(0, len(items), batch_size)]


def embed_texts(client: Any, texts: list[str], model: str = "text-embedding-3-small") -> list[list[float]]:
    """Request dense vector embeddings from OpenAI for a batch of texts."""
    if not texts:
        return []
    response = client.embeddings.create(model=model, input=texts)
    return [item.embedding for item in sorted(response.data, key=lambda d: d.index)]


def run_embedding_job(max_reviews: int | None = None) -> dict[str, int]:
    """Embed unprocessed reviews and store vectors idempotently in Snowflake."""
    from openai import OpenAI  # type: ignore

    settings = get_settings()
    limit = max_reviews or settings.openai.max_reviews_per_run
    batch_size = settings.openai.embed_batch_size
    model = settings.openai.embedding_model

    if not settings.openai.api_key:
        raise ValueError("OPENAI_API_KEY is required to run review embeddings.")

    client = OpenAI(api_key=settings.openai.api_key)
    sf = settings.snowflake
    embedded_count = 0

    with get_snowflake_connection(readonly=False) as conn:
        cur = conn.cursor()
        try:
            cur.execute(
                f"""
                SELECT r.REVIEW_ID, r.RESTAURANT_ID, r.RATING, r.REVIEW_TEXT
                FROM {sf.database}.{sf.silver_schema}.STG_REVIEWS r
                LEFT JOIN {sf.database}.{sf.silver_schema}.REVIEW_EMBEDDINGS e
                    ON r.REVIEW_ID = e.REVIEW_ID
                WHERE e.REVIEW_ID IS NULL
                  AND r.REVIEW_TEXT IS NOT NULL
                ORDER BY r.REVIEW_TS DESC
                LIMIT %s
                """,
                (limit,),
            )
            rows = cur.fetchall()
            pending = [
                {
                    "review_id": r[0],
                    "restaurant_id": r[1],
                    "rating": r[2],
                    "review_text": r[3],
                }
                for r in rows
            ]

            for batch in chunk_records(pending, batch_size):
                vectors = embed_texts(
                    client,
                    [item["review_text"] for item in batch],
                    model=model,
                )
                for item, vector in zip(batch, vectors, strict=True):
                    cur.execute(
                        f"""
                        MERGE INTO {sf.database}.{sf.silver_schema}.REVIEW_EMBEDDINGS tgt
                        USING (
                            SELECT %s AS REVIEW_ID, %s AS RESTAURANT_ID, %s AS RATING,
                                   %s AS REVIEW_TEXT, %s AS EMBEDDING_MODEL,
                                   %s AS EMBEDDING_DIMENSIONS, %s AS EMBEDDING_JSON
                        ) src
                        ON tgt.REVIEW_ID = src.REVIEW_ID
                        WHEN NOT MATCHED THEN INSERT (
                            REVIEW_ID, RESTAURANT_ID, RATING, REVIEW_TEXT,
                            EMBEDDING_MODEL, EMBEDDING_DIMENSIONS, EMBEDDING_JSON
                        ) VALUES (
                            src.REVIEW_ID, src.RESTAURANT_ID, src.RATING, src.REVIEW_TEXT,
                            src.EMBEDDING_MODEL, src.EMBEDDING_DIMENSIONS, src.EMBEDDING_JSON
                        )
                        """,
                        (
                            item["review_id"],
                            item["restaurant_id"],
                            item["rating"],
                            item["review_text"],
                            model,
                            len(vector),
                            json.dumps(vector),
                        ),
                    )
                    embedded_count += 1
        finally:
            cur.close()

    summary = {"fetched": len(pending), "embedded": embedded_count}
    logger.info("Embedding run complete: %s", summary)
    return summary
