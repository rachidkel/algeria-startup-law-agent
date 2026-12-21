"""Zero-dependency local Web Chat UI + Arabic Data Ingestion Drawer."""

from __future__ import annotations

import json
import secrets
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

from .agent import StartupLawAgent
from .config import BASE_DIR, Settings
from .office_ui import OFFICE_PAGE

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Algeria Startup & Data Law Assistant</title>
<link rel="icon" type="image/svg+xml" href="/static/logo-2026-icon.svg" />
<style>
  :root {
    --bg: #0b1020;
    --panel: #121a30;
    --panel-2: #182340;
    --border: #263459;
    --text: #e9eefb;
    --muted: #9aa9cc;
    --accent: #22c55e;
    --accent-soft: rgba(34, 197, 94, 0.14);
    --blue: #60a5fa;
    --amber: #fbbf24;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    background: var(--bg); color: var(--text); min-height: 100vh;
    display: flex; flex-direction: column; align-items: center;
  }
  .app {
    width: 100%; max-width: 980px; min-height: 100vh;
    display: flex; flex-direction: column; padding: 18px 16px;
  }
  header {
    display: flex; justify-content: space-between; align-items: center; gap: 12px;
    padding: 14px 18px; background: var(--panel); border: 1px solid var(--border);
    border-radius: 14px; margin-bottom: 12px;
  }
  .brand { display: flex; align-items: center; gap: 11px; }
  .brand-logo {
    width: 38px; height: 38px; flex: 0 0 38px; border-radius: 11px;
    box-shadow: 0 2px 10px rgba(0,0,0,.4);
  }
  header h1 { margin: 0; font-size: 1.1rem; }
  header p { margin: 4px 0 0; font-size: 0.84rem; color: var(--muted); }
  .header-right { display: flex; gap: 8px; align-items: center; }
  .badge {
    font-size: 0.78rem; padding: 5px 10px; border-radius: 999px;
    background: var(--accent-soft); color: var(--accent); border: 1px solid rgba(34,197,94,0.35);
    white-space: nowrap;
  }
  .toggle-btn {
    background: var(--panel-2); color: var(--text); border: 1px solid var(--border);
    padding: 6px 11px; border-radius: 9px; font-size: 0.8rem; cursor: pointer;
  }
  .ingest-panel {
    display: none; flex-direction: column; gap: 8px;
    padding: 14px; background: var(--panel); border: 1px solid var(--border);
    border-radius: 14px; margin-bottom: 12px;
  }
  .ingest-panel.open { display: flex; }
  .ingest-row { display: flex; gap: 8px; flex-wrap: wrap; }
  .ingest-panel input, .ingest-panel textarea {
    width: 100%; padding: 9px 12px; border-radius: 9px; border: 1px solid var(--border);
    background: var(--panel-2); color: var(--text); font-family: inherit; font-size: 0.88rem;
  }
  .ingest-row input { flex: 1; min-width: 180px; }
  .samples { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
  .sample-btn {
    background: var(--panel); color: var(--text); border: 1px solid var(--border);
    border-radius: 10px; padding: 7px 11px; font-size: 0.81rem; cursor: pointer;
    text-align: left; transition: border-color .15s, background .15s;
  }
  .sample-btn:hover { border-color: var(--accent); background: var(--panel-2); }
  .chat {
    flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 12px;
    padding: 16px; background: var(--panel); border: 1px solid var(--border);
    border-radius: 14px; margin-bottom: 12px; min-height: 360px; max-height: 60vh;
  }
  .msg {
    max-width: 88%; padding: 12px 15px; border-radius: 12px; line-height: 1.55;
    white-space: pre-wrap; font-size: 0.93rem;
  }
  .msg.user { align-self: flex-end; background: #1e3a5f; border: 1px solid #2b4c7e; }
  .msg.bot { align-self: flex-start; background: var(--panel-2); border: 1px solid var(--border); }
  .msg[dir="rtl"] { text-align: right; }
  .msg strong { color: var(--text); }
  .msg code {
    font-size: 0.86em; background: rgba(96, 165, 250, 0.12);
    padding: 1px 5px; border-radius: 5px;
  }
  .interactions {
    margin-top: 8px; padding: 8px 10px; border-radius: 8px;
    background: rgba(251, 191, 36, 0.08); border: 1px solid rgba(251, 191, 36, 0.3);
    color: var(--amber); font-size: 0.8rem;
  }
  .meta {
    margin-top: 10px; padding-top: 8px; border-top: 1px solid var(--border);
    font-size: 0.78rem; color: var(--muted); display: flex; flex-wrap: wrap; gap: 6px;
  }
  .pill {
    background: rgba(96,165,250,0.12); color: var(--blue); border: 1px solid rgba(96,165,250,0.28);
    padding: 2px 8px; border-radius: 999px; text-decoration: none;
  }
  form#form { display: flex; gap: 10px; }
  .disclaimer {
    margin: 10px 2px 0; font-size: 0.76rem; line-height: 1.5; color: var(--muted);
  }
  .proof {
    margin-top: 10px; padding: 8px 10px; border-radius: 9px; white-space: normal;
    background: rgba(96, 165, 250, 0.06); border: 1px solid rgba(96, 165, 250, 0.2);
    font-size: 0.82rem;
  }
  .proof summary { cursor: pointer; color: var(--blue); font-weight: 600; }
  .proof-item { margin-top: 9px; padding-top: 8px; border-top: 1px solid rgba(96, 165, 250, 0.16); }
  .proof-item strong { display: block; font-size: 0.82rem; color: var(--text); }
  .proof-item p { margin: 4px 0 4px; color: var(--muted); line-height: 1.55; }
  .proof-item a { color: var(--blue); font-size: 0.78rem; }
  form#form textarea {
    flex: 1; resize: none; height: 56px; padding: 12px 14px; border-radius: 12px;
    background: var(--panel); color: var(--text); border: 1px solid var(--border);
    font-family: inherit; font-size: 0.95rem;
  }
  button.send, button.reset {
    padding: 0 18px; border-radius: 12px; border: 1px solid var(--border);
    cursor: pointer; font-weight: 600; font-size: 0.9rem;
  }
  button.send { background: var(--accent); color: #052e16; border-color: var(--accent); }
  button.reset { background: var(--panel); color: var(--muted); }
</style>
</head>
<body>
<div class="app">
  <header>
    <div class="brand">
      <img class="brand-logo" src="/static/logo-2026-icon.svg" alt="LexDZ logo" />
      <div>
        <h1>Algeria Startup &amp; Data Law Assistant</h1>
        <p>Multi-Reference &amp; Arabic/Darija/French/English • Law 18-07/25-11, Decree 20-254/25-311, Law 18-05, Law 22-09, 22-18 &amp; 22-23</p>
      </div>
    </div>
    <div class="header-right">
      <a class="toggle-btn" href="/office" style="text-decoration:none">Open 3D Office</a>
      <button class="toggle-btn" id="toggleIngest" type="button">+ Add Arabic Data</button>
      <span class="badge" id="modeBadge">Ready</span>
    </div>
  </header>

  <div class="ingest-panel" id="ingestPanel">
    <strong>Add Arabic / Custom Legal Data (saved to <code>knowledge/custom/</code> &amp; indexed live)</strong>
    <div class="ingest-row">
      <input id="ingestTitle" placeholder="Title (e.g. مرسوم أو مادة قانونية جديدة)" />
      <input id="ingestLaws" placeholder="Laws (e.g. Law 25-11, LF 2026)" />
    </div>
    <textarea id="ingestText" rows="4" dir="auto" placeholder="Paste Arabic (or French/English) legal articles, notes, or JORA excerpts here..."></textarea>
    <div class="ingest-row">
      <button class="toggle-btn" id="ingestSubmit" type="button">Save &amp; Index into Agent</button>
      <span id="ingestStatus" style="font-size:0.82rem;color:var(--muted);align-self:center;"></span>
    </div>
  </div>

  <div class="samples">
    <button class="sample-btn" data-q="I'm a foreigner living in France launching an e-commerce delivery startup in Algeria: can I own 100%, get the Startup label and SAS, store customer phone numbers on AWS, and hire 5 employees?">Complex multi-reference (EN)</button>
    <button class="sample-btn" data-q="أنا مطور جزائري نريد إطلاق منصة تجارة إلكترونية وتوصيل، هل أستطيع التأسيس كشركة SAS مباشرة، استضافة بيانات الزبائن على AWS، وما التزاماتي أمام CNRC و ANPDP والضرائب؟">سؤال مركّب متعدد القوانين (AR)</button>
    <button class="sample-btn" data-q="Can I store my customers' phone numbers on AWS?">AWS &amp; ANPDP (18-07/25-11)</button>
    <button class="sample-btn" data-q="How do I get the startup label and what do I get?">Startup &amp; Scale-up labels</button>
    <button class="sample-btn" data-q="كيفاش نبدأ كـ مقاول ذاتي أو ستارتاب في الجزائر؟">مقاول ذاتي vs ستارتاب</button>
  </div>

  <div class="chat" id="chat">
    <div class="msg bot">Ask simple or complex multi-part questions combining Algerian startup creation, Startup/Scale-up labels, e-commerce (Law 18-05), foreign ownership (Law 22-18), taxes/social security, and personal data protection (Law 18-07 &amp; 25-11 / ANPDP).</div>
  </div>

  <form id="form">
    <textarea id="input" dir="auto" placeholder="Ask a complex question in Arabic, Darija, French, or English..."></textarea>
    <button class="reset" type="button" id="resetBtn">Reset</button>
    <button class="send" type="submit">Ask</button>
  </form>
  <p class="disclaimer">Informational only — not legal advice. The proof block shows the exact article text from the local corpus; always verify the current wording on <a href="https://www.joradp.dz/" target="_blank" rel="noopener noreferrer" style="color:inherit">JORADP</a> and the official portal before acting.</p>
</div>

<script>
const chat = document.getElementById('chat');
const input = document.getElementById('input');
const form = document.getElementById('form');
const modeBadge = document.getElementById('modeBadge');
const resetBtn = document.getElementById('resetBtn');
const toggleIngest = document.getElementById('toggleIngest');
const ingestPanel = document.getElementById('ingestPanel');
const ingestSubmit = document.getElementById('ingestSubmit');
const ingestStatus = document.getElementById('ingestStatus');

function isArabic(text) {
  return /[\u0600-\u06FF]/.test(text);
}

function appendFormatted(parent, text) {
  // Render **bold** labels and `inline code` with DOM nodes (never innerHTML).
  const parts = String(text).split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  parts.forEach(part => {
    if (!part) return;
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      const strong = document.createElement('strong');
      strong.textContent = part.slice(2, -2);
      parent.appendChild(strong);
    } else if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      const code = document.createElement('code');
      code.textContent = part.slice(1, -1);
      parent.appendChild(code);
    } else {
      parent.appendChild(document.createTextNode(part));
    }
  });
}

function addMsg(text, role, meta) {
  const div = document.createElement('div');
  div.className = 'msg ' + role;
  if (isArabic(text)) div.setAttribute('dir', 'rtl');
  if (role === 'bot') appendFormatted(div, text);
  else div.textContent = text;

  if (meta && meta.interactions && meta.interactions.length) {
    const inter = document.createElement('div');
    inter.className = 'interactions';
    inter.textContent = meta.interactions.join('\n');
    div.appendChild(inter);
  }

  if (meta && (meta.citations?.length || meta.portals?.length)) {
    const m = document.createElement('div');
    m.className = 'meta';
    (meta.citations || []).slice(0, 7).forEach(c => {
      const span = document.createElement('span');
      span.className = 'pill';
      span.textContent = c;
      m.appendChild(span);
    });
    (meta.portals || []).slice(0, 5).forEach(url => {
      const a = document.createElement('a');
      a.className = 'pill';
      a.href = url;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      a.textContent = url.replace(/^https?:\/\//, '').replace(/\/$/, '');
      m.appendChild(a);
    });
    div.appendChild(m);
  }

  if (meta && meta.article_evidence && meta.article_evidence.length) {
    const proof = document.createElement('details');
    proof.className = 'proof';
    const summary = document.createElement('summary');
    summary.textContent = 'Exact article text (' + meta.article_evidence.length + ')';
    proof.appendChild(summary);
    meta.article_evidence.forEach(a => {
      const item = document.createElement('div');
      item.className = 'proof-item';
      item.setAttribute('dir', 'auto');
      const head = document.createElement('strong');
      head.textContent = 'Law ' + (a.law_code || '') + ' — Article ' + (a.article || '');
      item.appendChild(head);
      if (a.title_en || a.title_ar) {
        const title = document.createElement('p');
        title.style.color = 'var(--text)';
        title.textContent = a.title_en || a.title_ar;
        item.appendChild(title);
      }
      const body = document.createElement('p');
      const text = isArabic(meta.answer || '') && a.body_ar ? a.body_ar : (a.body_en || a.body_ar || '');
      body.textContent = text.length > 900 ? text.slice(0, 900) + '…' : text;
      item.appendChild(body);
      if (a.portal) {
        const link = document.createElement('a');
        link.href = a.portal;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.textContent = 'Official portal ↗';
        item.appendChild(link);
      }
      proof.appendChild(item);
    });
    div.appendChild(proof);
  }
  chat.appendChild(div);
  chat.scrollTop = chat.scrollHeight;
}

async function sendQuestion(q) {
  if (!q.trim()) return;
  addMsg(q, 'user');
  input.value = '';
  modeBadge.textContent = 'Analyzing...';
  try {
    const res = await fetch('/api/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: q })
    });
    const data = await res.json();
    const complexTag = data.is_complex ? ' • multi-ref' : '';
    const proofCount = (data.article_evidence || []).length;
    const verTag = proofCount ? ' • ' + proofCount + ' exact article' + (proofCount > 1 ? 's' : '') : ' • context only';
    modeBadge.textContent = data.mode + ' • ' + data.language + complexTag + verTag;
    addMsg(data.answer, 'bot', data);
  } catch (err) {
    modeBadge.textContent = 'Error';
    addMsg('Request failed: ' + err, 'bot');
  }
}

toggleIngest.addEventListener('click', () => ingestPanel.classList.toggle('open'));

ingestSubmit.addEventListener('click', async () => {
  const title = document.getElementById('ingestTitle').value.trim();
  const laws = document.getElementById('ingestLaws').value.trim();
  const text = document.getElementById('ingestText').value.trim();
  if (!title || !text) {
    ingestStatus.textContent = 'Provide both a title and text.';
    return;
  }
  ingestStatus.textContent = 'Indexing...';
  try {
    const res = await fetch('/api/ingest', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title,
        laws: laws ? laws.split(',').map(s => s.trim()).filter(Boolean) : [],
        text
      })
    });
    const data = await res.json();
    if (res.ok) {
      ingestStatus.textContent = 'Indexed! Total chunks: ' + data.total_chunks;
      document.getElementById('ingestText').value = '';
    } else {
      ingestStatus.textContent = data.error || 'Failed to ingest.';
    }
  } catch (err) {
    ingestStatus.textContent = 'Error: ' + err;
  }
});

form.addEventListener('submit', e => { e.preventDefault(); sendQuestion(input.value); });
input.addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendQuestion(input.value); }
});
document.querySelectorAll('.sample-btn').forEach(btn => {
  btn.addEventListener('click', () => sendQuestion(btn.dataset.q));
});
resetBtn.addEventListener('click', async () => {
  await fetch('/api/reset', { method: 'POST' });
  chat.innerHTML = '<div class="msg bot">Conversation reset. Ask a new question!</div>';
  modeBadge.textContent = 'Ready';
});
</script>
</body>
</html>
"""


SESSION_COOKIE = "lexdz_sid"
SESSION_TTL_SECONDS = 2 * 3600
MAX_SESSIONS = 200
MAX_BODY_BYTES = 2_000_000


def create_server(agent: StartupLawAgent | None = None, settings: Settings | None = None) -> ThreadingHTTPServer:
    """Create the ThreadingHTTPServer without starting the forever loop (test-friendly)."""
    cfg = settings or Settings()
    shared_agent = agent or StartupLawAgent(cfg)
    ingest_lock = Lock()
    sessions_lock = Lock()
    # sid -> {"history": [...], "last": monotonic-ish timestamp, "lock": Lock}
    sessions: dict[str, dict] = {}

    class Handler(BaseHTTPRequestHandler):
        _new_session_cookie: str | None = None

        def _cookie_header(self) -> tuple[str, str]:
            return (
                "Set-Cookie",
                f"{SESSION_COOKIE}={self._new_session_cookie}; Path=/; HttpOnly; SameSite=Lax; "
                f"Max-Age={SESSION_TTL_SECONDS}",
            )

        def _resolve_session(self) -> tuple[str, dict]:
            """Return this browser's session, creating it (and a cookie) when needed."""
            sid = None
            for part in self.headers.get("Cookie", "").split(";"):
                key, _, val = part.strip().partition("=")
                if key == SESSION_COOKIE and val.strip():
                    sid = val.strip()
                    break
            now = time.time()
            with sessions_lock:
                for stale in [k for k, v in sessions.items() if now - v["last"] > SESSION_TTL_SECONDS]:
                    sessions.pop(stale, None)
                sess = sessions.get(sid) if sid else None
                if sess is None:
                    sid = secrets.token_urlsafe(24)
                    sess = {"history": [], "last": now, "lock": Lock()}
                    sessions[sid] = sess
                    self._new_session_cookie = sid
                    if len(sessions) > MAX_SESSIONS:
                        oldest = min(sessions, key=lambda k: sessions[k]["last"])
                        if oldest != sid:
                            sessions.pop(oldest, None)
                sess["last"] = now
            assert sid is not None
            return sid, sess

        def _send_html(self, body_text: str) -> None:
            body = body_text.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            if self._new_session_cookie:
                self.send_header(*self._cookie_header())
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, code: int, payload: dict) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            if self._new_session_cookie:
                self.send_header(*self._cookie_header())
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            self._new_session_cookie = None
            path = self.path.split("?", 1)[0]
            if path == "/" or path == "/index.html":
                self._resolve_session()
                self._send_html(HTML_PAGE)
                return
            if path in ("/office", "/office/"):
                self._resolve_session()
                self._send_html(OFFICE_PAGE)
                return
            if path == "/static/three.module.js":
                asset = BASE_DIR / "static" / "three.module.js"
                if asset.exists():
                    raw = asset.read_bytes()
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "text/javascript; charset=utf-8")
                    self.send_header("Content-Length", str(len(raw)))
                    self.send_header("Cache-Control", "public, max-age=31536000, immutable")
                    self.end_headers()
                    self.wfile.write(raw)
                else:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "3D engine asset not found"})
                return
            if path in ("/static/logo-2026-full.svg", "/static/logo-2026-icon.svg"):
                asset = BASE_DIR / "static" / path.rsplit("/", 1)[-1]
                if asset.exists():
                    raw = asset.read_bytes()
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "image/svg+xml")
                    self.send_header("Content-Length", str(len(raw)))
                    self.send_header("Cache-Control", "public, max-age=86400")
                    self.end_headers()
                    self.wfile.write(raw)
                else:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Logo asset not found"})
                return
            if path == "/api/health":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "ok",
                        "provider": shared_agent.settings.active_provider(),
                        "chunks": len(shared_agent.chunks),
                    },
                )
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

        def do_POST(self) -> None:
            self._new_session_cookie = None
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = 0
            if length > MAX_BODY_BYTES:
                self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "Request body is too large."})
                return
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                data = json.loads(raw.decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid JSON"})
                return

            if self.path == "/api/reset":
                _, sess = self._resolve_session()
                with sess["lock"]:
                    sess["history"].clear()
                self._send_json(HTTPStatus.OK, {"status": "reset"})
                return

            if self.path == "/api/ingest":
                title = str(data.get("title", "")).strip()
                text = str(data.get("text", "")).strip()
                laws = [str(x).strip() for x in data.get("laws", []) if str(x).strip()]
                if not title or not text:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Both 'title' and 'text' are required."})
                    return
                # Ingested texts are part of the shared knowledge base (visible to every session).
                with ingest_lock:
                    saved, total = shared_agent.ingest_custom_data(text=text, title=title, legal_texts=laws)
                self._send_json(
                    HTTPStatus.OK,
                    {"status": "ingested", "file": saved.name, "total_chunks": total},
                )
                return

            if self.path == "/api/ask":
                _, sess = self._resolve_session()
                question = str(data.get("question", "")).strip()
                with sess["lock"]:
                    res = shared_agent.ask(question, history=sess["history"])
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "answer": res.answer,
                        "language": res.language,
                        "mode": res.mode,
                        "citations": list(res.citations),
                        "portals": list(res.portals),
                        "sub_queries": list(res.sub_queries),
                        "interactions": list(res.interactions),
                        "matched_articles": list(res.matched_articles),
                        "article_evidence": list(res.article_evidence),
                        "faithfulness_score": res.faithfulness_score,
                        "is_complex": res.is_complex,
                        "refused": res.refused,
                    },
                )
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

    return ThreadingHTTPServer((cfg.web_host, cfg.web_port), Handler)


def main() -> None:
    """Start the local web server."""
    cfg = Settings()
    server = create_server(settings=cfg)
    print(f"Serving Algeria Startup & Data Law Assistant at http://{cfg.web_host}:{cfg.web_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
