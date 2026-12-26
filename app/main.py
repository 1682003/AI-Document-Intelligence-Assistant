import json
import logging
import os
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from pypdf import PdfReader

from app.security import AuthenticationError, verify_supabase_access_token

from app.services.document_service import extract_pdf_text
from app.services.chunking_service import split_text_into_chunks
from app.services.cloud_service import CloudServiceError, GeminiEmbeddingClient, SupabaseUserClient
from app.services.cloud_rag_service import answer_cloud_document_question
from app.services.chunking_service import process_document_chunks


load_dotenv()

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper())
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI Document Intelligence Assistant",
    description="An AI-powered document question-answering application",
    version="1.1.0"
)

_default_origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
_allowed_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ALLOWED_ORIGINS", ",".join(_default_origins)).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

bearer_scheme = HTTPBearer(auto_error=False)

def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Authentication required", headers={"WWW-Authenticate": "Bearer"})
    try:
        user = verify_supabase_access_token(credentials.credentials)
        # Keep the verified bearer token only in the request-scoped user object.
        # Cloud data access uses this JWT so Supabase RLS remains authoritative.
        user["access_token"] = credentials.credentials
        return user
    except AuthenticationError:
        raise HTTPException(status_code=401, detail="Invalid or expired access token", headers={"WWW-Authenticate": "Bearer"})


def cloud_mode() -> bool:
    return os.getenv("DOCUMIND_DATA_BACKEND", "local").strip().lower() == "supabase"


def cloud_client(user: dict) -> SupabaseUserClient:
    return SupabaseUserClient(user["access_token"])


def cloud_pdf_text(content: bytes) -> dict:
    try:
        reader = PdfReader(BytesIO(content))
        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported yet")
        pages = [
            {"page_number": number, "text": (page.extract_text() or "").strip()}
            for number, page in enumerate(reader.pages, start=1)
        ]
        full_text = "\n\n".join(
            f"--- Page {page['page_number']} ---\n{page['text']}"
            for page in pages if page["text"]
        )
        if not full_text.strip():
            raise ValueError("No extractable text found. This PDF may be scanned or image-only.")
        return {
            "total_pages": len(reader.pages),
            "pages_with_text": sum(bool(page["text"]) for page in pages),
            "total_characters": len(full_text),
            "extracted_text": full_text,
        }
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Could not read PDF: {exc}") from exc


def require_document_owner(document_id: str, user_id: str, user: dict | None = None) -> dict:
    if cloud_mode():
        if user is None:
            raise HTTPException(status_code=404, detail="Document not found")
        try:
            metadata = cloud_client(user).get_document(document_id)
        except CloudServiceError:
            logger.exception("Cloud document ownership lookup failed")
            raise HTTPException(status_code=502, detail="Cloud document lookup failed")
        if not metadata or metadata.get("user_id") != user_id:
            raise HTTPException(status_code=404, detail="Document not found")
        return metadata

    metadata_path = DOCUMENT_DIR / f"{document_id}.meta.json"
    pdf_path = DOCUMENT_DIR / f"{document_id}.pdf"
    if not pdf_path.is_file() or not metadata_path.is_file():
        raise HTTPException(status_code=404, detail="Document not found")
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        logger.exception("Document metadata could not be read")
        raise HTTPException(status_code=500, detail="Document metadata is unavailable")
    if metadata.get("user_id") != user_id:
        raise HTTPException(status_code=404, detail="Document not found")
    return metadata


DOCUMENT_DIR = Path(os.getenv("APP_DOCUMENT_DIR", "documents"))
MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE_MB", "10")) * 1024 * 1024
DOCUMENT_DIR.mkdir(parents=True, exist_ok=True)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=3, ge=1, le=10)


class ChatRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=4, ge=1, le=6)
    session_id: str | None = None


def validate_document_id(document_id: str):
    try:
        return str(UUID(document_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=400, detail="Invalid document ID")


def validate_session_id(session_id: str):
    try:
        return str(UUID(session_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(status_code=400, detail="Invalid session ID")


def document_paths(document_id: str):
    return [
        DOCUMENT_DIR / f"{document_id}.pdf",
        DOCUMENT_DIR / f"{document_id}.txt",
        DOCUMENT_DIR / f"{document_id}_chunks.txt",
        DOCUMENT_DIR / f"{document_id}.meta.json"
    ]


@app.get("/")
def home():
    return {
        "message": "Welcome to AI Document Intelligence Assistant",
        "status": "Running",
        "version": "1.1.0"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/api/documents")
def list_documents(user: dict = Depends(get_current_user)):
    if cloud_mode():
        try:
            rows = cloud_client(user).list_documents()
            documents = [{
                "document_id": row["id"],
                "filename": row["original_filename"],
                "file_size_bytes": row["file_size_bytes"],
                "extracted": row.get("status") in ("processing", "indexed"),
                "chunked": (row.get("total_chunks") or 0) > 0,
                "indexed": row.get("status") == "indexed",
                "uploaded_at": row.get("created_at"),
            } for row in rows]
            return {"total_documents": len(documents), "documents": documents}
        except CloudServiceError:
            logger.exception("Cloud document listing failed")
            raise HTTPException(status_code=502, detail="Cloud document listing failed")

    from app.services.vector_service import is_document_indexed

    documents = []

    for pdf_path in DOCUMENT_DIR.glob("*.pdf"):
        try:
            document_id = str(UUID(pdf_path.stem))
        except ValueError:
            continue

        metadata_path = DOCUMENT_DIR / f"{document_id}.meta.json"
        if not metadata_path.is_file():
            continue

        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            logger.warning("Skipping document with unreadable metadata: %s", document_id)
            continue

        if metadata.get("user_id") != user["user_id"]:
            continue

        original_filename = metadata.get("original_filename", pdf_path.name)
        uploaded_at = metadata.get("uploaded_at")

        text_path = DOCUMENT_DIR / f"{document_id}.txt"
        chunks_path = DOCUMENT_DIR / f"{document_id}_chunks.txt"

        documents.append({
            "document_id": document_id,
            "filename": original_filename,
            "file_size_bytes": pdf_path.stat().st_size,
            "extracted": text_path.exists(),
            "chunked": chunks_path.exists(),
            "indexed": is_document_indexed(document_id),
            "uploaded_at": uploaded_at
        })

    documents.sort(
        key=lambda item: item.get("uploaded_at") or "",
        reverse=True
    )

    return {
        "total_documents": len(documents),
        "documents": documents
    }


@app.post("/api/documents/upload")
async def upload_document(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")

    if Path(file.filename).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported"
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty")

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File is too large. Maximum allowed size is {MAX_FILE_SIZE // (1024 * 1024)} MB"
        )

    if not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is not a valid PDF"
        )

    document_id = str(uuid4())
    stored_filename = f"{document_id}.pdf"

    metadata = {
        "document_id": document_id,
        "user_id": user["user_id"],
        "original_filename": Path(file.filename).name,
        "uploaded_at": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        ).isoformat(),
        "indexed": False
    }

    if cloud_mode():
        client = cloud_client(user)
        storage_path = None
        try:
            storage_path = client.upload_pdf(
                user["user_id"], document_id, metadata["original_filename"], content
            )
            client.create_document({
                "id": document_id,
                "user_id": user["user_id"],
                "original_filename": metadata["original_filename"],
                "storage_path": storage_path,
                "file_size_bytes": len(content),
                "mime_type": "application/pdf",
                "status": "uploaded",
                "total_chunks": 0,
            })
        except CloudServiceError:
            if storage_path:
                try:
                    client.delete_pdf(storage_path)
                except CloudServiceError:
                    logger.exception("Cloud upload rollback failed")
            logger.exception("Cloud PDF upload failed")
            raise HTTPException(status_code=502, detail="Cloud PDF upload failed")
    else:
        (DOCUMENT_DIR / stored_filename).write_bytes(content)
        (DOCUMENT_DIR / f"{document_id}.meta.json").write_text(
            json.dumps(metadata, indent=2), encoding="utf-8"
        )

    return {
        "message": "PDF uploaded successfully",
        "document_id": document_id,
        "original_filename": metadata["original_filename"],
        "stored_filename": stored_filename,
        "file_size_bytes": len(content),
        "status": "uploaded"
    }


@app.delete("/api/documents/{document_id}")
def remove_document(document_id: str, user: dict = Depends(get_current_user)):
    document_id = validate_document_id(document_id)
    metadata = require_document_owner(document_id, user['user_id'], user)

    if cloud_mode():
        try:
            client = cloud_client(user)
            client.delete_pdf(metadata["storage_path"])
            client.delete_document_data(document_id)
            return {
                "message": "Document and associated cloud data deleted",
                "document_id": document_id,
                "deleted_vectors": metadata.get("total_chunks", 0),
                "deleted_conversation_messages": 0,
                "status": "deleted",
            }
        except CloudServiceError:
            logger.exception("Cloud document deletion failed")
            raise HTTPException(status_code=502, detail="Cloud document deletion failed")

    pdf_path = DOCUMENT_DIR / f"{document_id}.pdf"

    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="Document not found")

    try:
        from app.services.vector_service import delete_document_chunks
        from app.services.conversation_service import delete_document_history

        deleted_vectors = delete_document_chunks(document_id)

        deleted_files = []

        for path in document_paths(document_id):
            if path.exists():
                path.unlink()
                deleted_files.append(path.name)

        deleted_messages = delete_document_history(document_id)

        return {
            "message": "Document and associated data deleted",
            "document_id": document_id,
            "deleted_files": deleted_files,
            "deleted_vectors": deleted_vectors,
            "deleted_conversation_messages": deleted_messages,
            "status": "deleted"
        }

    except Exception:
        logger.exception("Document deletion failed")
        raise HTTPException(
            status_code=500,
            detail="Document deletion failed. Check server logs."
        )


@app.post("/api/documents/{document_id}/extract")
def extract_document(document_id: str, user: dict = Depends(get_current_user)):
    document_id = validate_document_id(document_id)
    metadata = require_document_owner(document_id, user['user_id'], user)

    try:
        if cloud_mode():
            client = cloud_client(user)
            content = client.download_pdf(metadata["storage_path"])
            result = cloud_pdf_text(content)
            client.update_document(document_id, {
                "status": "processing", "total_pages": result["total_pages"]
            })
            return {
                "message": "PDF text extracted successfully",
                "document_id": document_id,
                "total_pages": result["total_pages"],
                "pages_with_text": result["pages_with_text"],
                "total_characters": result["total_characters"],
                "text_file": None,
                "text_preview": result["extracted_text"][:1000],
                "status": "extracted",
            }

        result = extract_pdf_text(document_id)

        return {
            "message": "PDF text extracted successfully",
            "document_id": result["document_id"],
            "total_pages": result["total_pages"],
            "pages_with_text": result["pages_with_text"],
            "total_characters": result["total_characters"],
            "text_file": result["text_file"],
            "text_preview": result["extracted_text"][:1000],
            "status": "extracted"
        }

    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Document not found")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.post("/api/documents/{document_id}/chunk")
def chunk_document(document_id: str, user: dict = Depends(get_current_user)):
    document_id = validate_document_id(document_id)
    metadata = require_document_owner(document_id, user['user_id'], user)

    try:
        if cloud_mode():
            client = cloud_client(user)
            content = client.download_pdf(metadata["storage_path"])
            extracted = cloud_pdf_text(content)
            chunks = split_text_into_chunks(extracted["extracted_text"])
            embedding_client = GeminiEmbeddingClient()
            vectors = embedding_client.embed_many(
                [chunk["text"] for chunk in chunks],
                task_type="RETRIEVAL_DOCUMENT",
            )
            for chunk, vector in zip(chunks, vectors):
                chunk["embedding"] = vector
            client.replace_chunks(document_id, user["user_id"], chunks)
            client.update_document(document_id, {
                "status": "processing",
                "total_pages": extracted["total_pages"],
                "total_chunks": len(chunks),
            })
            return {
                "message": "Cloud chunking and embedding completed",
                "document_id": document_id,
                "total_chunks": len(chunks),
                "chunk_size": 1000,
                "chunk_overlap": 120,
                "total_characters": extracted["total_characters"],
                "chunks_file": None,
                "chunk_preview": [
                    {key: value for key, value in chunk.items() if key != "embedding"}
                    for chunk in chunks[:3]
                ],
                "status": "chunked",
            }

        result = process_document_chunks(document_id)

        return {
            "message": "Document chunking completed successfully",
            "document_id": result["document_id"],
            "total_chunks": result["total_chunks"],
            "chunk_size": result["chunk_size"],
            "chunk_overlap": result["chunk_overlap"],
            "total_characters": result["total_characters"],
            "chunks_file": result["chunks_file"],
            "chunk_preview": result["chunks"][:3],
            "status": "chunked"
        }

    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except CloudServiceError:
        logger.exception("Cloud chunking or embedding failed")
        raise HTTPException(status_code=502, detail="Cloud chunking or embedding failed")


@app.post("/api/documents/{document_id}/index")
def index_document(document_id: str, user: dict = Depends(get_current_user)):
    document_id = validate_document_id(document_id)
    metadata = require_document_owner(document_id, user['user_id'], user)

    try:
        if cloud_mode():
            total_chunks = int(metadata.get("total_chunks") or 0)
            if total_chunks < 1:
                raise ValueError("Create document chunks before indexing")
            cloud_client(user).update_document(document_id, {"status": "indexed"})
            return {
                "document_id": document_id,
                "total_chunks_indexed": total_chunks,
                "vector_database": "Supabase pgvector",
                "embedding_model": os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"),
                "status": "indexed",
            }

        from app.services.vector_service import index_document_chunks
        result = index_document_chunks(document_id)

        metadata_path = DOCUMENT_DIR / f"{document_id}.meta.json"

        if metadata_path.exists():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            metadata["indexed"] = True
            metadata_path.write_text(
                json.dumps(metadata, indent=2),
                encoding="utf-8"
            )

        return result

    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except CloudServiceError:
        logger.exception("Cloud document indexing failed")
        raise HTTPException(status_code=502, detail="Cloud document indexing failed")
    except Exception:
        logger.exception("Document indexing failed")
        raise HTTPException(
            status_code=500,
            detail="Vector indexing failed. Check server logs."
        )


@app.post("/api/documents/{document_id}/search")
def search_document(document_id: str, request: SearchRequest, user: dict = Depends(get_current_user)):
    document_id = validate_document_id(document_id)
    require_document_owner(document_id, user['user_id'], user)

    try:
        if cloud_mode():
            embedding = GeminiEmbeddingClient().embed(
                request.query, task_type="RETRIEVAL_QUERY"
            )
            matches = cloud_client(user).search_chunks(
                embedding, document_id=document_id, top_k=request.top_k
            )
            return {
                "document_id": document_id,
                "query": request.query,
                "total_matches": len(matches),
                "search_method": "supabase_pgvector",
                "matches": [{
                    "id": match.get("chunk_id"),
                    "text": match.get("content"),
                    "metadata": {
                        "chunk_number": match.get("chunk_number"),
                        "section": match.get("section"),
                        "start_index": match.get("start_index"),
                        "end_index": match.get("end_index"),
                    },
                    "relevance_score": match.get("similarity"),
                } for match in matches],
            }

        from app.services.vector_service import search_document_chunks
        return search_document_chunks(
            document_id=document_id,
            query=request.query,
            top_k=request.top_k
        )

    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except CloudServiceError:
        logger.exception("Cloud document search failed")
        raise HTTPException(status_code=502, detail="Cloud document search failed")
    except Exception:
        logger.exception("Document search failed")
        raise HTTPException(
            status_code=500,
            detail="Document search failed. Check server logs."
        )


@app.post("/api/documents/{document_id}/chat")
def chat_with_document(document_id: str, request: ChatRequest, user: dict = Depends(get_current_user)):
    document_id = validate_document_id(document_id)
    require_document_owner(document_id, user['user_id'], user)

    session_id = request.session_id or str(uuid4())
    session_id = validate_session_id(session_id)
    question = request.query.strip()

    try:
        if cloud_mode():
            result = answer_cloud_document_question(
                access_token=user["access_token"],
                user_id=user["user_id"],
                document_id=document_id,
                session_id=session_id,
                question=question,
                top_k=request.top_k,
            )
            result["session_id"] = session_id
            return result

        from app.services.langgraph_rag_service import answer_document_question
        from app.services.conversation_service import get_history, save_turn

        history = get_history(
            session_id=session_id,
            document_id=document_id
        )

        result = answer_document_question(
            document_id=document_id,
            question=question,
            top_k=request.top_k,
            conversation_history=history
        )

        save_turn(
            session_id=session_id,
            document_id=document_id,
            question=question,
            answer=result["answer"]
        )

        result["session_id"] = session_id
        return result

    except RuntimeError as error:
        logger.warning("Document chat service unavailable: %s", error)
        raise HTTPException(status_code=503, detail=str(error))

    except Exception:
        logger.exception("Document question answering failed")
        raise HTTPException(
            status_code=500,
            detail="Document question answering failed. Check server logs."
        )


@app.delete("/api/documents/{document_id}/sessions/{session_id}")
def reset_conversation(document_id: str, session_id: str, user: dict = Depends(get_current_user)):
    document_id = validate_document_id(document_id)
    require_document_owner(document_id, user['user_id'], user)
    session_id = validate_session_id(session_id)

    if cloud_mode():
        try:
            cloud_client(user).clear_history(session_id, document_id)
            return {
                "message": "Conversation history cleared",
                "document_id": document_id,
                "session_id": session_id,
                "deleted_messages": None,
            }
        except CloudServiceError:
            logger.exception("Cloud conversation reset failed")
            raise HTTPException(status_code=502, detail="Cloud conversation reset failed")

    from app.services.conversation_service import clear_history
    deleted = clear_history(session_id, document_id)

    return {
        "message": "Conversation history cleared",
        "document_id": document_id,
        "session_id": session_id,
        "deleted_messages": deleted
    }
