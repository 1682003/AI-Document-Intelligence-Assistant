import json
import re
import urllib.error
import urllib.request

from app.services.vector_service import search_document_chunks


OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5:1.5b"


def answer_document_question(
    document_id: str,
    question: str,
    top_k: int = 4,
    conversation_history: list | None = None
):
    # Resolve references in follow-up questions for document retrieval.
    # Previous assistant answers are deliberately NOT used as evidence.
    retrieval_query = question

    if conversation_history:
        reference_pattern = re.compile(
            r"\b(those|these|there|them|their|it|that|"
            r"this|such|same|above|previously)\b",
            re.IGNORECASE
        )

        if reference_pattern.search(question):
            previous_questions = [
                str(item.get("content", "")).strip()
                for item in conversation_history
                if item.get("role") == "user" and item.get("content")
            ][-2:]

            if previous_questions:
                retrieval_query = " ".join(previous_questions + [question])

    retrieval = search_document_chunks(
        document_id=document_id,
        query=retrieval_query,
        top_k=top_k
    )

    matches = retrieval.get("matches", [])

    if not matches:
        return {
            "answer": "I could not find relevant information in this document.",
            "sources": [],
            "retrieved_chunks": 0,
            "model": MODEL_NAME
        }

    context_parts = []
    sources = []

    for match in matches:
        metadata = match.get("metadata") or {}
        chunk_number = metadata.get("chunk_number", "unknown")
        chunk_text = match.get("text", "")

        context_parts.append(
            f"[Chunk {chunk_number}]\n{chunk_text}"
        )

        sources.append({
            "chunk_number": chunk_number,
            "distance": match.get("distance"),
            "relevance_score": match.get("relevance_score"),
            "excerpt": chunk_text[:300]
        })

    context = "\n\n".join(context_parts)

    history_parts = []
    for item in (conversation_history or [])[-8:]:
        role = item.get("role", "")
        content = str(item.get("content", ""))[:1500]

        if role in ("user", "assistant") and content:
            history_parts.append(f"{role.upper()}: {content}")

    history_text = "\n".join(history_parts) if history_parts else "No previous conversation."

    system_prompt = (
        "You are a document question-answering assistant. "
        "Use the supplied document context as the only source of factual evidence. "
        "Previous conversation is provided only to understand follow-up questions "
        "and references such as 'there', 'that company', or 'it'. "
        "Never treat an earlier assistant answer as proof of a fact. "
        "Do not use general world knowledge to fill gaps in the document. "
        "Do not invent technologies, programming languages, employers, dates, "
        "responsibilities, or personal details. "
        "If a question asks how a listed skill was used, only explain its usage "
        "when the document explicitly describes that usage. "
        "If the document lists a skill but does not describe its usage, say "
        "that the skill is listed but its usage is not specified. "
        "If the document does not contain the answer, clearly say so. "
        "Cite supporting document chunks using [Chunk N]. "
        "Do not cite chunks that do not support the answer. "
        "Keep your answer concise and factual."
    )

    user_prompt = (
        f"PREVIOUS CONVERSATION:\n{history_text}\n\n"
        f"DOCUMENT CONTEXT:\n{context}\n\n"
        f"CURRENT QUESTION:\n{question}"
    )

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_predict": 250
        }
    }

    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            result = json.loads(response.read().decode("utf-8"))

    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Ollama returned HTTP {error.code}: {details[:500]}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            f"Cannot connect to local Ollama: {error.reason}"
        ) from error

    answer = result.get("message", {}).get("content", "").strip()

    if not answer:
        raise RuntimeError("Ollama returned an empty answer.")

    return {
        "answer": answer,
        "sources": sources,
        "retrieved_chunks": len(matches),
        "model": MODEL_NAME
    }
