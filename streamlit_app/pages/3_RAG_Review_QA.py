"""RAG Review Q&A page backed by text-embedding-3-small embeddings and source citations."""

from __future__ import annotations

import streamlit as st

from src.genai.rag_qa import answer_review_question

st.set_page_config(page_title="RAG Review Q&A | DinePulse AI", page_icon="🔎", layout="wide")
st.title("🔎 RAG-Based Review Q&A")
st.caption(
    "Retrieves semantically similar customer reviews using OpenAI `text-embedding-3-small` "
    "and synthesizes grounded answers with inline `[review_id]` source citations."
)

col1, col2 = st.columns([3, 1])
with col1:
    question = st.text_input(
        "Ask about customer feedback",
        placeholder="e.g., What are the most common delivery or packaging complaints?",
    )
with col2:
    top_k = st.slider("Retrieved sources (Top-K)", min_value=3, max_value=12, value=5)

city_filter = st.text_input("Optional city filter (leave blank for all cities)", value="")

if st.button("Ask DinePulse RAG", type="primary") and question.strip():
    with st.spinner("Embedding query, retrieving top reviews, and generating cited answer..."):
        try:
            result = answer_review_question(
                question=question.strip(),
                top_k=top_k,
                city_filter=city_filter.strip() or None,
            )
        except Exception as exc:
            st.error(f"RAG query failed: {exc}")
            st.stop()

    st.subheader("Answer")
    st.markdown(result.answer)

    st.subheader("Source Citations")
    if not result.citations:
        st.info("No matching review citations were retrieved.")
    for src in result.citations:
        label = (
            f"[{src.review_id}] ⭐ {src.rating}/5 | "
            f"{src.restaurant_name or src.restaurant_id} "
            f"({src.city_name or 'N/A'}) — similarity: {src.similarity:.3f}"
        )
        with st.expander(label):
            st.write(src.review_text)
