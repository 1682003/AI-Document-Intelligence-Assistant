import { useEffect, useState } from "react";
import "./App.css";

const API = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000").replace(/\/$/, "");

export default function App() {
  const [documentId, setDocumentId] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [documents, setDocuments] = useState([]);
  const [file, setFile] = useState(null);
  const [status, setStatus] = useState("Upload a PDF or select an existing document.");
  const [busy, setBusy] = useState(false);
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [sources, setSources] = useState([]);
  const [documentInfo, setDocumentInfo] = useState(null);

  async function apiRequest(path, options = {}) {
    const response = await fetch(`${API}${path}`, options);
    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
      throw new Error(data.detail || `Request failed: ${response.status}`);
    }

    return data;
  }

  async function refreshDocuments() {
    try {
      const result = await apiRequest("/api/documents");
      setDocuments(result.documents || []);
    } catch (error) {
      setStatus(`Could not load documents: ${error.message}`);
    }
  }

  useEffect(() => {
    refreshDocuments();
  }, []);

  function selectDocument(doc) {
    setDocumentId(doc.document_id);
    setDocumentInfo({
      name: doc.filename,
      size: doc.file_size_bytes
    });

    const storageKey = `documind-session-${doc.document_id}`;
    let currentSession = sessionStorage.getItem(storageKey);

    if (!currentSession) {
      currentSession = crypto.randomUUID();
      sessionStorage.setItem(storageKey, currentSession);
    }

    setSessionId(currentSession);
    setMessages([]);
    setSources([]);
    setStatus(
      doc.indexed
        ? "Document selected. Ready for questions."
        : "Document selected. Process it to enable AI questions."
    );
  }

  async function uploadDocument() {
    if (!file) {
      setStatus("Please select a PDF first.");
      return;
    }

    setBusy(true);
    setStatus("Uploading PDF...");

    try {
      const body = new FormData();
      body.append("file", file);

      const result = await apiRequest("/api/documents/upload", {
        method: "POST",
        body
      });

      await refreshDocuments();

      const newDocument = {
        document_id: result.document_id,
        filename: result.original_filename,
        file_size_bytes: result.file_size_bytes,
        indexed: false
      };

      selectDocument(newDocument);
      setFile(null);
      setStatus("PDF uploaded. Now process your document.");
    } catch (error) {
      setStatus(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function processDocument() {
    if (!documentId) return;

    setBusy(true);

    try {
      setStatus("Extracting PDF text...");
      const extracted = await apiRequest(
        `/api/documents/${documentId}/extract`,
        { method: "POST" }
      );

      setStatus(
        `Extracted ${extracted.total_characters} characters. Creating chunks...`
      );

      const chunked = await apiRequest(
        `/api/documents/${documentId}/chunk`,
        { method: "POST" }
      );

      setStatus(
        `${chunked.total_chunks} chunks created. Building vector index...`
      );

      await apiRequest(
        `/api/documents/${documentId}/index`,
        { method: "POST" }
      );

      await refreshDocuments();

      setStatus(
        `Ready! ${chunked.total_chunks} chunks indexed. Ask questions now.`
      );
    } catch (error) {
      setStatus(`Processing failed: ${error.message}`);
    } finally {
      setBusy(false);
    }
  }

  async function deleteDocument() {
    if (!documentId || busy) return;

    const confirmed = window.confirm(
      "Delete this document, its extracted text, chunks, vectors and conversation history? This cannot be undone."
    );

    if (!confirmed) return;

    setBusy(true);

    try {
      const result = await apiRequest(
        `/api/documents/${documentId}`,
        { method: "DELETE" }
      );

      sessionStorage.removeItem(`documind-session-${documentId}`);

      setDocumentId("");
      setSessionId("");
      setDocumentInfo(null);
      setMessages([]);
      setSources([]);

      await refreshDocuments();

      setStatus(
        `Document deleted. ${result.deleted_vectors} vectors removed.`
      );
    } catch (error) {
      setStatus(`Deletion failed: ${error.message}`);
    } finally {
      setBusy(false);
    }
  }

  async function resetConversation() {
    if (!documentId || !sessionId || busy) return;

    setBusy(true);

    try {
      await apiRequest(
        `/api/documents/${documentId}/sessions/${sessionId}`,
        { method: "DELETE" }
      );

      const newSessionId = crypto.randomUUID();

      sessionStorage.setItem(
        `documind-session-${documentId}`,
        newSessionId
      );

      setSessionId(newSessionId);
      setMessages([]);
      setSources([]);
      setStatus("Conversation memory cleared. Start a new conversation.");
    } catch (error) {
      setStatus(`Could not clear conversation: ${error.message}`);
    } finally {
      setBusy(false);
    }
  }

  async function askQuestion(event) {
    event.preventDefault();

    const query = question.trim();

    if (!query || !documentId || !sessionId || busy) return;

    setMessages(previous => [
      ...previous,
      { role: "user", content: query }
    ]);

    setQuestion("");
    setBusy(true);
    setStatus("Searching document and generating an answer...");
    setSources([]);

    try {
      const result = await apiRequest(
        `/api/documents/${documentId}/chat`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            query,
            top_k: 4,
            session_id: sessionId
          })
        }
      );

      setMessages(previous => [
        ...previous,
        { role: "assistant", content: result.answer }
      ]);

      setSources(result.sources || []);
      setStatus(
        `Answered using ${result.retrieved_chunks} chunks. Model: ${result.model}`
      );
    } catch (error) {
      setMessages(previous => [
        ...previous,
        { role: "error", content: error.message }
      ]);
      setStatus("Question answering failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-icon">AI</div>
          <div>
            <h1>DocuMind</h1>
            <p>AI Document Intelligence Assistant</p>
          </div>
        </div>
        <span className="local-badge">LOCAL AI</span>
      </header>

      <section className="hero">
        <span className="eyebrow">DOCUMENT INTELLIGENCE</span>
        <h2>Your documents.<br />Understood by AI.</h2>
        <p>
          Upload multiple PDFs, manage your documents and ask questions
          using retrieval-augmented generation with conversation memory.
        </p>
      </section>

      <section className="workspace">
        <div className="panel">
          <div className="panel-heading">
            <div>
              <span className="step">01 — DOCUMENT LIBRARY</span>
              <h3>Your documents</h3>
            </div>
            <span className="panel-symbol">▤</span>
          </div>

          <div className="document-list">
            {documents.length === 0 && (
              <p className="muted">No documents uploaded yet.</p>
            )}

            {documents.map(doc => (
              <button
                type="button"
                className={`document-option ${documentId === doc.document_id ? "selected" : ""}`}
                key={doc.document_id}
                onClick={() => selectDocument(doc)}
                disabled={busy}
              >
                <span className="document-option-icon">PDF</span>
                <span className="document-option-info">
                  <strong>{doc.filename}</strong>
                  <small>
                    {doc.indexed ? "Indexed" : doc.extracted ? "Extracted" : "Not processed"}
                    {" · "}
                    {(doc.file_size_bytes / 1024).toFixed(1)} KB
                  </small>
                </span>
                <span className="document-option-arrow">→</span>
              </button>
            ))}
          </div>

          <label className="file-drop">
            <span className="file-symbol">PDF</span>
            <strong>{file ? file.name : "Choose another PDF"}</strong>
            <small>
              {file
                ? `${(file.size / 1024).toFixed(1)} KB`
                : "Maximum file size: 10 MB"}
            </small>
            <input
              type="file"
              accept=".pdf,application/pdf"
              onChange={event => setFile(event.target.files?.[0] || null)}
            />
          </label>

          <button
            className="primary-button"
            onClick={uploadDocument}
            disabled={busy || !file}
          >
            Upload document <span>→</span>
          </button>

          {documentInfo && (
            <div className="document-info">
              <span className="success-dot"></span>
              <div>
                <strong>{documentInfo.name}</strong>
                <small>Selected document: {documentId}</small>
              </div>
            </div>
          )}

          <button
            className="danger-button"
            onClick={deleteDocument}
            disabled={busy || !documentId}
          >
            Delete selected document
          </button>
        </div>

        <div className="panel">
          <div className="panel-heading">
            <div>
              <span className="step">02 — PROCESSING</span>
              <h3>Prepare for AI</h3>
            </div>
            <span className="panel-symbol">⌘</span>
          </div>

          <div className="pipeline">
            <div>
              <span>1</span>
              <div>
                <strong>Text extraction</strong>
                <small>Read PDF content</small>
              </div>
            </div>
            <div>
              <span>2</span>
              <div>
                <strong>Chunking</strong>
                <small>Divide into smaller sections</small>
              </div>
            </div>
            <div>
              <span>3</span>
              <div>
                <strong>Vector indexing</strong>
                <small>Prepare semantic retrieval</small>
              </div>
            </div>
          </div>

          <button
            className="primary-button"
            onClick={processDocument}
            disabled={busy || !documentId}
          >
            Process selected document <span>→</span>
          </button>
        </div>
      </section>

      <section className="status-panel">
        <span className="status-indicator"></span>
        <div>
          <strong>System status</strong>
          <p>{status}</p>
        </div>
      </section>

      <section className="chat-panel">
        <div className="panel-heading">
          <div>
            <span className="step">03 — AI ASSISTANT</span>
            <h3>Ask your document</h3>
          </div>
          <span className="local-badge">QWEN 2.5</span>
        </div>

        <div className="chat-actions">
          <span>
            {sessionId ? "Session memory active" : "Select a document to start"}
          </span>
          <button
            type="button"
            onClick={resetConversation}
            disabled={busy || !sessionId}
          >
            Clear conversation
          </button>
        </div>

        <div className="chat-window">
          {messages.length === 0 && (
            <div className="empty-chat">
              <div className="chat-icon">✳</div>
              <h4>Start a conversation</h4>
              <p>
                Ask questions and use follow-up questions without repeating
                the entire context.
              </p>
            </div>
          )}

          {messages.map((message, index) => (
            <div className={`message ${message.role}`} key={index}>
              <span>
                {message.role === "user"
                  ? "YOU"
                  : message.role === "error"
                    ? "ERROR"
                    : "AI ASSISTANT"}
              </span>
              <p>{message.content}</p>
            </div>
          ))}
        </div>

        <form className="chat-form" onSubmit={askQuestion}>
          <input
            value={question}
            onChange={event => setQuestion(event.target.value)}
            placeholder="Ask something about your document..."
            disabled={busy || !documentId}
            maxLength={1000}
          />
          <button
            type="submit"
            disabled={busy || !documentId || !question.trim()}
          >
            Send ↗
          </button>
        </form>

        {sources.length > 0 && (
          <div className="sources">
            <h4>Retrieved source chunks</h4>
            {sources.map((source, index) => (
              <div className="source-item" key={index}>
                <strong>Chunk {source.chunk_number}</strong>
                <p>{source.excerpt}</p>
              </div>
            ))}
          </div>
        )}
      </section>

      <footer>
        <span>DOCUMIND · AI DOCUMENT INTELLIGENCE</span>
        <span>FASTAPI · CHROMADB · SQLITE · OLLAMA</span>
      </footer>
    </main>
  );
}
