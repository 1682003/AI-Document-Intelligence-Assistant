import { useEffect, useState } from "react";
import "./App.css";

const API = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000").replace(/\/+$/, "");
const SUPABASE_URL = (import.meta.env.VITE_SUPABASE_URL || "").replace(/\/+$/, "");
const SUPABASE_ANON_KEY = import.meta.env.VITE_SUPABASE_ANON_KEY || "";
const AUTH_STORAGE_KEY = "documind-auth-session";
const CLOUD_MODE = (import.meta.env.VITE_DOCUMIND_MODE || "local").toLowerCase() === "supabase";

function readStoredSession() {
  try {
    const raw = sessionStorage.getItem(AUTH_STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export default function App() {
  const [authSession, setAuthSession] = useState(() => readStoredSession());
  const [authMode, setAuthMode] = useState("login");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authBusy, setAuthBusy] = useState(false);
  const [authMessage, setAuthMessage] = useState("");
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

  function saveAuthSession(session) {
    setAuthSession(session);
    if (session) sessionStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session));
    else sessionStorage.removeItem(AUTH_STORAGE_KEY);
  }

  async function getAccessToken() {
    if (!authSession?.access_token) throw new Error("Please sign in to continue.");
    const expiresAt = Number(authSession.expires_at || 0);
    if (expiresAt > Math.floor(Date.now() / 1000) + 60) return authSession.access_token;
    if (!authSession.refresh_token || !SUPABASE_URL || !SUPABASE_ANON_KEY) {
      saveAuthSession(null);
      throw new Error("Your session expired. Please sign in again.");
    }
    const response = await fetch(`${SUPABASE_URL}/auth/v1/token?grant_type=refresh_token`, {
      method: "POST",
      headers: { "Content-Type": "application/json", apikey: SUPABASE_ANON_KEY },
      body: JSON.stringify({ refresh_token: authSession.refresh_token })
    });
    const refreshed = await response.json().catch(() => ({}));
    if (!response.ok || !refreshed.access_token) {
      saveAuthSession(null);
      throw new Error("Your session expired. Please sign in again.");
    }
    const nextSession = { ...refreshed, expires_at: refreshed.expires_at || Math.floor(Date.now() / 1000) + (refreshed.expires_in || 3600) };
    saveAuthSession(nextSession);
    return nextSession.access_token;
  }

  async function apiRequest(path, options = {}) {
    const accessToken = await getAccessToken();
    const headers = new Headers(options.headers || {});
    headers.set("Authorization", `Bearer ${accessToken}`);
    const response = await fetch(`${API}${path}`, { ...options, headers });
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
    if (!authSession?.access_token) return undefined;

    let cancelled = false;
    async function loadDocuments() {
      try {
        let token = authSession.access_token;
        const expiresAt = Number(authSession.expires_at || 0);
        if (expiresAt <= Math.floor(Date.now() / 1000) + 60) {
          if (!authSession.refresh_token) throw new Error("Your session expired. Please sign in again.");
          const refreshResponse = await fetch(`${SUPABASE_URL}/auth/v1/token?grant_type=refresh_token`, {
            method: "POST",
            headers: { "Content-Type": "application/json", apikey: SUPABASE_ANON_KEY },
            body: JSON.stringify({ refresh_token: authSession.refresh_token })
          });
          const refreshed = await refreshResponse.json().catch(() => ({}));
          if (!refreshResponse.ok || !refreshed.access_token) throw new Error("Your session expired. Please sign in again.");
          const nextSession = {
            ...refreshed,
            expires_at: refreshed.expires_at || Math.floor(Date.now() / 1000) + (refreshed.expires_in || 3600)
          };
          token = nextSession.access_token;
          if (!cancelled) saveAuthSession(nextSession);
        }

        const response = await fetch(`${API}/api/documents`, {
          headers: { Authorization: `Bearer ${token}` }
        });
        const result = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(result.detail || `Request failed: ${response.status}`);
        if (!cancelled) setDocuments(result.documents || []);
      } catch (error) {
        if (!cancelled) setStatus(`Could not load documents: ${error.message}`);
      }
    }

    void loadDocuments();
    return () => { cancelled = true; };
  }, [authSession]);

  async function submitAuth(event) {
    event.preventDefault();
    if (!SUPABASE_URL || !SUPABASE_ANON_KEY) {
      setAuthMessage("Supabase frontend configuration is missing. Add VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY to frontend/.env.local, then restart Vite.");
      return;
    }
    if (!authEmail.trim() || authPassword.length < 6) {
      setAuthMessage("Enter a valid email and a password with at least 6 characters.");
      return;
    }
    setAuthBusy(true);
    setAuthMessage(authMode === "signup" ? "Creating your account..." : "Signing in...");
    try {
      const isSignup = authMode === "signup";
      const response = await fetch(
        isSignup ? `${SUPABASE_URL}/auth/v1/signup` : `${SUPABASE_URL}/auth/v1/token?grant_type=password`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json", apikey: SUPABASE_ANON_KEY },
          body: JSON.stringify({ email: authEmail.trim(), password: authPassword })
        }
      );
      const result = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(result.msg || result.message || result.error_description || result.error || "Authentication failed.");
      if (!result.access_token) {
        setAuthMessage("Account request received. Check your email for the confirmation link, then return here and sign in.");
        setAuthMode("login");
        return;
      }
      saveAuthSession({ ...result, expires_at: result.expires_at || Math.floor(Date.now() / 1000) + (result.expires_in || 3600) });
      setAuthPassword("");
      setAuthMessage("");
      setStatus("Signed in. Your private document library is loading.");
    } catch (error) {
      setAuthMessage(error.message);
    } finally {
      setAuthBusy(false);
    }
  }

  async function signOut() {
    try {
      if (authSession?.access_token && SUPABASE_URL && SUPABASE_ANON_KEY) {
        await fetch(`${SUPABASE_URL}/auth/v1/logout`, {
          method: "POST",
          headers: { apikey: SUPABASE_ANON_KEY, Authorization: `Bearer ${authSession.access_token}` }
        });
      }
    } finally {
      saveAuthSession(null);
      setDocuments([]);
      setDocumentId("");
      setSessionId("");
      setDocumentInfo(null);
      setMessages([]);
      setSources([]);
      setStatus("Sign in to access your private documents.");
    }
  }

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
        `Answered using ${(result.retrieved_chunks || []).length} chunks. Model: ${result.model}`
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

  if (!authSession) {
    return (
      <main className="app-shell auth-shell">
        <header className="topbar">
          <div className="brand"><div className="brand-icon">AI</div><div><h1>DocuMind</h1><p>AI Document Intelligence Assistant</p></div></div>
          <span className="local-badge">SECURE ACCESS</span>
        </header>
        <section className="auth-card">
          <span className="eyebrow">PRIVATE DOCUMENT WORKSPACE</span>
          <h2>{authMode === "signup" ? "Create your account" : "Welcome back"}</h2>
          <p>Your documents are isolated to your signed-in account.</p>
          <form onSubmit={submitAuth} className="auth-form">
            <label>Email address<input type="email" autoComplete="email" value={authEmail} onChange={event => setAuthEmail(event.target.value)} required /></label>
            <label>Password<input type="password" autoComplete={authMode === "signup" ? "new-password" : "current-password"} minLength={6} value={authPassword} onChange={event => setAuthPassword(event.target.value)} required /></label>
            <button className="primary-button" type="submit" disabled={authBusy}>{authBusy ? "Please wait..." : authMode === "signup" ? "Create account" : "Sign in"} <span>→</span></button>
          </form>
          {authMessage && <p className="auth-message" role="status">{authMessage}</p>}
          <button className="auth-switch" type="button" onClick={() => { setAuthMode(authMode === "signup" ? "login" : "signup"); setAuthMessage(""); }}>{authMode === "signup" ? "Already registered? Sign in" : "New to DocuMind? Create an account"}</button>
          <p className="auth-footnote">Authentication is provided by Supabase. Use a strong, unique password.</p>
        </section>
      </main>
    );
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
        <div className="topbar-actions"><span className="local-badge">{CLOUD_MODE ? "CLOUD AI" : "LOCAL AI"}</span><button className="signout-button" type="button" onClick={signOut}>Sign out</button></div>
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
          <span className="local-badge">{CLOUD_MODE ? "GEMINI" : "QWEN 2.5"}</span>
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
        <span>{CLOUD_MODE ? "FASTAPI · SUPABASE · PGVECTOR · GEMINI" : "FASTAPI · CHROMADB · SQLITE · OLLAMA"}</span>
      </footer>
    </main>
  );
}
