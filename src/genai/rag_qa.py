"""RAG-based customer review Q&A with source citations using text-embedding-3-small."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any

from config.settings import get_settings
from src.db import execute_readonly_query
from src.genai.embeddings import embed_texts


@dataclass(frozen=True)
class RetrievedReview:
    review_id: str
    restaurant_id: str
    rating: int
    review_text: str
    similarity: float
    restaurant_name: str = ""
    city_name: str = ""


@dataclass(frozen=True)
class RAGAnswer:
    question: str
    answer: str
    citations: list[RetrievedReview]


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two equal-length float vectors."""
    if len(vec_a) != len(vec_b) or not vec_a:
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def retrieve_top_k_reviews(
    query_embedding: list[float],
    candidates: list[dict[str, Any]],
    top_k: int = 5,
) -> list[RetrievedReview]:
    """Rank candidate reviews by cosine similarity and return the top-k matches."""
    if top_k <= 0:
        return []
    scored: list[RetrievedReview] = []
    for item in candidates:
        vec = item["embedding"]
        if isinstance(vec, str):
            vec = json.loads(vec)
        sim = cosine_similarity(query_embedding, vec)
        scored.append(
            RetrievedReview(
                review_id=str(item["review_id"]),
                restaurant_id=str(item["restaurant_id"]),
                rating=int(item["rating"]),
                review_text=str(item["review_text"]),
                similarity=round(sim, 4),
                restaurant_name=str(item.get("restaurant_name", "")),
                city_name=str(item.get("city_name", "")),
            )
        )
    scored.sort(key=lambda r: r.similarity, reverse=True)
    return scored[:top_k]


def build_rag_prompt(question: str, citations: list[RetrievedReview]) -> str:
    """Construct a grounded prompt instructing the model to cite [review_id] sources."""
    context_blocks = []
    for rev in citations:
        meta = f"[{rev.review_id}] Rating: {rev.rating}/5"
        if rev.restaurant_name:
            meta += f" | Restaurant: {rev.restaurant_name}"
        if rev.city_name:
            meta += f" | City: {rev.city_name}"
        context_blocks.append(f"{meta}\nReview: {rev.review_text}")

    context = "\n\n".join(context_blocks)
    return (
        "Answer the user's question ONLY using the customer reviews below. "
        "Cite supporting reviews inline using their exact IDs in square brackets, "
        "for example [REV-00001234]. If the reviews do not contain enough evidence, "
        "state that clearly instead of guessing.\n\n"
        f"Customer Reviews:\n{context}\n\n"
        f"Question: {question}"
    )


def answer_review_question(
    question: str,
    top_k: int = 5,
    candidate_limit: int = 1000,
    city_filter: str | None = None,
) -> RAGAnswer:
    """End-to-end RAG Q&A over Snowflake review embeddings using read-only role."""
    from openai import OpenAI  # type: ignore

    settings = get_settings()
    if not settings.openai.api_key:
        raise ValueError("OPENAI_API_KEY is required for RAG review Q&A.")

    sf = settings.snowflake
    where_clause = "WHERE e.EMBEDDING_JSON IS NOT NULL"
    params: list[Any] = []
    if city_filter and city_filter != "All":
        where_clause += " AND r.CITY_NAME = %s"
        params.append(city_filter)
    params.append(candidate_limit)

    sql = f"""
        SELECT
            e.REVIEW_ID,
            e.RESTAURANT_ID,
            e.RATING,
            e.REVIEW_TEXT,
            e.EMBEDDING_JSON,
            r.RESTAURANT_NAME,
            r.CITY_NAME
        FROM {sf.database}.{sf.silver_schema}.REVIEW_EMBEDDINGS e
        LEFT JOIN {sf.database}.{sf.silver_schema}.DIM_RESTAURANTS r
            ON e.RESTAURANT_ID = r.RESTAURANT_ID
        {where_clause}
        ORDER BY e.EMBEDDED_AT DESC
        LIMIT %s
    """
    _, rows = execute_readonly_query(sql, tuple(params))
    candidates = [
        {
            "review_id": row[0],
            "restaurant_id": row[1],
            "rating": row[2],
            "review_text": row[3],
            "embedding": row[4],
            "restaurant_name": row[5] or "",
            "city_name": row[6] or "",
        }
        for row in rows
    ]

    if not candidates:
        return RAGAnswer(
            question=question,
            answer="No embedded reviews were found matching your filter yet. Run the embedding pipeline first.",
            citations=[],
        )

    client = OpenAI(api_key=settings.openai.api_key)
    query_vec = embed_texts(client, [question], model=settings.openai.embedding_model)[0]
    citations = retrieve_top_k_reviews(query_vec, candidates, top_k=top_k)

    prompt = build_rag_prompt(question, citations)
    completion = client.chat.completions.create(
        model=settings.openai.chat_model,
        temperature=0.1,
        messages=[
            {
                "role": "system",
                "content": "You are a precise analytics assistant grounded strictly in cited customer reviews.",
            },
            {"role": "user", "content": prompt},
        ],
    )
    answer_text = (completion.choices[0].message.content or "").strip()
    return RAGAnswer(question=question, answer=answer_text, citations=citations)
