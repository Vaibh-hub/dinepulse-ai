"""Tests for RAG cosine similarity ranking and citation prompt formatting."""

from __future__ import annotations

import json
import unittest

from src.genai.rag_qa import build_rag_prompt, cosine_similarity, retrieve_top_k_reviews


class TestRAGQA(unittest.TestCase):
    def test_cosine_similarity_properties(self) -> None:
        self.assertAlmostEqual(cosine_similarity([1.0, 0.0], [1.0, 0.0]), 1.0)
        self.assertAlmostEqual(cosine_similarity([1.0, 0.0], [0.0, 1.0]), 0.0)
        self.assertAlmostEqual(cosine_similarity([1.0, 0.0], [-1.0, 0.0]), -1.0)
        self.assertEqual(cosine_similarity([0.0, 0.0], [1.0, 2.0]), 0.0)

    def test_retrieve_top_k_and_prompt_citations(self) -> None:
        candidates = [
            {
                "review_id": "REV-100",
                "restaurant_id": "RST-1",
                "rating": 1,
                "review_text": "Gravy leaked inside the bag and arrived cold.",
                "embedding": json.dumps([0.9, 0.1, 0.0]),
                "restaurant_name": "Spice Hub",
                "city_name": "Bengaluru",
            },
            {
                "review_id": "REV-200",
                "restaurant_id": "RST-2",
                "rating": 5,
                "review_text": "Super fast delivery and piping hot!",
                "embedding": [0.0, 0.1, 0.99],
                "restaurant_name": "Royal Kitchen",
                "city_name": "Mumbai",
            },
            {
                "review_id": "REV-300",
                "restaurant_id": "RST-3",
                "rating": 2,
                "review_text": "Packaging tore during transit.",
                "embedding": [0.85, 0.2, 0.05],
                "restaurant_name": "Urban Eatery",
                "city_name": "Delhi",
            },
        ]
        top = retrieve_top_k_reviews([1.0, 0.0, 0.0], candidates, top_k=2)
        self.assertEqual([r.review_id for r in top], ["REV-100", "REV-300"])

        prompt = build_rag_prompt("What packaging issues occurred?", top)
        self.assertIn("[REV-100]", prompt)
        self.assertIn("[REV-300]", prompt)
        self.assertIn("Spice Hub", prompt)
        self.assertIn("What packaging issues occurred?", prompt)


if __name__ == "__main__":
    unittest.main()
