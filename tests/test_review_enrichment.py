"""Tests for idempotent OpenAI gpt-4o-mini review enrichment logic."""

from __future__ import annotations

import unittest

from src.genai.review_enrichment import (
    enrich_batch,
    filter_unprocessed_reviews,
    validate_enrichment_payload,
)


class TestReviewEnrichment(unittest.TestCase):
    def test_filter_unprocessed_skips_existing_and_duplicate_ids(self) -> None:
        reviews = [
            {"review_id": "REV-1", "order_id": "ORD-1", "restaurant_id": "RST-1", "rating": 5, "review_text": "Great"},
            {"review_id": "REV-2", "order_id": "ORD-2", "restaurant_id": "RST-1", "rating": 1, "review_text": "Late"},
            {"review_id": "REV-2", "order_id": "ORD-2", "restaurant_id": "RST-1", "rating": 1, "review_text": "Late"},
            {"review_id": "REV-3", "order_id": "ORD-3", "restaurant_id": "RST-2", "rating": 3, "review_text": "Okay"},
        ]
        pending = filter_unprocessed_reviews(reviews, processed_ids={"REV-1"})
        self.assertEqual([r["review_id"] for r in pending], ["REV-2", "REV-3"])

    def test_enrich_batch_calls_llm_only_for_unprocessed_ids(self) -> None:
        calls: list[str] = []

        def fake_classifier(rating: int, text: str) -> dict:
            calls.append(text)
            return {
                "sentiment": "negative" if rating <= 2 else "positive",
                "sentiment_score": -0.8 if rating <= 2 else 0.9,
                "primary_topic": "delivery_speed",
                "urgency": "high" if rating <= 2 else "low",
                "is_churn_risk": rating <= 2,
                "key_phrases": ["late delivery", "cold food"],
                "summary": "Customer reported a delivery experience.",
                "recommended_action": "Follow up with support.",
            }

        reviews = [
            {"review_id": "REV-10", "order_id": "ORD-10", "restaurant_id": "RST-1", "rating": 5, "review_text": "Fast"},
            {"review_id": "REV-11", "order_id": "ORD-11", "restaurant_id": "RST-1", "rating": 1, "review_text": "Slow"},
        ]
        enriched, skipped = enrich_batch(reviews, processed_ids={"REV-10"}, classifier_fn=fake_classifier)
        self.assertEqual(skipped, 1)
        self.assertEqual(len(enriched), 1)
        self.assertEqual(enriched[0].review_id, "REV-11")
        self.assertEqual(calls, ["Slow"])

    def test_validate_payload_rejects_invalid_schema(self) -> None:
        with self.assertRaises(ValueError):
            validate_enrichment_payload(
                {
                    "sentiment": "angry",
                    "sentiment_score": -0.5,
                    "primary_topic": "delivery_speed",
                    "urgency": "high",
                    "is_churn_risk": True,
                    "key_phrases": [],
                    "summary": "Bad.",
                    "recommended_action": "Refund.",
                }
            )
        with self.assertRaises(ValueError):
            validate_enrichment_payload(
                {
                    "sentiment": "negative",
                    "sentiment_score": -2.5,
                    "primary_topic": "delivery_speed",
                    "urgency": "high",
                    "is_churn_risk": True,
                    "key_phrases": [],
                    "summary": "Out of range score.",
                    "recommended_action": "Refund.",
                }
            )


if __name__ == "__main__":
    unittest.main()
