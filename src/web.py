"""Zero-dependency local Web Chat UI + Arabic Data Ingestion Drawer."""

from __future__ import annotations

import json
import math
import secrets
import time
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from .agent import AgentResponse, StartupLawAgent
from .config import BASE_DIR, Settings
from .office_ui import OFFICE_PAGE

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>LexDZ — Algeria Startup &amp; Data Law Assistant</title>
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
  .sr-only {
    position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px;
    overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0;
  }
  .skip-link {
    position: absolute; left: 12px; top: -60px; z-index: 20;
    background: var(--accent); color: #052e16; font-weight: 700; font-size: 0.85rem;
    padding: 8px 12px; border-radius: 9px; text-decoration: none; transition: top .15s;
  }
  .skip-link:focus { top: 12px; }
  :focus-visible { outline: 2px solid var(--blue); outline-offset: 2px; }
  .app {
    width: 100%; max-width: 980px; min-height: 100vh;
    display: flex; flex-direction: column; padding: 18px 16px;
  }
  header {
    display: flex; justify-content: space-between; align-items: center; gap: 12px;
    padding: 14px 18px; background: var(--panel); border: 1px solid var(--border);
    border-radius: 14px; margin-bottom: 12px; flex-wrap: wrap;
  }
  .brand { display: flex; align-items: center; gap: 11px; min-width: 0; }
  .brand-logo {
    width: 38px; height: 38px; flex: 0 0 38px; border-radius: 11px;
    box-shadow: 0 2px 10px rgba(0,0,0,.4);
  }
  header h1 { margin: 0; font-size: 1.1rem; }
  header p { margin: 4px 0 0; font-size: 0.84rem; color: var(--muted); }
  .header-right { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .badge {
    font-size: 0.78rem; padding: 5px 10px; border-radius: 999px;
    background: var(--accent-soft); color: var(--accent); border: 1px solid rgba(34,197,94,0.35);
    white-space: nowrap;
  }
  .beta-badge {
    font-size: 0.76rem; font-weight: 600; padding: 5px 10px; border-radius: 999px;
    background: rgba(251, 191, 36, 0.1); color: var(--amber);
    border: 1px solid rgba(251, 191, 36, 0.35); white-space: nowrap;
  }
  .toggle-btn {
    background: var(--panel-2); color: var(--text); border: 1px solid var(--border);
    padding: 6px 11px; border-radius: 9px; font-size: 0.8rem; cursor: pointer;
    text-decoration: none; transition: border-color .15s, background .15s;
  }
  .toggle-btn:hover { border-color: var(--accent); }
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
    white-space: pre-wrap; font-size: 0.93rem; overflow-wrap: anywhere;
  }
  .msg.user { align-self: flex-end; background: #1e3a5f; border: 1px solid #2b4c7e; }
  .msg.bot { align-self: flex-start; background: var(--panel-2); border: 1px solid var(--border); }
  .msg[dir="rtl"] { text-align: right; }
  .msg.draft { opacity: .9; }
  .msg.draft .msg-body::after {
    content: '▌'; margin-left: 2px; color: var(--blue);
    animation: cursorBlink 1s steps(2, start) infinite;
  }
  @keyframes cursorBlink { to { visibility: hidden; } }
  .msg strong { color: var(--text); }
  .msg code {
    font-size: 0.86em; background: rgba(96, 165, 250, 0.12);
    padding: 1px 5px; border-radius: 5px;
  }
  .fallback-note {
    margin-top: 8px; padding: 8px 10px; border-radius: 8px;
    background: rgba(251, 191, 36, 0.1); border: 1px solid rgba(251, 191, 36, 0.35);
    color: var(--amber); font-size: 0.8rem; line-height: 1.5;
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
  .disclaimer a { color: inherit; }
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
  .feedback { margin-top: 8px; display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .feedback-btn {
    background: transparent; color: var(--muted); border: 1px solid var(--border);
    padding: 4px 9px; border-radius: 8px; font-size: 0.76rem; cursor: pointer; font-family: inherit;
  }
  .feedback-btn:hover:not(:disabled) { border-color: var(--amber); color: var(--amber); }
  .feedback-btn:disabled { opacity: .55; cursor: default; }
  .feedback-note { font-size: 0.76rem; color: var(--accent); }
  .feedback-note.error { color: var(--amber); }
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
  button:disabled { opacity: .55; cursor: not-allowed; }
  @media (max-width: 640px) {
    .app { padding: 10px 8px; }
    header { padding: 12px; }
    .msg { max-width: 96%; }
    form#form { flex-wrap: wrap; }
    form#form textarea { flex: 1 1 100%; height: 48px; }
    button.send, button.reset { padding: 10px 14px; }
  }
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      animation-duration: 0.001ms !important; animation-iteration-count: 1 !important;
      transition-duration: 0.001ms !important; scroll-behavior: auto !important;
    }
  }
</style>
</head>
<body>
<a class="skip-link" href="#input">Skip to question</a>
<div class="app">
  <header>
    <div class="brand">
      <img class="brand-logo" src="/static/logo-2026-icon.svg" alt="LexDZ logo" width="38" height="38" />
      <div>
        <h1>LexDZ — Algeria Startup &amp; Data Law Assistant</h1>
        <p>Multi-Reference &amp; Arabic/Darija/French/English • Law 18-07/25-11, Decree 20-254/25-311, Law 18-05, Law 22-09, 22-18 &amp; 22-23</p>
      </div>
    </div>
    <div class="header-right">
      <a class="toggle-btn" href="/office">Open 3D Office</a>
      <button class="toggle-btn" id="toggleIngest" type="button" aria-expanded="false" aria-controls="ingestPanel">+ Add Arabic Data</button>
      <span class="beta-badge" id="betaBadge" lang="en">Beta - not legal advice</span>
      <span class="badge" id="modeBadge" role="status" aria-live="polite">Ready</span>
    </div>
  </header>

  <div class="ingest-panel" id="ingestPanel">
    <strong>Add Arabic / Custom Legal Data (saved to <code>knowledge/custom/</code> &amp; indexed live)</strong>
    <div class="ingest-row">
      <input id="ingestTitle" placeholder="Title (e.g. مرسوم أو مادة قانونية جديدة)" aria-label="Document title" />
      <input id="ingestLaws" placeholder="Laws (e.g. Law 25-11, LF 2026)" aria-label="Law references, comma separated" />
    </div>
    <textarea id="ingestText" rows="4" dir="auto" placeholder="Paste Arabic (or French/English) legal articles, notes, or JORA excerpts here..." aria-label="Legal text to index"></textarea>
    <div class="ingest-row">
      <input id="ingestToken" type="password" autocomplete="off" placeholder="Admin token (matches LEXDZ_ADMIN_TOKEN on the server)" aria-label="Admin token" />
    </div>
    <div class="ingest-row">
      <button class="toggle-btn" id="ingestSubmit" type="button">Save &amp; Index into Agent</button>
      <span id="ingestStatus" role="status" aria-live="polite" style="font-size:0.82rem;color:var(--muted);align-self:center;"></span>
    </div>
  </div>

  <div class="samples">
    <button class="sample-btn" type="button" data-q="I'm a foreigner living in France launching an e-commerce delivery startup in Algeria: can I own 100%, get the Startup label and SAS, store customer phone numbers on AWS, and hire 5 employees?">Complex multi-reference (EN)</button>
    <button class="sample-btn" type="button" data-q="أنا مطور جزائري نريد إطلاق منصة تجارة إلكترونية وتوصيل، هل أستطيع التأسيس كشركة SAS مباشرة، استضافة بيانات الزبائن على AWS، وما التزاماتي أمام CNRC و ANPDP والضرائب؟">سؤال مركّب متعدد القوانين (AR)</button>
    <button class="sample-btn" type="button" data-q="Can I store my customers' phone numbers on AWS?">AWS &amp; ANPDP (18-07/25-11)</button>
    <button class="sample-btn" type="button" data-q="How do I get the startup label and what do I get?">Startup &amp; Scale-up labels</button>
    <button class="sample-btn" type="button" data-q="كيفاش نبدأ كـ مقاول ذاتي أو ستارتاب في الجزائر؟">مقاول ذاتي vs ستارتاب</button>
  </div>

  <div class="chat" id="chat" role="log" aria-label="Conversation">
    <div class="msg bot"><div class="msg-body">Ask simple or complex multi-part questions combining Algerian startup creation, Startup/Scale-up labels, e-commerce (Law 18-05), foreign ownership (Law 22-18), taxes/social security, and personal data protection (Law 18-07 &amp; 25-11 / ANPDP).</div></div>
  </div>

  <form id="form">
    <textarea id="input" dir="auto" placeholder="Ask a complex question in Arabic, Darija, French, or English..." aria-label="Your legal question"></textarea>
    <button class="reset" type="button" id="resetBtn">Reset</button>
    <button class="send" type="submit" id="sendBtn">Ask</button>
  </form>
  <p class="disclaimer">Informational only — not legal advice. The proof block shows <strong>Article summaries</strong> from the local corpus, not certified verbatim JORADP wording; always verify the current official text on <a href="https://www.joradp.dz/" target="_blank" rel="noopener noreferrer">JORADP</a> and the official portal before acting.</p>
  <div id="srStatus" class="sr-only" aria-live="polite"></div>
</div>

<script>
const chat = document.getElementById('chat');
const input = document.getElementById('input');
const form = document.getElementById('form');
const modeBadge = document.getElementById('modeBadge');
const resetBtn = document.getElementById('resetBtn');
const sendBtn = document.getElementById('sendBtn');
const toggleIngest = document.getElementById('toggleIngest');
const ingestPanel = document.getElementById('ingestPanel');
const ingestSubmit = document.getElementById('ingestSubmit');
const ingestStatus = document.getElementById('ingestStatus');
const srStatus = document.getElementById('srStatus');
const betaBadge = document.getElementById('betaBadge');
let busy = false;

const FALLBACK_NOTES = {
  en: 'Live AI is temporarily unavailable — showing the grounded offline answer from the local legal corpus.',
  fr: "L'IA en direct est temporairement indisponible — réponse hors ligne vérifiée à partir du corpus juridique local.",
  ar: 'الذكاء الاصطناعي المباشر غير متاح مؤقتاً — هذه إجابة محلية موثّقة من النصوص القانونية المحلية.',
  'ary-dz': 'الذكاء الاصطناعي المباشر ما راهوش متاح دوكا — هادي إجابة محلية موثّقة من النصوص القانونية.'
};

const BETA_LABELS = {
  en: 'Beta - not legal advice',
  fr: 'Bêta - pas un avis juridique',
  ar: 'نسخة تجريبية - ليست استشارة قانونية',
  'ary-dz': 'نسخة تجريبية - ماشي استشارة قانونية'
};

const FEEDBACK_LABELS = {
  en: {
    button: 'Mark as wrong',
    stored: 'Thanks — reported. Your question and this answer were stored locally. No name or contact details were collected.',
    error: 'Could not store the report. Please try again.'
  },
  fr: {
    button: 'Signaler une erreur',
    stored: 'Merci — signalé. Votre question et cette réponse ont été enregistrées localement. Aucun nom ni coordonnées n’ont été collectés.',
    error: 'Impossible d’enregistrer le signalement. Veuillez réessayer.'
  },
  ar: {
    button: 'الإبلاغ عن إجابة خاطئة',
    stored: 'شكراً — تم التبليغ. تم تخزين سؤالك وهذه الإجابة محلياً. لم تُجمع أي أسماء أو بيانات اتصال.',
    error: 'تعذّر تخزين التبليغ. حاول مرة أخرى.'
  },
  'ary-dz': {
    button: 'بلّغ على جواب غالط',
    stored: 'شكراً — تم التبليغ. سؤالك وهذا الجواب تخزّنو محلياً. ما تجمعو حتى أسماء ولا معلومات اتصال.',
    error: 'ما قدرناش نخزّنو التبليغ. عاود جرّب.'
  }
};

function languageKey(lang) {
  return Object.prototype.hasOwnProperty.call(BETA_LABELS, lang) ? lang : 'en';
}

function setBetaLanguage(lang) {
  const key = languageKey(lang);
  betaBadge.textContent = BETA_LABELS[key];
  betaBadge.lang = key === 'ary-dz' ? 'ar-DZ' : (key === 'ar' ? 'ar' : key);
  if (key === 'ar' || key === 'ary-dz') betaBadge.setAttribute('dir', 'rtl');
  else betaBadge.removeAttribute('dir');
}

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

function addMsg(text, role, meta, opts) {
  opts = opts || {};
  const div = document.createElement('div');
  div.className = 'msg ' + role + (opts.draft ? ' draft' : '');
  const rtl = role === 'bot'
    ? Boolean((meta && (meta.language === 'ar' || meta.language === 'ary-dz')) || isArabic(text))
    : isArabic(text);
  if (rtl) {
    div.setAttribute('dir', 'rtl');
    div.setAttribute('lang', 'ar');
  }

  if (role === 'bot') {
    const body = document.createElement('div');
    body.className = 'msg-body';
    if (opts.draft) {
      body.textContent = text || '…';
      div.setAttribute('aria-busy', 'true');
    } else {
      appendFormatted(body, text);
    }
    div.appendChild(body);
  } else {
    div.textContent = text;
  }

  if (role === 'bot' && meta && meta.fallback_reason) {
    const note = document.createElement('div');
    note.className = 'fallback-note';
    note.setAttribute('role', 'note');
    note.dataset.fallback = meta.fallback_reason;
    note.textContent = FALLBACK_NOTES[meta.language] || FALLBACK_NOTES.en;
    div.appendChild(note);
  }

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

  if (role === 'bot' && meta && meta.article_evidence && meta.article_evidence.length) {
    const ar = meta.language === 'ar' || meta.language === 'ary-dz';
    const proof = document.createElement('details');
    proof.className = 'proof';
    if (ar) proof.setAttribute('dir', 'rtl');
    const summary = document.createElement('summary');
    summary.textContent = (ar ? 'ملخص المادة (' : 'Article summary (') + meta.article_evidence.length + ')';
    proof.appendChild(summary);
    meta.article_evidence.forEach(a => {
      const item = document.createElement('div');
      item.className = 'proof-item';
      item.setAttribute('dir', 'auto');
      const head = document.createElement('strong');
      head.textContent = ar
        ? 'القانون ' + (a.law_code || '') + ' — المادة ' + (a.article || '')
        : 'Law ' + (a.law_code || '') + ' — Article ' + (a.article || '');
      item.appendChild(head);
      const titleText = ar ? (a.title_ar || a.title_en || '') : (a.title_en || a.title_ar || '');
      if (titleText) {
        const title = document.createElement('p');
        title.style.color = 'var(--text)';
        title.textContent = titleText;
        item.appendChild(title);
      }
      const body = document.createElement('p');
      const text = ar ? (a.body_ar || a.body_en || '') : (a.body_en || a.body_ar || '');
      body.textContent = text.length > 900 ? text.slice(0, 900) + '…' : text;
      item.appendChild(body);
      if (a.portal) {
        const link = document.createElement('a');
        link.href = a.portal;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.textContent = ar ? 'الموقع الرسمي ↗' : 'Official portal ↗';
        item.appendChild(link);
      }
      proof.appendChild(item);
    });
    div.appendChild(proof);
  }

  if (role === 'bot' && !opts.draft && meta && opts.question) {
    const fbText = FEEDBACK_LABELS[languageKey(meta.language)];
    const fb = document.createElement('div');
    fb.className = 'feedback';
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'feedback-btn';
    btn.textContent = fbText.button;
    btn.addEventListener('click', async () => {
      btn.disabled = true;
      try {
        const res = await fetch('/api/feedback', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question: opts.question, answer: text })
        });
        const payload = await res.json();
        if (!res.ok) throw new Error((payload && payload.error) || ('HTTP ' + res.status));
        const note = document.createElement('span');
        note.className = 'feedback-note';
        note.setAttribute('role', 'status');
        note.textContent = fbText.stored;
        btn.replaceWith(note);
      } catch (err) {
        btn.disabled = false;
        let errNote = fb.querySelector('.feedback-note');
        if (!errNote) {
          errNote = document.createElement('span');
          errNote.className = 'feedback-note error';
          errNote.setAttribute('role', 'status');
          fb.appendChild(errNote);
        }
        errNote.textContent = fbText.error;
      }
    });
    fb.appendChild(btn);
    div.appendChild(fb);
  }

  chat.appendChild(div);
  chat.scrollTop = chat.scrollHeight;
  return div;
}

async function streamQuestion(q, onDelta, onStage) {
  const res = await fetch('/api/ask/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Accept': 'text/event-stream' },
    body: JSON.stringify({ question: q })
  });
  const ctype = res.headers.get('Content-Type') || '';
  if (!res.ok || !res.body || ctype.indexOf('text/event-stream') === -1) {
    let msg = 'Streaming unavailable';
    try { const j = await res.json(); if (j && j.error) msg = j.error; } catch (e) {}
    const err = new Error(msg);
    err.status = res.status;
    throw err;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let donePayload = null;
  let streamError = null;
  const handle = (block) => {
    let event = 'message';
    const dataLines = [];
    block.split(/\r?\n/).forEach(line => {
      if (line.indexOf('event:') === 0) event = line.slice(6).trim();
      else if (line.indexOf('data:') === 0) dataLines.push(line.slice(5).trim());
    });
    if (!dataLines.length) return;
    let payload = {};
    try { payload = JSON.parse(dataLines.join('\n')); } catch (e) { return; }
    if (event === 'delta') onDelta(payload.text || '');
    else if (event === 'status') { if (onStage) onStage(payload.stage || ''); }
    else if (event === 'done') donePayload = payload;
    else if (event === 'error') streamError = new Error(payload.error || 'The request failed.');
  };
  while (!streamError) {
    const chunk = await reader.read();
    if (chunk.done) break;
    buffer += decoder.decode(chunk.value, { stream: true });
    let idx;
    while ((idx = buffer.indexOf('\n\n')) !== -1) {
      const block = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);
      if (block.trim()) handle(block);
    }
  }
  if (buffer.trim() && !streamError) handle(buffer);
  if (streamError) throw streamError;
  if (!donePayload) throw new Error('The stream ended before a final answer arrived.');
  return donePayload;
}

async function sendQuestion(q) {
  q = (q || '').trim();
  if (!q || busy) return;
  busy = true;
  sendBtn.disabled = true;
  addMsg(q, 'user');
  input.value = '';
  modeBadge.textContent = 'Analyzing...';
  const draft = addMsg('…', 'bot', null, { draft: true });
  const bodyEl = draft.querySelector('.msg-body');
  let streamed = '';
  const onDelta = (text) => {
    if (!text) return;
    streamed += text;
    if (isArabic(streamed)) {
      draft.setAttribute('dir', 'rtl');
      draft.setAttribute('lang', 'ar');
    }
    bodyEl.textContent = streamed;
    chat.scrollTop = chat.scrollHeight;
  };
  let data = null;
  try {
    data = await streamQuestion(q, onDelta, stage => {
      if (stage === 'streaming') modeBadge.textContent = 'Streaming...';
    });
  } catch (streamErr) {
    if (streamErr && streamErr.status === 429) {
      draft.remove();
      modeBadge.textContent = 'Rate limited';
      addMsg(streamErr.message || 'Too many requests. Please wait a moment.', 'bot');
      srStatus.textContent = 'Rate limited. Please wait a moment.';
      busy = false;
      sendBtn.disabled = false;
      input.focus();
      return;
    }
    // Plain JSON fallback when SSE is not available.
    try {
      const res = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: q })
      });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || ('HTTP ' + res.status));
      data = payload;
    } catch (err) {
      draft.remove();
      modeBadge.textContent = 'Error';
      const message = 'Request failed: ' + (err.message || err);
      addMsg(message, 'bot');
      srStatus.textContent = message;
      busy = false;
      sendBtn.disabled = false;
      input.focus();
      return;
    }
  }
  draft.remove();
  setBetaLanguage(data.language);
  addMsg(data.answer, 'bot', data, { question: q });
  const complexTag = data.is_complex ? ' • multi-ref' : '';
  const proofCount = (data.article_evidence || []).length;
  const verTag = proofCount ? ' • ' + proofCount + (proofCount > 1 ? ' article summaries' : ' article summary') : ' • context only';
  let badge = data.mode + ' • ' + data.language + complexTag + verTag;
  if (data.cached) badge += ' • cached';
  if (data.fallback_reason) badge += ' • offline fallback';
  modeBadge.textContent = badge;
  srStatus.textContent = 'Answer ready. ' + badge;
  busy = false;
  sendBtn.disabled = false;
  input.focus();
}

toggleIngest.addEventListener('click', () => {
  const open = ingestPanel.classList.toggle('open');
  toggleIngest.setAttribute('aria-expanded', open ? 'true' : 'false');
});

ingestSubmit.addEventListener('click', async () => {
  const title = document.getElementById('ingestTitle').value.trim();
  const laws = document.getElementById('ingestLaws').value.trim();
  const text = document.getElementById('ingestText').value.trim();
  const token = document.getElementById('ingestToken').value.trim();
  if (!title || !text) {
    ingestStatus.textContent = 'Provide both a title and text.';
    return;
  }
  ingestStatus.textContent = 'Indexing...';
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers['X-Admin-Token'] = token;
  try {
    const res = await fetch('/api/ingest', {
      method: 'POST',
      headers,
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
  try { await fetch('/api/reset', { method: 'POST' }); } catch (e) {}
  chat.innerHTML = '<div class="msg bot"><div class="msg-body">Conversation reset. Ask a new question!</div></div>';
  setBetaLanguage('en');
  modeBadge.textContent = 'Ready';
  srStatus.textContent = 'Conversation reset.';
  input.focus();
});
</script>
</body>
</html>
"""


SESSION_COOKIE = "lexdz_sid"
SESSION_TTL_SECONDS = 2 * 3600
MAX_SESSIONS = 200
MAX_BODY_BYTES = 2_000_000
MAX_QUESTION_CHARS = 4000
MAX_TITLE_CHARS = 200
MAX_INGEST_CHARS = 200_000
MAX_INGEST_LAWS = 20
MAX_FEEDBACK_ANSWER_CHARS = 20_000
DEFAULT_FEEDBACK_PATH = BASE_DIR / "data" / "feedback.jsonl"
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost", "::ffff:127.0.0.1"}

SECURITY_HEADERS = (
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "no-referrer"),
    ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
    (
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self' 'unsafe-inline'; connect-src 'self'; font-src 'self' data:; "
        "media-src 'self' data: blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
    ),
)


def _is_loopback(host: str) -> bool:
    return host in LOOPBACK_HOSTS or host.startswith("127.")


def _ingest_allowed(admin_token: str, provided_token: str, client_ip: str) -> tuple[bool, int, str]:
    """Ingest always requires a matching X-Admin-Token; loopback is never trusted.

    ``client_ip`` is accepted for call-site compatibility and audit logging only.
    """
    if not admin_token:
        return (
            False,
            HTTPStatus.UNAUTHORIZED,
            "Ingestion is disabled until LEXDZ_ADMIN_TOKEN is set; a valid X-Admin-Token header is required.",
        )
    if not provided_token or not secrets.compare_digest(provided_token, admin_token):
        return False, HTTPStatus.UNAUTHORIZED, "A valid X-Admin-Token header is required to ingest data."
    return True, HTTPStatus.OK, ""


def _response_payload(res: AgentResponse) -> dict:
    return {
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
        "fallback_reason": res.fallback_reason,
        "cached": res.cached,
    }


def create_server(
    agent: StartupLawAgent | None = None,
    settings: Settings | None = None,
    feedback_path: Path | None = None,
) -> ThreadingHTTPServer:
    """Create the ThreadingHTTPServer without starting the forever loop (test-friendly)."""
    cfg = settings or Settings()
    shared_agent = agent or StartupLawAgent(cfg)
    feedback_file = Path(feedback_path) if feedback_path is not None else DEFAULT_FEEDBACK_PATH
    ingest_lock = Lock()
    feedback_lock = Lock()
    sessions_lock = Lock()
    rate_lock = Lock()
    # sid -> {"history": [...], "last": monotonic-ish timestamp, "lock": Lock}
    sessions: dict[str, dict] = {}
    # Per-IP sliding-window timestamps, one bucket per protected endpoint.
    ask_hits: dict[str, list[float]] = {}
    ingest_hits: dict[str, list[float]] = {}
    feedback_hits: dict[str, list[float]] = {}
    admin_token = (cfg.admin_token or "").strip()

    def _allow(bucket: dict[str, list[float]], ip: str, limit: int, window: float = 60.0) -> tuple[bool, int]:
        if limit <= 0:
            return True, 0
        now = time.monotonic()
        cutoff = now - window
        with rate_lock:
            hits = [t for t in bucket.get(ip, []) if t > cutoff]
            if len(hits) >= limit:
                retry_after = max(1, math.ceil(window - (now - hits[0])))
                bucket[ip] = hits
                return False, retry_after
            hits.append(now)
            bucket[ip] = hits
            if len(bucket) > 2048:
                for stale_ip in [k for k, v in bucket.items() if not v or v[-1] <= cutoff]:
                    bucket.pop(stale_ip, None)
        return True, 0

    class Handler(BaseHTTPRequestHandler):
        _new_session_cookie: str | None = None

        def _cookie_header(self) -> tuple[str, str]:
            return (
                "Set-Cookie",
                f"{SESSION_COOKIE}={self._new_session_cookie}; Path=/; HttpOnly; SameSite=Lax; "
                f"Max-Age={SESSION_TTL_SECONDS}",
            )

        def _send_security_headers(self) -> None:
            for key, value in SECURITY_HEADERS:
                self.send_header(key, value)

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
            self.send_header("Cache-Control", "no-store")
            self._send_security_headers()
            if self._new_session_cookie:
                self.send_header(*self._cookie_header())
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, code: int, payload: dict, extra_headers: dict[str, str] | None = None) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self._send_security_headers()
            for key, value in (extra_headers or {}).items():
                self.send_header(key, value)
            if self._new_session_cookie:
                self.send_header(*self._cookie_header())
            self.end_headers()
            self.wfile.write(raw)

        def _send_static(self, raw: bytes, content_type: str, cache_control: str) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", cache_control)
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(raw)

        def _send_rate_limited(self, retry_after: int) -> None:
            self._send_json(
                HTTPStatus.TOO_MANY_REQUESTS,
                {
                    "error": "Too many requests. Please slow down and try again shortly.",
                    "retry_after": retry_after,
                },
                extra_headers={"Retry-After": str(retry_after)},
            )

        def _read_question(self, data: dict) -> tuple[str | None, str]:
            raw_q = data.get("question", "")
            if not isinstance(raw_q, str):
                return None, "Question must be a string."
            question = raw_q.strip()
            if not question:
                return None, "Please enter a question."
            if len(question) > MAX_QUESTION_CHARS:
                return None, f"Question is too long (maximum {MAX_QUESTION_CHARS} characters)."
            return question, ""

        def _ingest_allowed(self) -> tuple[bool, int, str]:
            return _ingest_allowed(admin_token, self.headers.get("X-Admin-Token", ""), self.client_address[0])

        def do_GET(self) -> None:
            self._new_session_cookie = None
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html", "/office", "/office/"):
                self._resolve_session()
                self._send_html(OFFICE_PAGE)
                return
            if path in ("/chat", "/chat/"):
                self._resolve_session()
                self._send_html(HTML_PAGE)
                return
            if path == "/static/three.module.js":
                asset = BASE_DIR / "static" / "three.module.js"
                if asset.exists():
                    self._send_static(
                        asset.read_bytes(),
                        "text/javascript; charset=utf-8",
                        "public, max-age=31536000, immutable",
                    )
                else:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "3D engine asset not found"})
                return
            if path in ("/static/logo-2026-full.svg", "/static/logo-2026-icon.svg"):
                asset = BASE_DIR / "static" / path.rsplit("/", 1)[-1]
                if asset.exists():
                    self._send_static(asset.read_bytes(), "image/svg+xml", "public, max-age=86400")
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
                        "admin_token_required": True,
                        "ingest_token_configured": bool(admin_token),
                        "rate_limit_ask_per_minute": cfg.rate_limit_ask_per_minute,
                        "rate_limit_ingest_per_minute": cfg.rate_limit_ingest_per_minute,
                        "answer_cache_ttl_seconds": cfg.answer_cache_ttl_seconds,
                    },
                )
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

        def _stream_ask(self, question: str) -> None:
            _, sess = self._resolve_session()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache, no-transform")
            self.send_header("Connection", "close")
            self.send_header("X-Accel-Buffering", "no")
            self._send_security_headers()
            if self._new_session_cookie:
                self.send_header(*self._cookie_header())
            self.end_headers()
            self.close_connection = True
            client_open = True

            def _send_event(event: str, payload: dict) -> None:
                nonlocal client_open
                if not client_open:
                    return
                try:
                    block = f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode("utf-8")
                    self.wfile.write(block)
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    client_open = False

            _send_event("status", {"stage": "thinking"})
            first_delta = True

            def _on_delta(text: str) -> None:
                nonlocal first_delta
                if first_delta:
                    first_delta = False
                    _send_event("status", {"stage": "streaming"})
                _send_event("delta", {"text": text})

            try:
                with sess["lock"]:
                    res = shared_agent.ask(question, history=sess["history"], on_delta=_on_delta)
                _send_event("done", _response_payload(res))
            except Exception:  # noqa: BLE001 - never leave the stream hanging on an unexpected failure
                _send_event("error", {"error": "The request failed. Please try again."})

        def do_POST(self) -> None:
            self._new_session_cookie = None
            path = self.path.split("?", 1)[0]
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
            if not isinstance(data, dict):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "JSON body must be an object."})
                return
            client_ip = self.client_address[0]

            if path == "/api/reset":
                _, sess = self._resolve_session()
                with sess["lock"]:
                    sess["history"].clear()
                self._send_json(HTTPStatus.OK, {"status": "reset"})
                return

            if path == "/api/feedback":
                allowed, retry_after = _allow(feedback_hits, client_ip, cfg.rate_limit_ask_per_minute)
                if not allowed:
                    self._send_rate_limited(retry_after)
                    return
                raw_q = data.get("question", "")
                raw_a = data.get("answer", "")
                if not isinstance(raw_q, str) or not isinstance(raw_a, str):
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": "Both 'question' and 'answer' must be strings."},
                    )
                    return
                question = raw_q.strip()
                answer = raw_a.strip()
                if not question or not answer:
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": "Both 'question' and 'answer' are required."},
                    )
                    return
                if len(question) > MAX_QUESTION_CHARS:
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": f"Question is too long (maximum {MAX_QUESTION_CHARS} characters)."},
                    )
                    return
                if len(answer) > MAX_FEEDBACK_ANSWER_CHARS:
                    self._send_json(
                        HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                        {"error": "Answer is too long."},
                    )
                    return
                # Store only the timestamp plus the question and answer. Extra fields
                # (name, email, phone, ...) are deliberately ignored and never saved.
                record = {
                    "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
                    "question": question,
                    "answer": answer,
                }
                try:
                    with feedback_lock:
                        feedback_file.parent.mkdir(parents=True, exist_ok=True)
                        with feedback_file.open("a", encoding="utf-8") as fh:
                            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                except OSError:
                    self._send_json(
                        HTTPStatus.INTERNAL_SERVER_ERROR,
                        {"error": "Could not store the report locally."},
                    )
                    return
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "stored",
                        "stored": True,
                        "message": (
                            "Thanks — your report was stored locally. Only the question and answer "
                            "were saved; no name or contact details were collected."
                        ),
                    },
                )
                return

            if path == "/api/ingest":
                allowed, retry_after = _allow(ingest_hits, client_ip, cfg.rate_limit_ingest_per_minute)
                if not allowed:
                    self._send_rate_limited(retry_after)
                    return
                ok, code, message = self._ingest_allowed()
                if not ok:
                    self._send_json(code, {"error": message})
                    return
                title = str(data.get("title", "")).strip()
                text = str(data.get("text", "")).strip()
                laws_raw = data.get("laws", [])
                if not isinstance(laws_raw, list):
                    laws_raw = []
                laws = [str(x).strip() for x in laws_raw if str(x).strip()][:MAX_INGEST_LAWS]
                if not title or not text:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Both 'title' and 'text' are required."})
                    return
                if len(title) > MAX_TITLE_CHARS:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Title is too long."})
                    return
                if len(text) > MAX_INGEST_CHARS:
                    self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "Text is too long."})
                    return
                # Ingested texts are part of the shared knowledge base (visible to every session).
                with ingest_lock:
                    saved, total = shared_agent.ingest_custom_data(text=text, title=title, legal_texts=laws)
                self._send_json(
                    HTTPStatus.OK,
                    {"status": "ingested", "file": saved.name, "total_chunks": total},
                )
                return

            if path == "/api/ask":
                allowed, retry_after = _allow(ask_hits, client_ip, cfg.rate_limit_ask_per_minute)
                if not allowed:
                    self._send_rate_limited(retry_after)
                    return
                question, error = self._read_question(data)
                if question is None:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": error})
                    return
                _, sess = self._resolve_session()
                with sess["lock"]:
                    res = shared_agent.ask(question, history=sess["history"])
                self._send_json(HTTPStatus.OK, _response_payload(res))
                return

            if path == "/api/ask/stream":
                allowed, retry_after = _allow(ask_hits, client_ip, cfg.rate_limit_ask_per_minute)
                if not allowed:
                    self._send_rate_limited(retry_after)
                    return
                question, error = self._read_question(data)
                if question is None:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": error})
                    return
                self._stream_ask(question)
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

    return ThreadingHTTPServer((cfg.web_host, cfg.web_port), Handler)


def main() -> None:
    """Start the local web server."""
    cfg = Settings()
    server = create_server(settings=cfg)
    print(f"Serving LexDZ — Algeria Startup & Data Law Assistant at http://{cfg.web_host}:{cfg.web_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
