"""Cloud-mode retrieval-augmented generation using Supabase pgvector and Gemini."""
from __future__ import annotations

from app.services.cloud_service import (
    GeminiEmbeddingClient,
    GeminiGenerationClient,
    SupabaseUserClient,
)


def answer_cloud_document_question(
    *,
    access_token: str,
    user_id: str,
    document_id: str,
    session_id: str,
    question: str,
    top_k: int = 4,
) -> dict:
    """Retrieve user-owned chunks, generate a grounded answer, and persist the turn."""
    supabase = SupabaseUserClient(access_token)
    document = supabase.get_document(document_id)
    if not document:
        # RLS hides documents owned by other users; do not disclose their existence.
        raise LookupError("Document not found")

    embedding_client = GeminiEmbeddingClient()
    generation_client = GeminiGenerationClient()
    query_embedding = embedding_client.embed(
        question,
        task_type="RETRIEVAL_QUERY",
    )
    matches = supabase.search_chunks(
        query_embedding,
        document_id=document_id,
        top_k=top_k,
    )

    if not matches:
        answer = "I could not find relevant information in the uploaded document to answer this question."
        sources = []
        retrieved_chunks = []
    else:
        context_parts = []
        sources = []
        retrieved_chunks = []
        for match in matches:
            chunk_number = match.get("chunk_number")
            content = match.get("content") or ""
            if not content.strip():
                continue
            label = chunk_number if chunk_number is not None else len(context_parts) + 1
            context_parts.append(f"[Chunk {label}]\n{content}")
            sources.append({
                "chunk_number": label,
                "relevance_score": match.get("similarity"),
                "excerpt": content[:500],
            })
            retrieved_chunks.append({
                "chunk_number": label,
                "text": content,
                "section": match.get("section"),
                "relevance_score": match.get("similarity"),
            })

        if not context_parts:
            answer = "I could not find relevant information in the uploaded document to answer this question."
            sources = []
            retrieved_chunks = []
        else:
            history = list(reversed(
                supabase.get_history(session_id, document_id, limit=8)
            ))
            answer = generation_client.generate(
                question=question,
                context="\n\n".join(context_parts),
                history=history,
            )

    supabase.save_turn(
        session_id=session_id,
        document_id=document_id,
        user_id=user_id,
        question=question,
        answer=answer,
    )
    return {
        "answer": answer,
        "sources": sources,
        "retrieved_chunks": retrieved_chunks,
        "model": generation_client.model,
    }
