import os
from pathlib import Path
import re

import chromadb


VECTOR_DIR = Path(os.getenv("CHROMA_PERSIST_DIR", "vector_store"))
VECTOR_DIR.mkdir(parents=True, exist_ok=True)

client = chromadb.PersistentClient(path=str(VECTOR_DIR))

collection = client.get_or_create_collection(
    name="document_chunks",
    metadata={"description": "Document embeddings for semantic search"}
)

STOP_WORDS = {
    "a", "an", "the", "is", "are", "was", "were",
    "what", "which", "where", "when", "who", "why",
    "how", "do", "does", "did", "i", "my", "me",
    "in", "on", "at", "to", "of", "for", "and",
    "or", "as", "have", "has", "had", "during",
    "about", "tell", "please", "know", "can",
    "could", "would", "should", "much", "many"
}


SECTION_INTENTS = {
    "skills": {
        "terms": {
            "skill", "skills", "programming", "language",
            "languages", "technology", "technologies",
            "framework", "frameworks", "tool", "tools",
            "proficiency", "know", "technical"
        },
        "sections": {"SKILLS"}
    },
    "experience": {
        "terms": {
            "work", "worked", "experience", "intern",
            "internship", "employment", "company", "job",
            "role", "career", "professional"
        },
        "sections": {"WORK EXPERIENCE"}
    },
    "education": {
        "terms": {
            "education", "degree", "college", "university",
            "school", "qualification", "cgpa", "study"
        },
        "sections": {"EDUCATION"}
    },
    "projects": {
        "terms": {
            "project", "projects", "built", "developed",
            "application", "system"
        },
        "sections": {"TECHNICAL PROJECTS"}
    },
    "certifications": {
        "terms": {
            "certification", "certifications", "certificate",
            "certificates", "coursera", "course"
        },
        "sections": {"CERTIFICATIONS"}
    }
}


def tokenize(text: str) -> set:
    words = re.findall(r"[a-z0-9+#.]+", text.lower())
    return {word for word in words if word not in STOP_WORDS}


def _get_section_boost(query_tokens: set, section: str) -> float:
    section = (section or "").strip().upper()

    for intent in SECTION_INTENTS.values():
        if query_tokens.intersection(intent["terms"]):
            if section in intent["sections"]:
                return 0.20

    return 0.0


def _rank_chunks(query: str, chunks: list) -> list:
    """
    Rank chunks using semantic similarity, keyword coverage,
    exact phrase matching and query-aware section relevance.

    Chroma cosine distance is expected to be between 0 and 2.
    The relevance threshold is a conservative initial heuristic,
    not a universally calibrated confidence probability.
    """
    query_tokens = tokenize(query)

    if not query_tokens:
        query_tokens = set()

    ranked = []

    for chunk in chunks:
        text = chunk.get("text") or ""
        metadata = chunk.get("metadata") or {}
        distance = chunk.get("distance")

        if distance is None:
            distance = 2.0

        try:
            distance = float(distance)
        except (TypeError, ValueError):
            distance = 2.0

        distance = max(0.0, min(2.0, distance))

        section = metadata.get("section", "")
        searchable_text = f"{section} {text}".lower()
        document_tokens = tokenize(searchable_text)

        overlap = query_tokens.intersection(document_tokens)

        keyword_score = len(overlap)

        coverage = (
            len(overlap) / len(query_tokens)
            if query_tokens else 0.0
        )

        exact_phrase_bonus = (
            0.10
            if query.strip().lower() in searchable_text
            else 0.0
        )

        semantic_score = max(0.0, 1.0 - distance / 2.0)

        section_boost = _get_section_boost(
            query_tokens,
            section
        )

        relevance_score = (
            semantic_score * 0.45
            + coverage * 0.40
            + exact_phrase_bonus
            + section_boost
        )

        relevance_score = min(1.0, relevance_score)

        ranked.append({
            **chunk,
            "distance": distance,
            "keyword_score": keyword_score,
            "semantic_score": round(semantic_score, 4),
            "hybrid_score": round(relevance_score, 6),
            "relevance_score": round(relevance_score, 6)
        })

    ranked.sort(
        key=lambda item: (
            item["relevance_score"],
            item["keyword_score"],
            -item["distance"]
        ),
        reverse=True
    )

    return ranked


def _is_relevant(match: dict) -> bool:
    """
    Conservative initial relevance gate.

    A chunk must have meaningful semantic evidence or
    meaningful lexical evidence to enter the LLM context.
    """
    score = match.get("relevance_score", 0.0)
    distance = match.get("distance", 2.0)
    keyword_score = match.get("keyword_score", 0)

    if keyword_score >= 2 and score >= 0.20:
        return True

    if keyword_score == 1 and score >= 0.34:
        return True

    if keyword_score == 0 and score >= 0.22 and distance <= 1.02:
        return True

    return False


def index_document_chunks(document_id: str) -> dict:
    chunks_path = Path(os.getenv("APP_DOCUMENT_DIR", "documents")) / f"{document_id}_chunks.txt"

    if not chunks_path.exists():
        raise FileNotFoundError(
            "Chunks not found. Process the document into chunks first."
        )

    from app.services.chunking_service import process_document_chunks

    result = process_document_chunks(document_id)
    chunks = result["chunks"]

    if not chunks:
        raise ValueError("No chunks available for embedding")

    ids = [
        f"{document_id}_chunk_{chunk['chunk_number']}"
        for chunk in chunks
    ]

    documents = [chunk["text"] for chunk in chunks]

    metadatas = [
        {
            "document_id": document_id,
            "chunk_number": chunk["chunk_number"],
            "section": chunk["section"],
            "start_index": chunk["start_index"],
            "end_index": chunk["end_index"]
        }
        for chunk in chunks
    ]

    existing = collection.get(
        where={"document_id": document_id}
    )

    existing_ids = set(existing.get("ids", []))
    new_ids = set(ids)

    collection.upsert(
        ids=ids,
        documents=documents,
        metadatas=metadatas
    )

    stale_ids = list(existing_ids - new_ids)

    if stale_ids:
        collection.delete(ids=stale_ids)

    verification = collection.get(
        where={"document_id": document_id},
        include=["metadatas", "documents"]
    )

    stored_count = len(verification.get("ids", []))

    if stored_count != len(chunks):
        raise RuntimeError(
            f"Index verification failed: expected {len(chunks)}, "
            f"found {stored_count}"
        )

    return {
        "document_id": document_id,
        "total_chunks_indexed": stored_count,
        "sections": sorted(set(chunk["section"] for chunk in chunks)),
        "stale_chunks_removed": len(stale_ids),
        "collection_name": collection.name,
        "vector_database": "ChromaDB",
        "status": "indexed"
    }


def search_document_chunks(
    document_id: str,
    query: str,
    top_k: int = 3
) -> dict:

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty")

    if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1 or top_k > 20:
        raise ValueError("top_k must be between 1 and 20")

    stored = collection.get(
        where={"document_id": document_id},
        include=["documents", "metadatas"]
    )

    ids = stored.get("ids", [])
    documents = stored.get("documents", [])
    metadatas = stored.get("metadatas", [])

    total_count = len(ids)

    if total_count == 0:
        return {
            "document_id": document_id,
            "query": query,
            "total_matches": 0,
            "search_method": "hybrid",
            "matches": []
        }

    semantic_results = collection.query(
        query_texts=[query],
        n_results=total_count,
        where={"document_id": document_id}
    )

    semantic_ids = semantic_results["ids"][0]
    semantic_distances = semantic_results["distances"][0]

    distance_by_id = dict(
        zip(semantic_ids, semantic_distances)
    )

    chunks = []

    for chunk_id, document, metadata in zip(
        ids, documents, metadatas
    ):
        chunks.append({
            "id": chunk_id,
            "text": document,
            "metadata": metadata,
            "distance": distance_by_id.get(chunk_id, 2.0)
        })

    ranked = _rank_chunks(query, chunks)

    relevant = [
        match for match in ranked
        if _is_relevant(match)
    ]

    matches = relevant[:min(top_k, len(relevant))]

    return {
        "document_id": document_id,
        "query": query,
        "total_matches": len(matches),
        "search_method": "hybrid_relevance_filtered",
        "matches": matches
    }

# SKILLS_QUERY_PRIORITY_PATCH
_original_rank_chunks_before_skills_priority = _rank_chunks

def _rank_chunks(query, chunks):
    ranked = _original_rank_chunks_before_skills_priority(query, chunks)

    q = query.lower()
    programming_question = (
        ("programming" in q and "language" in q)
        or "which languages" in q
        or "what languages" in q
    )

    if programming_question:
        for item in ranked:
            section = str(item.get("metadata", {}).get("section", "")).upper()

            if section == "SKILLS":
                item["relevance_score"] = min(
                    1.0,
                    float(item.get("relevance_score", 0)) + 0.40
                )

        ranked.sort(
            key=lambda item: (
                float(item.get("relevance_score", 0)),
                int(item.get("keyword_score", 0)),
                -float(item.get("distance", 2))
            ),
            reverse=True
        )

    return ranked


def delete_document_chunks(document_id: str) -> int:
    existing = collection.get(
        where={"document_id": document_id}
    )

    ids = existing.get("ids", [])

    if ids:
        collection.delete(ids=ids)

    verification = collection.get(
        where={"document_id": document_id}
    )

    if verification.get("ids"):
        raise RuntimeError("Vector deletion verification failed.")

    return len(ids)


def is_document_indexed(document_id: str) -> bool:
    """
    Check whether a document has actual vectors in ChromaDB.
    """
    records = collection.get(
        where={"document_id": document_id}
    )

    ids = records.get("ids", [])

    if ids:
        return True

    # Defensive fallback for records identified by their deterministic IDs.
    all_records = collection.get()
    prefix = f"{document_id}_chunk_"

    return any(
        record_id.startswith(prefix)
        for record_id in all_records.get("ids", [])
    )
