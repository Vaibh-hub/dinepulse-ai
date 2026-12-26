"""OpenAI gpt-4o-mini structured JSON review enrichment (idempotent).

Fetches reviews from Snowflake SILVER.STG_REVIEWS that do NOT yet exist in
SILVER.REVIEW_ENRICHMENTS (skipping already-processed REVIEW_IDs for safe,
idempotent Airflow reruns), calls `gpt-4o-mini` with JSON mode, validates the
output schema, and writes enriched rows back to Snowflake via MERGE/INSERT.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Callable

from config.settings import get_settings
from src.db import get_snowflake_connection

logger = logging.getLogger(__name__)

VALID_SENTIMENTS = {"positive", "neutral", "negative"}
VALID_TOPICS = {
    "delivery_speed",
    "food_quality",
    "packaging",
    "pricing",
    "accuracy",
    "service",
    "app_experience",
}
VALID_URGENCY = {"low", "medium", "high", "critical"}

SYSTEM_PROMPT = """You are a food-delivery customer feedback analyst.
Given a customer review and star rating, return ONLY a valid JSON object matching this exact schema:
{
  "sentiment": "positive" | "neutral" | "negative",
  "sentiment_score": <float between -1.0 and 1.0>,
  "primary_topic": "delivery_speed" | "food_quality" | "packaging" | "pricing" | "accuracy" | "service" | "app_experience",
  "urgency": "low" | "medium" | "high" | "critical",
  "is_churn_risk": <boolean>,
  "key_phrases": [<up to 4 short phrases>],
  "summary": "<one concise sentence>",
  "recommended_action": "<one actionable ops/restaurant step>"
}
"""


@dataclass(frozen=True)
class EnrichedReview:
    review_id: str
    order_id: str
    restaurant_id: str
    sentiment: str
    sentiment_score: float
    primary_topic: str
    urgency: str
    is_churn_risk: bool
    key_phrases: list[str]
    summary: str
    recommended_action: str
    raw_json: dict[str, Any]
    model_name: str


def filter_unprocessed_reviews(
    reviews: list[dict[str, Any]],
    processed_ids: set[str],
) -> list[dict[str, Any]]:
    """Filter out reviews whose review_id has already been enriched (idempotency guard)."""
    seen_in_batch: set[str] = set()
    pending: list[dict[str, Any]] = []
    for rev in reviews:
        rid = str(rev["review_id"])
        if rid in processed_ids or rid in seen_in_batch:
            continue
        seen_in_batch.add(rid)
        pending.append(rev)
    return pending


def validate_enrichment_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize structured JSON returned by gpt-4o-mini."""
    sentiment = str(payload.get("sentiment", "")).lower().strip()
    if sentiment not in VALID_SENTIMENTS:
        raise ValueError(f"Invalid sentiment value: '{sentiment}'")

    score = float(payload.get("sentiment_score", 0.0))
    if not (-1.0 <= score <= 1.0):
        raise ValueError(f"sentiment_score out of range [-1.0, 1.0]: {score}")

    topic = str(payload.get("primary_topic", "")).lower().strip()
    if topic not in VALID_TOPICS:
        raise ValueError(f"Invalid primary_topic value: '{topic}'")

    urgency = str(payload.get("urgency", "")).lower().strip()
    if urgency not in VALID_URGENCY:
        raise ValueError(f"Invalid urgency value: '{urgency}'")

    is_churn_risk = bool(payload.get("is_churn_risk", False))
    raw_phrases = payload.get("key_phrases", [])
    if not isinstance(raw_phrases, list):
        raise ValueError("key_phrases must be a JSON array")
    key_phrases = [str(p).strip() for p in raw_phrases[:4] if str(p).strip()]

    summary = str(payload.get("summary", "")).strip()[:1000]
    recommended_action = str(payload.get("recommended_action", "")).strip()[:500]
    if not summary:
        raise ValueError("summary must be non-empty")

    return {
        "sentiment": sentiment,
        "sentiment_score": round(score, 3),
        "primary_topic": topic,
        "urgency": urgency,
        "is_churn_risk": is_churn_risk,
        "key_phrases": key_phrases,
        "summary": summary,
        "recommended_action": recommended_action,
    }


def enrich_review_with_openai(
    client: Any,
    model: str,
    rating: int,
    review_text: str,
) -> dict[str, Any]:
    """Call OpenAI gpt-4o-mini with response_format=json_object and validate output."""
    response = client.chat.completions.create(
        model=model,
        temperature=0.0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Star rating: {rating}/5\nReview text: {review_text}",
            },
        ],
    )
    content = response.choices[0].message.content or "{}"
    parsed = json.loads(content)
    return validate_enrichment_payload(parsed)


def enrich_batch(
    reviews: list[dict[str, Any]],
    processed_ids: set[str],
    classifier_fn: Callable[[int, str], dict[str, Any]],
    model_name: str = "gpt-4o-mini",
) -> tuple[list[EnrichedReview], int]:
    """Enrich only unprocessed reviews; return (enriched_records, skipped_count)."""
    pending = filter_unprocessed_reviews(reviews, processed_ids)
    skipped_count = len(reviews) - len(pending)
    enriched: list[EnrichedReview] = []

    for rev in pending:
        rid = str(rev["review_id"])
        try:
            payload = validate_enrichment_payload(
                classifier_fn(int(rev["rating"]), str(rev["review_text"]))
            )
            enriched.append(
                EnrichedReview(
                    review_id=rid,
                    order_id=str(rev["order_id"]),
                    restaurant_id=str(rev["restaurant_id"]),
                    sentiment=payload["sentiment"],
                    sentiment_score=payload["sentiment_score"],
                    primary_topic=payload["primary_topic"],
                    urgency=payload["urgency"],
                    is_churn_risk=payload["is_churn_risk"],
                    key_phrases=payload["key_phrases"],
                    summary=payload["summary"],
                    recommended_action=payload["recommended_action"],
                    raw_json=payload,
                    model_name=model_name,
                )
            )
        except Exception as exc:  # pragma: no cover - defensive logging per record
            logger.warning("Skipping review_id=%s due to enrichment error: %s", rid, exc)

    return enriched, skipped_count


def run_enrichment_job(max_reviews: int | None = None) -> dict[str, int]:
    """Run idempotent review enrichment end-to-end against Snowflake + OpenAI."""
    from openai import OpenAI  # type: ignore

    settings = get_settings()
    limit = max_reviews or settings.openai.max_reviews_per_run
    model = settings.openai.chat_model

    if not settings.openai.api_key:
        raise ValueError("OPENAI_API_KEY is required to run review enrichment.")

    client = OpenAI(api_key=settings.openai.api_key)
    sf = settings.snowflake

    with get_snowflake_connection(readonly=False) as conn:
        cur = conn.cursor()
        try:
            # Fetch only reviews not yet present in REVIEW_ENRICHMENTS (idempotent SQL anti-join)
            cur.execute(
                f"""
                SELECT r.REVIEW_ID, r.ORDER_ID, r.RESTAURANT_ID, r.RATING, r.REVIEW_TEXT
                FROM {sf.database}.{sf.silver_schema}.STG_REVIEWS r
                LEFT JOIN {sf.database}.{sf.silver_schema}.REVIEW_ENRICHMENTS e
                    ON r.REVIEW_ID = e.REVIEW_ID
                WHERE e.REVIEW_ID IS NULL
                  AND r.REVIEW_TEXT IS NOT NULL
                ORDER BY r.REVIEW_TS DESC
                LIMIT %s
                """,
                (limit,),
            )
            rows = cur.fetchall()
            reviews = [
                {
                    "review_id": r[0],
                    "order_id": r[1],
                    "restaurant_id": r[2],
                    "rating": r[3],
                    "review_text": r[4],
                }
                for r in rows
            ]

            enriched, skipped = enrich_batch(
                reviews=reviews,
                processed_ids=set(),  # anti-join already excluded existing IDs
                classifier_fn=lambda rating, text: enrich_review_with_openai(
                    client, model, rating, text
                ),
                model_name=model,
            )

            for rec in enriched:
                cur.execute(
                    f"""
                    MERGE INTO {sf.database}.{sf.silver_schema}.REVIEW_ENRICHMENTS tgt
                    USING (
                        SELECT
                            %s AS REVIEW_ID,
                            %s AS ORDER_ID,
                            %s AS RESTAURANT_ID,
                            %s AS SENTIMENT,
                            %s AS SENTIMENT_SCORE,
                            %s AS PRIMARY_TOPIC,
                            %s AS URGENCY,
                            %s AS IS_CHURN_RISK,
                            PARSE_JSON(%s) AS KEY_PHRASES,
                            %s AS SUMMARY,
                            %s AS RECOMMENDED_ACTION,
                            PARSE_JSON(%s) AS RAW_JSON,
                            %s AS MODEL_NAME
                    ) src
                    ON tgt.REVIEW_ID = src.REVIEW_ID
                    WHEN NOT MATCHED THEN INSERT (
                        REVIEW_ID, ORDER_ID, RESTAURANT_ID, SENTIMENT, SENTIMENT_SCORE,
                        PRIMARY_TOPIC, URGENCY, IS_CHURN_RISK, KEY_PHRASES,
                        SUMMARY, RECOMMENDED_ACTION, RAW_JSON, MODEL_NAME
                    ) VALUES (
                        src.REVIEW_ID, src.ORDER_ID, src.RESTAURANT_ID, src.SENTIMENT, src.SENTIMENT_SCORE,
                        src.PRIMARY_TOPIC, src.URGENCY, src.IS_CHURN_RISK, src.KEY_PHRASES,
                        src.SUMMARY, src.RECOMMENDED_ACTION, src.RAW_JSON, src.MODEL_NAME
                    )
                    """,
                    (
                        rec.review_id,
                        rec.order_id,
                        rec.restaurant_id,
                        rec.sentiment,
                        rec.sentiment_score,
                        rec.primary_topic,
                        rec.urgency,
                        rec.is_churn_risk,
                        json.dumps(rec.key_phrases),
                        rec.summary,
                        rec.recommended_action,
                        json.dumps(rec.raw_json),
                        rec.model_name,
                    ),
                )
        finally:
            cur.close()

    summary = {"fetched": len(reviews), "enriched": len(enriched), "skipped": skipped}
    logger.info("Review enrichment run complete: %s", summary)
    return summary
