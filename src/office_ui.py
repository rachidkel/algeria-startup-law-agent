"""3D Office UI (Three.js) for the Algeria Startup & Data Law Assistant.

The page is a self-contained low-poly isometric office with a reactive agent.
It talks to the same /api/ask endpoint as the text chat.
"""

OFFICE_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>LexDZ — 3D Office — Algeria Startup &amp; Data Law Assistant</title>
<link rel="icon" type="image/svg+xml" href="/static/logo-2026-icon.svg" />
<style>
  :root {
    --bg: #ece3d2;
    --paper: rgba(255,250,241,0.94);
    --paper-solid: #fffaf1;
    --paper-2: #f6eddb;
    --ink: #22303a;
    --ink-soft: #55636f;
    --ink-mute: #8a8274;
    --line: rgba(34,48,58,0.12);
    --line-soft: rgba(34,48,58,0.07);
    --teal: #0f766e;
    --teal-deep: #115e59;
    --green: #15803d;
    --amber: #b45309;
    --danger: #b91c1c;
    --violet: #6d28d9;
    --blue: #1d4ed8;
    --radius: 18px;
    --shadow: 0 18px 46px rgba(74,55,32,0.16);
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; height: 100%; overflow: hidden; background: var(--bg); }
  body {
    font-family: "Inter", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    color: var(--ink); -webkit-font-smoothing: antialiased;
  }
  :focus-visible { outline: 2px solid var(--teal); outline-offset: 2px; }
  #input:focus-visible { outline: none; }
  .skip-link {
    position: fixed; left: 12px; top: -64px; z-index: 30;
    background: var(--teal); color: #fff; font-weight: 700; font-size: .78rem;
    padding: 8px 12px; border-radius: 10px; text-decoration: none; transition: top .15s ease;
  }
  .skip-link:focus { top: 12px; }
  #scene { position: fixed; inset: 0; width: 100%; height: 100%; display: block; }
  /* soft vignette to seat the scene into the page */
  body::after {
    content: ""; position: fixed; inset: 0; pointer-events: none; z-index: 1;
    background: radial-gradient(130% 100% at 50% 42%, rgba(255,255,255,0) 60%, rgba(176,156,124,.16) 100%);
  }

  .glass {
    background: linear-gradient(180deg, rgba(255,251,245,.96), rgba(249,241,226,.94));
    border: 1px solid rgba(34,48,58,.12);
    border-radius: var(--radius);
    backdrop-filter: blur(14px) saturate(1.05);
    -webkit-backdrop-filter: blur(14px) saturate(1.05);
    box-shadow: var(--shadow), inset 0 1px 0 rgba(255,255,255,.9);
  }

  /* ---------- HUD ---------- */
  #hud { position: fixed; top: 16px; left: 16px; padding: 13px 15px; max-width: 392px; z-index: 5; }
  .brand { display: flex; gap: 11px; align-items: center; }
  .brand-mark {
    width: 38px; height: 38px; flex: 0 0 38px; display: block;
    border-radius: 11px; object-fit: contain;
    box-shadow: 0 2px 10px rgba(11,46,34,.3);
  }
  #hud h1 {
    margin: 0; font-family: "Iowan Old Style", "Palatino Linotype", Georgia, serif;
    font-size: 1.06rem; line-height: 1.2; letter-spacing: .1px; color: var(--ink);
  }
  .brand-sub { margin: 3px 0 0; font-size: .64rem; color: var(--ink-mute); letter-spacing: .1em; text-transform: uppercase; }
  .hud-help { margin: 8px 0 0; font-size: .74rem; color: var(--ink-soft); line-height: 1.5; }
  .hud-row { display: flex; gap: 7px; align-items: center; margin-top: 12px; flex-wrap: wrap; }
  .badge {
    display: inline-flex; align-items: center; gap: 6px;
    font-size: .7rem; font-weight: 600; padding: 5px 11px; border-radius: 999px;
    background: rgba(15,118,110,.1); color: var(--teal); border: 1px solid rgba(15,118,110,.28);
  }
  .badge::before { content: ""; width: 6px; height: 6px; border-radius: 50%; background: currentColor; }
  .badge.thinking { background: rgba(180,83,9,.1); color: var(--amber); border-color: rgba(180,83,9,.3); }
  .badge.refused { background: rgba(185,28,28,.09); color: var(--danger); border-color: rgba(185,28,28,.3); }
  .beta-badge {
    display: inline-flex; align-items: center; white-space: nowrap;
    font-size: .67rem; font-weight: 700; padding: 5px 11px; border-radius: 999px;
    background: rgba(180,83,9,.08); color: var(--amber); border: 1px solid rgba(180,83,9,.28);
  }
  .prayer {
    display: inline-flex; align-items: center; gap: 5px; white-space: nowrap;
    font-size: .65rem; font-weight: 600; padding: 5px 10px; border-radius: 999px;
    background: rgba(120,53,15,.07); color: #8a5a2b; border: 1px solid rgba(120,53,15,.22);
  }
  .prayer b { font-weight: 700; color: #6d451f; }
  .prayer.live { background: rgba(15,118,110,.1); color: var(--teal); border-color: rgba(15,118,110,.32); }
  .prayer.live b { color: var(--teal-deep); }
  .ghost {
    color: var(--ink-soft); text-decoration: none; font-family: inherit; font-size: .74rem; font-weight: 500;
    padding: 6px 11px; border: 1px solid var(--line); border-radius: 10px;
    background: rgba(255,255,255,.55); cursor: pointer;
    transition: border-color .15s ease, color .15s ease, background .15s ease;
  }
  .ghost:hover { border-color: rgba(15,118,110,.45); color: var(--teal); background: rgba(15,118,110,.06); }

  #bubble {
    position: fixed; left: 0; top: 0; width: max-content; max-width: 340px; padding: 12px 15px;
    font-size: .82rem; line-height: 1.55; white-space: normal; z-index: 6;
    transform: translate(-50%, -100%); pointer-events: none; opacity: 0;
    transition: opacity .18s ease;
  }
  #bubble.show { opacity: 1; }
  #bubble::after {
    content: ""; position: absolute; left: 50%; bottom: -7px; width: 14px; height: 14px;
    background: #fbf4e6; border-right: 1px solid rgba(34,48,58,.12); border-bottom: 1px solid rgba(34,48,58,.12);
    transform: translateX(-50%) rotate(45deg);
  }
  #bubble .bubble-role {
    display: flex; align-items: center; gap: 6px;
    font-size: .62rem; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--teal); margin-bottom: 6px;
  }
  #bubble .bubble-role::before { content: ""; width: 5px; height: 5px; border-radius: 50%; background: currentColor; }
  #bubble .bubble-q { display: block; color: var(--ink-soft); font-style: italic; margin-bottom: 4px; }
  #bubble .bubble-think { color: var(--ink-mute); }
  #bubble .bubble-think::after { content: "…"; animation: dots 1.2s ease-in-out infinite; }
  @keyframes dots { 0%, 100% { opacity: .25; } 50% { opacity: 1; } }
  #bubble strong { color: var(--teal-deep); }

  /* ---------- answer card ---------- */
  #answerCard {
    position: fixed; top: 16px; right: 16px; width: min(424px, calc(100vw - 32px));
    max-height: calc(100vh - 148px); z-index: 6; display: none;
    flex-direction: column; overflow: hidden;
    animation: cardIn .22s ease both;
  }
  #answerCard.show { display: flex; }
  #answerCard.refused { border-color: rgba(185,28,28,.35); }
  @keyframes cardIn { from { opacity: 0; transform: translateY(-6px) scale(.99); } to { opacity: 1; transform: none; } }

  .card-head {
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    padding: 13px 15px 12px; border-bottom: 1px solid var(--line-soft);
  }
  .card-title { display: flex; align-items: center; gap: 8px; font-size: .68rem; font-weight: 700; letter-spacing: .16em; text-transform: uppercase; color: var(--ink-mute); }
  .card-title .live-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--teal); }
  #answerCard.refused .card-title { color: var(--danger); }
  #answerCard.refused .live-dot { background: var(--danger); }
  .card-actions { display: flex; gap: 4px; }
  .icon-mini {
    width: 28px; height: 28px; display: grid; place-items: center; border-radius: 8px;
    border: 1px solid transparent; background: transparent; color: var(--ink-mute); cursor: pointer; font-size: .85rem;
  }
  .icon-mini:hover { color: var(--ink); background: rgba(34,48,58,.06); border-color: var(--line-soft); }

  .answer-scroll { overflow-y: auto; padding: 11px 14px 12px; scrollbar-width: thin; scrollbar-color: rgba(34,48,58,.2) transparent; }
  .answer-scroll::-webkit-scrollbar { width: 7px; }
  .answer-scroll::-webkit-scrollbar-thumb { background: rgba(34,48,58,.18); border-radius: 9px; }

  .q-block {
    position: relative; margin: 0 0 6px; padding: 9px 12px 9px 14px;
    background: rgba(15,118,110,.055); border-radius: 12px; border: 1px solid rgba(15,118,110,.14);
  }
  .q-block[hidden] { display: none; }
  .q-block::before { content: ""; position: absolute; left: 0; top: 11px; bottom: 11px; width: 3px; border-radius: 3px; background: var(--teal); }
  .q-label { display: block; font-size: .6rem; font-weight: 700; letter-spacing: .16em; text-transform: uppercase; color: var(--teal); margin-bottom: 4px; }
  #questionText {
    margin: 0; font-family: "Iowan Old Style", "Palatino Linotype", Georgia, serif;
    font-style: italic; font-size: .95rem; line-height: 1.45; color: var(--ink);
  }

  .section { padding: 8px 0 2px; }
  .section + .section { border-top: 1px solid var(--line-soft); }
  .sec-head { display: flex; align-items: center; gap: 8px; margin-bottom: 4px; }
  .sec-icon {
    width: 22px; height: 22px; flex: 0 0 22px; display: grid; place-items: center;
    border-radius: 7px; font-size: .7rem; font-style: normal;
  }
  .sec-label { font-size: .62rem; font-weight: 700; letter-spacing: .13em; text-transform: uppercase; }
  .sec-value { font-size: .83rem; line-height: 1.46; color: #33424e; padding-left: 30px; }
  .sec-value strong { color: var(--ink); }
  .sec-value code { font-size: .8em; background: rgba(34,48,58,.07); padding: 1px 5px; border-radius: 5px; }

  .section.answer .sec-icon { background: rgba(29,78,216,.09); }
  .section.answer .sec-label { color: var(--blue); }
  .section.duty .sec-icon { background: rgba(21,128,61,.1); }
  .section.duty .sec-label { color: var(--green); }
  .section.risk .sec-icon { background: rgba(180,83,9,.1); }
  .section.risk .sec-label { color: var(--amber); }
  .section.source .sec-icon { background: rgba(109,40,217,.09); }
  .section.source .sec-label { color: var(--violet); }
  .section.source .sec-value { font-size: .76rem; color: var(--ink-soft); }

  .chips { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 8px; padding-left: 30px; }
  .pill {
    font-size: .65rem; padding: 3px 9px; border-radius: 999px;
    background: rgba(15,118,110,.07); color: var(--teal);
    border: 1px solid rgba(15,118,110,.18); text-decoration: none;
    max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  a.pill:hover { border-color: rgba(15,118,110,.45); background: rgba(15,118,110,.12); }

  .card-foot {
    padding: 10px 15px 13px; border-top: 1px solid var(--line-soft); background: var(--paper-2);
    box-shadow: 0 -10px 18px -12px rgba(74,55,32,.28);
  }
  .meta { display: flex; flex-wrap: wrap; gap: 5px; }
  .meta .pill { background: rgba(255,255,255,.6); color: var(--ink-mute); border-color: var(--line); }
  .meta .pill.verified { color: var(--green); background: rgba(21,128,61,.08); border-color: rgba(21,128,61,.22); }
  .meta .pill.context { color: var(--amber); background: rgba(180,83,9,.07); border-color: rgba(180,83,9,.2); }
  .card-note { margin: 8px 0 0; font-size: .66rem; line-height: 1.5; color: var(--ink-mute); }
  .feedback-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 8px; }
  .feedback-row[hidden] { display: none; }
  .feedback-btn {
    font-family: inherit; font-size: .68rem; font-weight: 600; color: var(--ink-soft);
    background: rgba(255,255,255,.6); border: 1px solid var(--line); border-radius: 8px;
    padding: 4px 9px; cursor: pointer;
  }
  .feedback-btn:hover:not(:disabled) { border-color: rgba(180,83,9,.45); color: var(--amber); }
  .feedback-btn:disabled { opacity: .55; cursor: default; }
  .feedback-btn[hidden] { display: none; }
  .feedback-note { font-size: .68rem; line-height: 1.45; color: var(--green); }
  .feedback-note.error { color: var(--danger); }

  /* ---------- exact article proof ---------- */
  #proofBlock { padding-left: 30px; }
  .proof { margin-top: 12px; border: 1px solid var(--line-soft); border-radius: 9px; background: rgba(255,255,255,.45); }
  .proof summary {
    cursor: pointer; padding: 7px 10px; font-size: .7rem; font-weight: 700;
    letter-spacing: .04em; color: var(--teal);
  }
  .proof[open] summary { border-bottom: 1px solid var(--line-soft); }
  .proof-list { padding: 4px 10px 8px; }
  .proof-item { padding: 7px 0; border-bottom: 1px dashed var(--line-soft); }
  .proof-item:last-child { border-bottom: 0; }
  .proof-item .pi-head { font-size: .7rem; font-weight: 700; color: var(--ink); }
  .proof-item .pi-title { margin: 2px 0 3px; font-size: .68rem; color: var(--ink-soft); }
  .proof-item blockquote {
    margin: 0 0 4px; padding: 5px 8px; border-left: 2px solid rgba(15,118,110,.35);
    font-size: .7rem; line-height: 1.55; color: var(--ink-soft); max-height: 7.5em; overflow-y: auto;
  }
  .proof-item a { font-size: .66rem; color: var(--teal); }

  /* ---------- loading, streaming, fallback, RTL ---------- */
  .card-loading {
    display: flex; align-items: center; gap: 9px; padding: 14px 2px 8px;
    font-size: .8rem; color: var(--ink-soft);
  }
  .loading-dots { display: inline-flex; gap: 3px; }
  .loading-dots i { width: 5px; height: 5px; border-radius: 50%; background: var(--teal); animation: dots 1.2s ease-in-out infinite; }
  .loading-dots i:nth-child(2) { animation-delay: .18s; }
  .loading-dots i:nth-child(3) { animation-delay: .36s; }
  .stream-text { font-size: .83rem; line-height: 1.5; color: #33424e; white-space: pre-wrap; overflow-wrap: anywhere; }
  .stream-cursor { color: var(--teal); animation: dots 1s ease-in-out infinite; }
  .fallback-note {
    margin: 0 0 8px; padding: 8px 10px; border-radius: 9px; font-size: .72rem; line-height: 1.5;
    background: rgba(180,83,9,.08); border: 1px solid rgba(180,83,9,.26); color: var(--amber);
  }
  .card-error { padding: 12px 2px 6px; font-size: .82rem; line-height: 1.5; color: var(--danger); }
  #answerCard.rtl .sec-value, #answerCard.rtl .chips, #answerCard.rtl #proofBlock { padding-left: 0; padding-right: 30px; }
  #answerCard.rtl .q-block { padding: 9px 14px 9px 12px; }
  #answerCard.rtl .q-block::before { left: auto; right: 0; }
  #answerCard.rtl .proof-item blockquote { border-left: 0; border-right: 2px solid rgba(15,118,110,.35); }
  #answerCard.rtl .card-title, #answerCard.rtl .sec-label, #answerCard.rtl .q-label, #answerCard.rtl .proof summary {
    letter-spacing: 0; text-transform: none;
  }

  /* ---------- composer ---------- */
  #dock { position: fixed; left: 50%; bottom: 16px; transform: translateX(-50%); width: min(780px, calc(100vw - 24px)); padding: 10px; z-index: 7; }
  .dock-top { display: flex; align-items: center; gap: 8px; margin-bottom: 9px; padding: 0 2px; }
  .dock-hint { font-size: .62rem; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: var(--ink-mute); white-space: nowrap; }
  .samples { display: flex; gap: 6px; flex-wrap: wrap; }
  .chip {
    font-family: inherit; font-size: .7rem; padding: 5px 10px; border-radius: 999px;
    background: rgba(255,255,255,.55); border: 1px solid var(--line); color: var(--ink-soft);
    cursor: pointer; transition: all .15s ease;
  }
  .chip:hover { color: var(--teal); border-color: rgba(15,118,110,.4); background: rgba(15,118,110,.06); }
  #form { display: flex; gap: 7px; align-items: flex-end; }
  .input-wrap { position: relative; flex: 1; display: flex; }
  #input {
    width: 100%; resize: none; height: 48px; max-height: 122px; padding: 13px 15px; border-radius: 13px;
    background: rgba(255,255,255,.62); color: var(--ink); border: 1px solid var(--line);
    font-family: inherit; font-size: .9rem; line-height: 1.4; outline: none; overflow-y: auto;
    scrollbar-width: none; transition: border-color .15s ease, box-shadow .15s ease, background .15s ease;
  }
  #input::-webkit-scrollbar { display: none; }
  #input::placeholder { color: var(--ink-mute); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  #input:focus { border-color: rgba(15,118,110,.5); background: #fffdf8; box-shadow: 0 0 0 3px rgba(15,118,110,.1); }
  .icon-btn, #sendBtn {
    height: 48px; min-width: 48px; padding: 0 15px; border-radius: 13px; border: 1px solid var(--line);
    background: rgba(255,255,255,.62); color: var(--ink-soft); cursor: pointer; font-family: inherit;
    font-size: .85rem; font-weight: 600; transition: all .15s ease;
  }
  .icon-btn:hover { border-color: rgba(15,118,110,.4); color: var(--teal); }
  .icon-btn.on { background: rgba(15,118,110,.1); border-color: rgba(15,118,110,.35); color: var(--teal-deep); }
  .icon-btn.listening { background: rgba(185,28,28,.1); border-color: rgba(185,28,28,.45); color: var(--danger); animation: pulse 1.1s ease infinite; }
  @keyframes pulse { 50% { box-shadow: 0 0 0 5px rgba(185,28,28,.1); } }
  #sendBtn { display: inline-flex; align-items: center; gap: 7px; background: var(--teal); border-color: transparent; color: #fff; padding: 0 18px; }
  #sendBtn:hover:not(:disabled) { background: var(--teal-deep); }
  #sendBtn:disabled { opacity: .55; cursor: wait; }
  #langSel { height: 48px; border-radius: 13px; background: rgba(255,255,255,.62); color: var(--ink-soft); border: 1px solid var(--line); padding: 0 8px; font-family: inherit; font-size: .76rem; }
  .dock-foot { margin: 7px 2px 0; font-size: .62rem; color: var(--ink-mute); text-align: center; }

  #loading {
    position: fixed; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center;
    background: #ece3d2; color: #33404a; z-index: 20; gap: 12px; font-size: .9rem;
  }
  #loading .spinner { width: 42px; height: 42px; border-radius: 50%; border: 3px solid rgba(15,118,110,.18); border-top-color: #0f766e; animation: spin 1s linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
  #loading a { color: #1d4ed8; }
  #loading.hidden { display: none; }

  /* ---------- check my startup panel ---------- */
  .check-panel {
    position: fixed; top: 16px; right: 16px; width: min(460px, calc(100vw - 32px));
    max-height: calc(100vh - 148px); z-index: 8; display: flex; flex-direction: column; overflow: hidden;
    animation: cardIn .22s ease both;
  }
  .check-panel[hidden], .check-panel [hidden] { display: none !important; }
  .check-panel[dir="rtl"] { text-align: right; }
  .check-scroll {
    overflow-y: auto; padding: 12px 15px 14px; display: flex; flex-direction: column; gap: 10px;
    scrollbar-width: thin; scrollbar-color: rgba(34,48,58,.2) transparent;
  }
  .check-intro { margin: 0; font-size: .8rem; line-height: 1.5; color: var(--ink-soft); }
  .check-privacy { margin: 0; font-size: .7rem; line-height: 1.5; color: var(--amber); }
  .check-start { display: flex; flex-direction: column; gap: 8px; }
  .check-panel textarea, .check-panel input[type="text"] {
    width: 100%; padding: 9px 11px; border-radius: 11px; border: 1px solid var(--line);
    background: rgba(255,255,255,.68); color: var(--ink); font-family: inherit; font-size: .84rem;
  }
  .check-panel textarea { resize: vertical; min-height: 72px; }
  .check-primary {
    align-self: flex-start; background: var(--teal); color: #fff; border: 1px solid transparent;
    border-radius: 11px; padding: 8px 14px; font-family: inherit; font-size: .8rem; font-weight: 600; cursor: pointer;
  }
  .check-primary:hover:not(:disabled) { background: var(--teal-deep); }
  .check-secondary {
    background: rgba(255,255,255,.6); color: var(--ink-soft); border: 1px solid var(--line);
    border-radius: 10px; padding: 7px 11px; font-family: inherit; font-size: .76rem; cursor: pointer; text-align: start;
  }
  .check-secondary:hover:not(:disabled) { border-color: rgba(15,118,110,.45); color: var(--teal); }
  .check-primary:disabled, .check-secondary:disabled, .check-option:disabled { opacity: .55; cursor: wait; }
  .check-actions { display: flex; flex-wrap: wrap; gap: 7px; align-items: center; }
  .check-status { margin: 0; font-size: .72rem; color: var(--ink-soft); }
  .check-question {
    padding: 10px 11px; border-radius: 12px; background: rgba(15,118,110,.055);
    border: 1px solid rgba(15,118,110,.16); display: flex; flex-direction: column; gap: 8px;
  }
  .check-qmeta { margin: 0; font-size: .62rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: var(--teal); }
  .check-qtext {
    margin: 0; font-family: "Iowan Old Style", "Palatino Linotype", Georgia, serif;
    font-size: .98rem; font-weight: 600; line-height: 1.45; color: var(--ink);
  }
  .check-options { display: flex; flex-wrap: wrap; gap: 6px; }
  .check-option {
    background: rgba(255,255,255,.66); color: var(--ink); border: 1px solid var(--line);
    border-radius: 10px; padding: 7px 11px; font-family: inherit; font-size: .78rem; cursor: pointer; text-align: start;
  }
  .check-option:hover:not(:disabled) { border-color: rgba(15,118,110,.5); background: rgba(15,118,110,.08); }
  .check-answer-row { display: flex; gap: 6px; flex-wrap: wrap; }
  .check-answer-row input { flex: 1; min-width: 150px; }
  .check-steps-wrap { padding: 9px 11px; border-radius: 10px; background: rgba(29,78,216,.05); border: 1px solid rgba(29,78,216,.14); }
  .check-steps-wrap h3 { margin: 0 0 5px; font-size: .66rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: var(--blue); }
  .check-panel[dir="rtl"] .check-qmeta, .check-panel[dir="rtl"] .check-steps-wrap h3,
  .check-panel[dir="rtl"] .check-badge { letter-spacing: 0; text-transform: none; }
  .check-steps { margin: 0; padding-inline-start: 18px; font-size: .76rem; color: var(--ink-soft); line-height: 1.5; display: flex; flex-direction: column; gap: 2px; }
  .check-result { padding: 10px 11px; border-radius: 10px; background: rgba(255,255,255,.55); border: 1px solid var(--line); font-size: .82rem; line-height: 1.55; white-space: pre-wrap; }
  .check-result.refused { border-color: rgba(185,28,28,.35); color: var(--danger); }
  .check-checklist { display: flex; flex-direction: column; gap: 10px; }
  .check-badge { align-self: flex-start; font-size: .67rem; font-weight: 700; padding: 4px 10px; border-radius: 999px; background: rgba(180,83,9,.08); color: var(--amber); border: 1px solid rgba(180,83,9,.28); }
  .check-facts { padding: 8px 10px; border-radius: 10px; background: rgba(255,255,255,.55); border: 1px solid var(--line); font-size: .78rem; }
  .check-facts summary { cursor: pointer; font-weight: 700; color: var(--teal); }
  .check-facts ul { margin: 6px 0 0; padding-inline-start: 18px; line-height: 1.55; }
  .check-section { display: flex; flex-direction: column; gap: 7px; }
  .check-section > h3 { margin: 0; font-size: .8rem; font-weight: 700; }
  .check-section-applies > h3 { color: var(--green); }
  .check-section-may_apply > h3 { color: var(--amber); }
  .check-section-not_covered > h3 { color: var(--ink-mute); }
  .check-item { padding: 10px 11px; border-radius: 11px; background: rgba(255,255,255,.62); border: 1px solid var(--line); border-inline-start: 3px solid var(--line); }
  .check-item-applies { border-inline-start-color: var(--green); }
  .check-item-may_apply { border-inline-start-color: var(--amber); }
  .check-item-not_covered { border-inline-start-color: var(--ink-mute); }
  .check-item h4 { margin: 0 0 5px; font-size: .84rem; color: var(--ink); }
  .check-group { display: flex; flex-direction: column; gap: 7px; }
  .check-group-title { margin: 4px 0 0; font-size: .68rem; font-weight: 700; color: var(--ink-mute); text-transform: uppercase; letter-spacing: .03em; }
  .check-field { margin: 4px 0; font-size: .78rem; line-height: 1.5; color: var(--ink-soft); }
  .check-field strong { color: var(--ink); }
  .check-src-list { margin: 4px 0 0; padding-inline-start: 17px; color: var(--ink-mute); font-size: .72rem; line-height: 1.5; }
  .check-panel a { color: var(--teal); }
  .check-disclaimer { margin: 0; font-size: .7rem; color: var(--ink-mute); line-height: 1.5; }

  @media (max-width: 760px) {
    #hud { max-width: calc(100vw - 32px); padding: 11px 13px; }
    .hud-help { display: none; }
    #answerCard { top: auto; bottom: 86px; max-height: 42vh; width: calc(100vw - 16px); right: 8px; }
    .check-panel { top: auto; bottom: 86px; max-height: 46vh; width: calc(100vw - 16px); right: 8px; }
    #bubble { max-width: 240px; font-size: .77rem; }
    #dock { bottom: 8px; padding: 9px; }
    .dock-top { display: none; }
    .dock-foot { display: none; }
    #langSel { display: none; }
    #ttsBtn { display: none; }
    .prayer { display: none; }
  }
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      animation-duration: 0.001ms !important; animation-iteration-count: 1 !important;
      transition-duration: 0.001ms !important;
    }
  }
</style>
</head>
<body>
<a class="skip-link" href="#input">Skip to question</a>
<canvas id="scene" role="img" aria-label="3D low-poly office where the LexDZ legal agent works"></canvas>

<div id="hud" class="glass">
  <div class="brand">
    <img class="brand-mark" src="/static/logo-2026-icon.svg" alt="LexDZ logo" width="38" height="38" />
    <div>
      <h1>LexDZ — Algeria Startup &amp; Data Law</h1>
      <p class="brand-sub">3D Office · AR · Darija · FR · EN</p>
    </div>
  </div>
  <p class="hud-help">Ask a question. The agent checks the Algerian texts, then turns to you and reads a short four-line answer.</p>
  <div class="hud-row">
    <span class="beta-badge" id="betaBadge" lang="en">Beta - not legal advice</span>
    <span class="badge" id="statusBadge" role="status" aria-live="polite">Ready</span>
    <span class="prayer" id="prayerChip" title="Next prayer in Algiers">🕌 <span id="prayerLabel">…</span></span>
    <a class="ghost" href="/chat">Text chat</a>
    <button class="ghost" id="checkToggle" type="button" aria-expanded="false" aria-controls="checkPanel">Check my startup</button>
    <button class="ghost" id="waveBtn" type="button" aria-label="Say hello to the legal agent">Say hi 👋</button>
    <button class="ghost" id="resetViewBtn" type="button" title="Re-frame the office" aria-label="Re-frame the 3D office view">⟲ View</button>
  </div>
</div>

<div id="bubble" class="glass" aria-hidden="true">
  <span class="bubble-role">Legal agent</span>
  <span id="bubbleText">Welcome! Ask me about creating your startup in Algeria or using customer data.</span>
</div>

<aside id="answerCard" class="glass" role="region" aria-label="Answer">
  <header class="card-head">
    <div class="card-title"><span class="live-dot" aria-hidden="true"></span><span id="cardTitle">Answer</span></div>
    <div class="card-actions">
      <button class="icon-mini" id="copyBtn" type="button" title="Copy answer" aria-label="Copy answer">⧉</button>
      <button class="icon-mini" id="closeCard" type="button" title="Close" aria-label="Close answer">✕</button>
    </div>
  </header>
  <div class="answer-scroll">
    <div id="questionBlock" class="q-block">
      <span class="q-label" id="qLabel">You asked</span>
      <p id="questionText" dir="auto"></p>
    </div>
    <div id="answerBody"></div>
    <div id="proofBlock"></div>
  </div>
  <footer class="card-foot">
    <div class="meta" id="answerMeta"></div>
    <div class="feedback-row" id="feedbackRow" hidden>
      <button class="feedback-btn" id="feedbackBtn" type="button">Mark as wrong</button>
      <span class="feedback-note" id="feedbackNote" role="status" aria-live="polite"></span>
    </div>
    <p class="card-note">Informational only — not legal advice. Verify the current text on JORADP and the official portal before acting.</p>
  </footer>
</aside>

<section id="checkPanel" class="glass check-panel" hidden aria-labelledby="checkTitle">
  <header class="card-head">
    <div class="card-title"><span class="live-dot" aria-hidden="true"></span><span id="checkTitle">Check my startup</span></div>
    <div class="card-actions">
      <button class="icon-mini" id="checkClose" type="button" title="Close" aria-label="Close check">✕</button>
    </div>
  </header>
  <div class="check-scroll">
    <p class="check-intro" id="checkIntro">Describe your business in one or two sentences. I will ask only the missing details, one at a time, then build a legal checklist from the official texts.</p>
    <p class="check-privacy" id="checkPrivacy">Do not enter your name or contact details. Your description and answers stay in this browser session's memory only and are not saved.</p>
    <div class="check-start" id="checkStartBox">
      <label class="sr-only" for="checkDescription" style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0);">Describe your business</label>
      <textarea id="checkDescription" rows="3" dir="auto" placeholder="Example: I sell clothes online and store customer orders and phone numbers on AWS..."></textarea>
      <button class="check-primary" id="checkStartBtn" type="button">Start the check</button>
    </div>
    <div class="fallback-note" id="checkFallback" hidden></div>
    <div class="check-question" id="checkQuestion" hidden>
      <p class="check-qmeta" id="checkProgress">One question at a time</p>
      <p class="check-qtext" id="checkQText"></p>
      <div class="check-options" id="checkOptions" role="group" aria-label="Answer options"></div>
      <div class="check-answer-row">
        <input id="checkAnswerInput" type="text" dir="auto" autocomplete="off" placeholder="Type your answer or pick a button" aria-label="Your answer" />
        <button class="check-primary" id="checkAnswerBtn" type="button">Send answer</button>
      </div>
      <div class="check-actions">
        <button class="check-secondary" id="checkSkipBtn" type="button">Skip this question</button>
        <button class="check-secondary" id="checkBuildBtn" type="button">Build my checklist now</button>
      </div>
    </div>
    <div class="check-steps-wrap" id="checkStepsWrap" hidden>
      <h3 id="checkStepsTitle">What the agent did</h3>
      <ol class="check-steps" id="checkSteps"></ol>
    </div>
    <div class="check-result" id="checkResult" hidden>
      <p id="checkMessage" style="margin:0;"></p>
    </div>
    <div class="check-checklist" id="checkChecklist" hidden></div>
    <p class="check-status" id="checkStatus" role="status" aria-live="polite"></p>
    <div class="check-actions" id="checkRestartRow" hidden>
      <button class="check-secondary" id="checkRestartBtn" type="button">Start over</button>
    </div>
  </div>
</section>

<div id="dock" class="glass">
  <div class="dock-top">
    <span class="dock-hint">Try one</span>
    <div class="samples">
      <button class="chip" type="button" data-q="Can I store my customers' phone numbers on AWS?">AWS &amp; data</button>
      <button class="chip" type="button" data-q="How do I get the startup label and what do I get?">Startup label</button>
      <button class="chip" type="button" data-q="I sell online: do I need CNRC registration and local hosting?">E-commerce</button>
      <button class="chip" type="button" data-q="I'm a foreigner living in France, can I own 100% of an Algerian company?">Foreign founder</button>
    </div>
  </div>
  <form id="form">
    <div class="input-wrap">
      <textarea id="input" dir="auto" placeholder="Ask about your startup, the label, or customer data…" rows="1" aria-label="Your legal question"></textarea>
    </div>
    <button class="icon-btn" id="micBtn" type="button" title="Ask with your voice" aria-label="Ask with your voice">🎙</button>
    <select id="langSel" title="Voice language" aria-label="Voice language">
      <option value="en-US">EN</option>
      <option value="fr-FR">FR</option>
      <option value="ar-DZ">AR</option>
    </select>
    <button class="icon-btn on" id="ttsBtn" type="button" title="Read answers aloud" aria-label="Read answers aloud" aria-pressed="true">🔊</button>
    <button id="sendBtn" type="submit">Ask <span aria-hidden="true">→</span></button>
  </form>
  <div class="dock-foot">Enter to send · Shift + Enter for a new line · 🎙 for voice</div>
</div>

<div id="loading"><div class="spinner"></div><div>Loading the 3D office…</div><div style="font-size:.78rem;opacity:.7">If it does not load, <a href="/chat">use the text chat</a>.</div></div>

<script>
  window.__officeReady = false;
  window.addEventListener('error', function () {
    if (window.__officeReady) return;
    var el = document.getElementById('loading');
    if (el) el.innerHTML = '<div>3D engine could not start.</div><div style="font-size:.85rem"><a href="/chat">Use the text chat instead</a></div>';
  });
</script>

<script type="importmap">
{ "imports": { "three": "/static/three.module.js" } }
</script>

<script type="module">
import * as THREE from 'three';

const canvas = document.getElementById('scene');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xece3d2);
scene.fog = new THREE.Fog(0xece3d2, 42, 76);

const aspect = () => window.innerWidth / Math.max(1, window.innerHeight);
const FRUSTUM = 23;
const camera = new THREE.OrthographicCamera(
  -FRUSTUM * aspect() / 2, FRUSTUM * aspect() / 2, FRUSTUM / 2, -FRUSTUM / 2, 0.1, 200
);

const ORBIT_CENTER = new THREE.Vector3(0, 2.2, 0);
let theta = -0.74, phi = 0.98, radius = 46;
let userZoom = 1.0;
let zoom = 1.0;
let cameraFrame = { topPad: 0, availH: 0, bottomReserve: 0, zoom: 1 };

// Eight corners of the room volume, used to frame the office precisely.
const FIT_CORNERS = [];
for (const cx of [-9, 9]) {
  for (const cy of [-0.4, 5]) {
    for (const cz of [-7, 7]) FIT_CORNERS.push(new THREE.Vector3(cx, cy, cz));
  }
}

function placeCamera(lookTarget) {
  const x = radius * Math.sin(phi) * Math.sin(theta);
  const y = radius * Math.cos(phi);
  const z = radius * Math.sin(phi) * Math.cos(theta);
  camera.position.set(x, y, z).add(lookTarget);
  camera.lookAt(lookTarget);
}

function projectedBounds() {
  placeCamera(ORBIT_CENTER);
  camera.zoom = 1;
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld(true);
  camera.matrixWorldInverse.copy(camera.matrixWorld).invert();
  const view = new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  const p = new THREE.Vector3();
  for (const corner of FIT_CORNERS) {
    p.copy(corner).applyMatrix4(view);
    minX = Math.min(minX, p.x); maxX = Math.max(maxX, p.x);
    minY = Math.min(minY, p.y); maxY = Math.max(maxY, p.y);
  }
  return { minX, maxX, minY, maxY };
}

function updateCamera() {
  const W = Math.max(1, window.innerWidth);
  const H = Math.max(1, window.innerHeight);
  const compact = W < 760;
  let bottomReserve = compact ? 96 : 168;
  // Measure the real dock so the office always sits above it.
  const dockEl = document.getElementById('dock');
  if (dockEl) {
    const dockTop = dockEl.getBoundingClientRect().top;
    if (dockTop > 0 && dockTop < H) bottomReserve = Math.max(compact ? 84 : 120, H - dockTop + (compact ? 4 : 8));
  }
  // On phones the answer card is a bottom sheet: keep the whole office visible above it.
  const cardEl = document.getElementById('answerCard');
  if (compact && cardEl && cardEl.classList.contains('show')) {
    const cardTop = cardEl.getBoundingClientRect().top;
    if (cardTop > 0) bottomReserve = Math.max(bottomReserve, H - cardTop + 8);
  }
  // The startup check panel is also a bottom sheet on phones.
  const checkEl = document.getElementById('checkPanel');
  if (compact && checkEl && !checkEl.hidden) {
    const checkTop = checkEl.getBoundingClientRect().top;
    if (checkTop > 0) bottomReserve = Math.max(bottomReserve, H - checkTop + 8);
  }
  const topPad = compact ? 128 : 32;
  const sidePad = compact ? 12 : 24;
  const availH = Math.max(110, H - bottomReserve - topPad);
  const availW = Math.max(140, W - sidePad * 2);

  const b = projectedBounds();
  const fitY = (availH / H) * 2 / Math.max(0.0001, b.maxY - b.minY);
  const fitX = (availW / W) * 2 / Math.max(0.0001, b.maxX - b.minX);
  const fit = Math.min(fitX, fitY);
  zoom = Math.min(2.4, Math.max(0.42, fit * userZoom));
  cameraFrame = { topPad, availH, bottomReserve, zoom: Number(zoom.toFixed(3)) };

  // Place the office in the middle of the usable band between the HUD and the bottom UI.
  const usableCenterPx = topPad + availH / 2;
  const usableCenterNdc = 1 - (2 * usableCenterPx) / H;
  const contentCenterNdc = zoom * (b.minY + b.maxY) / 2;
  const offsetNdc = usableCenterNdc - contentCenterNdc;

  placeCamera(ORBIT_CENTER);
  camera.updateMatrixWorld(true);
  const up = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1).normalize();
  const lookTarget = ORBIT_CENTER.clone().addScaledVector(up, -offsetNdc * (FRUSTUM / 2) / zoom);

  placeCamera(lookTarget);
  camera.zoom = zoom;
  camera.updateProjectionMatrix();
}
updateCamera();

function resize() {
  const w = window.innerWidth, h = Math.max(1, window.innerHeight);
  renderer.setSize(w, h, false);
  const a = w / h;
  camera.left = -FRUSTUM * a / 2;
  camera.right = FRUSTUM * a / 2;
  camera.top = FRUSTUM / 2;
  camera.bottom = -FRUSTUM / 2;
  updateCamera();
}
window.addEventListener('resize', resize);
resize();

/* ---------- lights ---------- */
scene.add(new THREE.HemisphereLight(0xfff6e8, 0x8d7a63, 1.05));
scene.add(new THREE.AmbientLight(0xffffff, 0.28));

const sun = new THREE.DirectionalLight(0xfff0d2, 2.4);
sun.position.set(-14, 22, 16);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.camera.left = -18;
sun.shadow.camera.right = 18;
sun.shadow.camera.top = 18;
sun.shadow.camera.bottom = -18;
sun.shadow.camera.near = 1;
sun.shadow.camera.far = 70;
sun.shadow.bias = -0.0004;
scene.add(sun);

const fill = new THREE.PointLight(0xbfd8ff, 0.55, 34, 2);
fill.position.set(6, 7, 7);
scene.add(fill);

/* ---------- helpers ---------- */
function std(color, opts = {}) {
  return new THREE.MeshStandardMaterial({ color, roughness: 0.84, metalness: 0.04, ...opts });
}
function box(w, h, d, material, x, y, z, parent = scene) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material);
  mesh.position.set(x, y, z);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}
function cyl(rTop, rBottom, h, material, x, y, z, parent = scene, seg = 22) {
  const mesh = new THREE.Mesh(new THREE.CylinderGeometry(rTop, rBottom, h, seg), material);
  mesh.position.set(x, y, z);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}
function sphere(r, material, x, y, z, parent = scene, seg = 18) {
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(r, seg, seg), material);
  mesh.position.set(x, y, z);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}
function capsule(r, len, material, x, y, z, parent = scene, seg = 14) {
  const mesh = new THREE.Mesh(new THREE.CapsuleGeometry(r, len, 5, seg), material);
  mesh.position.set(x, y, z);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}

const C = {
  floor: 0xe7c6a0,
  floorEdge: 0xd8b184,
  wall: 0x5f6e74,
  wallDark: 0x506066,
  frame: 0x3b474f,
  wood: 0xc98a4b,
  woodDark: 0xa86c35,
  metal: 0x8a99a3,
  dark: 0x39434b,
  chair: 0x54392b,
  chairSeat: 0x6b4a36,
  skin: 0xf0c39d,
  skinShade: 0xdfae86,
  hairBrown: 0x6f4527,
  hairLight: 0x8b5a33,
  hoodie: 0xd0713c,
  hoodieDark: 0xb55f2e,
  hoodieLight: 0xdd8149,
  tee: 0xf5f1e7,
  navy: 0x33456a,
  denim: 0x444f5f,
  denimDark: 0x37404d,
  denimCuff: 0x5c6777,
  shoe: 0xe8d9b6,
  shoeSole: 0xf7f2e3,
  plant: 0x3d7c4c,
  plantDark: 0x2f623b,
  pot: 0xb96f4a,
  white: 0xf2f0e8,
  paper: 0xf7f3e8,
  screen: 0x1b2b3d,
  screenGlow: 0x7dd3fc,
  water: 0x6fb6e6,
};

/* ---------- room ---------- */
const W = 18, D = 14, H = 5;
const floor = box(W, 0.3, D, std(C.floor, { roughness: 0.95 }), 0, -0.15, 0);
floor.receiveShadow = true;
box(W + 0.4, 0.18, D + 0.4, std(C.floorEdge), 0, -0.36, 0);

// soft contact shadow beneath the room so it sits on the page
const shadowTex = (() => {
  const c = document.createElement('canvas');
  c.width = c.height = 256;
  const g = c.getContext('2d');
  const grad = g.createRadialGradient(128, 128, 10, 128, 128, 126);
  grad.addColorStop(0, 'rgba(74,55,32,.5)');
  grad.addColorStop(.5, 'rgba(74,55,32,.26)');
  grad.addColorStop(.78, 'rgba(74,55,32,.08)');
  grad.addColorStop(1, 'rgba(74,55,32,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 256, 256);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
})();
const groundShadow = new THREE.Mesh(
  new THREE.PlaneGeometry(W + 9, D + 9),
  new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false })
);
groundShadow.rotation.x = -Math.PI / 2;
groundShadow.position.set(0, -0.47, 0);
groundShadow.renderOrder = -1;
scene.add(groundShadow);

// solid back + right walls
box(W, H, 0.28, std(C.wall), 0, H / 2, -D / 2);
box(0.28, H, D, std(C.wall), W / 2, H / 2, 0);
box(W, 0.16, 0.34, std(C.wallDark), 0, 0.08, -D / 2);
box(0.34, 0.16, D, std(C.wallDark), W / 2, 0.08, 0);

// glass partition on the left
const frameMat = std(C.frame, { metalness: 0.3, roughness: 0.5 });
const glassMat = new THREE.MeshPhysicalMaterial({
  color: 0xbfe3ea, transparent: true, opacity: 0.20, roughness: 0.06,
  metalness: 0.0, transmission: 0.5, side: THREE.DoubleSide, depthWrite: false
});
for (let i = 0; i <= 4; i++) {
  const z = -D / 2 + i * (D / 4);
  box(0.14, H, 0.14, frameMat, -W / 2, H / 2, z);
}
box(0.14, 0.14, D, frameMat, -W / 2, H - 0.05, 0);
box(0.14, 0.14, D, frameMat, -W / 2, 0.55, 0);
for (let i = 0; i < 4; i++) {
  const z = -D / 2 + (i + 0.5) * (D / 4);
  const panel = box(0.04, H - 1.1, D / 4 - 0.18, glassMat, -W / 2, H / 2 + 0.2, z);
  panel.castShadow = false;
}

/* ---------- furniture ---------- */
function makeChair(x, z, rot = 0) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  g.rotation.y = rot;
  box(0.72, 0.14, 0.72, std(C.chairSeat), 0, 0.58, 0, g);
  box(0.72, 0.78, 0.13, std(C.chair), 0, 1.0, -0.32, g);
  box(0.1, 0.52, 0.1, std(C.dark), 0, 0.28, 0, g);
  const base = cyl(0.34, 0.4, 0.08, std(C.dark), 0, 0.05, 0, g, 18);
  base.castShadow = true;
  for (let i = 0; i < 5; i++) {
    const a = (i / 5) * Math.PI * 2;
    box(0.42, 0.06, 0.1, std(C.dark), Math.cos(a) * 0.24, 0.05, Math.sin(a) * 0.24, g).rotation.y = -a;
  }
  scene.add(g);
  return g;
}

const tableMat = std(C.wood, { roughness: 0.7 });
const tableTop = box(6.4, 0.2, 2.7, tableMat, -3.1, 1.05, -3.2);
box(0.18, 1.05, 0.18, std(C.woodDark), -5.9, 0.52, -4.2);
box(0.18, 1.05, 0.18, std(C.woodDark), -0.3, 0.52, -4.2);
box(0.18, 1.05, 0.18, std(C.woodDark), -5.9, 0.52, -2.2);
box(0.18, 1.05, 0.18, std(C.woodDark), -0.3, 0.52, -2.2);

makeChair(-5.2, -4.65, 0);
makeChair(-3.1, -4.65, 0);
makeChair(-1.0, -4.65, 0);
makeChair(-5.2, -1.75, Math.PI);
makeChair(-3.1, -1.75, Math.PI);
makeChair(-1.0, -1.75, Math.PI);
makeChair(-6.6, -3.2, Math.PI / 2);

// laptop + papers on the meeting table
box(1.0, 0.06, 0.7, std(C.dark), -3.4, 1.18, -3.2);
box(1.0, 0.55, 0.04, std(C.dark), -3.4, 1.46, -3.52);
box(0.9, 0.02, 0.45, std(C.paper), -1.9, 1.16, -3.1).rotation.y = 0.2;
box(0.9, 0.02, 0.45, std(C.paper), -5.0, 1.16, -3.4).rotation.y = -0.15;

// whiteboard on the back wall
const board = new THREE.Group();
board.position.set(-3.2, 3.25, -D / 2 + 0.18);
scene.add(board);
box(4.5, 2.65, 0.12, std(C.frame), 0, 0, 0, board);
box(4.22, 2.38, 0.06, std(C.white, { roughness: 0.5 }), 0, 0, 0.06, board);
box(4.4, 0.08, 0.22, std(C.frame), 0, -1.38, 0.14, board);
// simple diagram lines
const inkBlue = std(0x2f6db0, { roughness: 0.6 });
const inkRed = std(0xb04a3a, { roughness: 0.6 });
box(1.15, 0.05, 0.02, inkBlue, -1.1, 0.55, 0.10, board);
box(0.05, 0.8, 0.02, inkBlue, -1.65, 0.2, 0.10, board);
box(0.9, 0.05, 0.02, inkBlue, -1.05, -0.2, 0.10, board);
box(0.7, 0.05, 0.02, inkRed, 1.0, 0.55, 0.10, board);
box(0.05, 0.7, 0.02, inkRed, 1.32, 0.22, 0.10, board);
box(0.45, 0.45, 0.02, inkBlue, 0.05, -0.55, 0.10, board);

// LexDZ brand sign on the back wall
const brandSign = new THREE.Group();
brandSign.position.set(4.25, 3.16, -D / 2 + 0.15);
scene.add(brandSign);
box(3.62, 1.3, 0.07, std(0x0b3b2c, { roughness: 0.5 }), 0, 0, 0, brandSign);         // dark green frame
box(3.48, 1.16, 0.06, std(0xfffaf1, { roughness: 0.62 }), 0, 0, 0.03, brandSign);    // cream plaque
box(3.36, 0.014, 0.05, std(0x17c27a, { emissive: 0x0a8a54, emissiveIntensity: 0.35 }), 0, -0.535, 0.045, brandSign);
const brandLogoMat = new THREE.MeshStandardMaterial({
  transparent: true, roughness: 0.55, metalness: 0.02,
  emissive: 0xffffff, emissiveIntensity: 0.16
});
const brandLogo = new THREE.Mesh(new THREE.PlaneGeometry(3.12, 0.975), brandLogoMat);
brandLogo.position.set(0, 0.02, 0.065);
brandSign.add(brandLogo);
new THREE.TextureLoader().load('/static/logo-2026-full.svg', (tex) => {
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
  brandLogoMat.map = tex;
  brandLogoMat.emissiveMap = tex;
  brandLogoMat.needsUpdate = true;
});
const brandGlow = new THREE.PointLight(0xfff0d6, 0.9, 6, 2);
brandGlow.position.set(4.25, 4.25, -5.7);
scene.add(brandGlow);

// filing cabinet
const cab = new THREE.Group();
cab.position.set(1.3, 0, -D / 2 + 0.75);
scene.add(cab);
box(1.3, 1.75, 0.9, std(0x7c8b93), 0, 0.875, 0, cab);
for (let i = 0; i < 3; i++) {
  box(1.12, 0.44, 0.06, std(0x68767e), 0, 1.25 - i * 0.5, 0.47, cab);
  box(0.3, 0.05, 0.05, std(0x303a40), 0, 1.25 - i * 0.5, 0.52, cab);
}
box(0.55, 0.12, 0.4, std(0xb0433a), 0, 1.82, 0, cab);

// shelf + books on right wall
const shelf = new THREE.Group();
shelf.position.set(W / 2 - 0.35, 3.15, -3.6);
scene.add(shelf);
box(0.5, 0.08, 2.4, std(C.woodDark), 0, 0, 0, shelf);
const bookColors = [0x9e3b32, 0x2f5f8a, 0xd6a23a, 0x3f7d4e, 0x7b4a8f];
for (let i = 0; i < 7; i++) {
  box(0.26, 0.5 + (i % 3) * 0.06, 0.14, std(bookColors[i % bookColors.length]), -0.05, 0.3, -0.95 + i * 0.25, shelf);
}

// plant
const plant = new THREE.Group();
plant.position.set(3.4, 0, -5.5);
scene.add(plant);
cyl(0.42, 0.32, 0.55, std(C.pot), 0, 0.28, 0, plant);
for (let i = 0; i < 7; i++) {
  const leaf = new THREE.Mesh(new THREE.ConeGeometry(0.16, 1.25, 6), std(i % 2 ? C.plant : C.plantDark));
  const a = (i / 7) * Math.PI * 2;
  leaf.position.set(Math.cos(a) * 0.22, 1.0 + (i % 3) * 0.12, Math.sin(a) * 0.22);
  leaf.rotation.z = Math.cos(a) * 0.45;
  leaf.rotation.x = Math.sin(a) * 0.45;
  leaf.castShadow = true;
  plant.add(leaf);
}

// water cooler
const cooler = new THREE.Group();
cooler.position.set(7.5, 0, -5.4);
scene.add(cooler);
box(1.0, 1.15, 0.95, std(0xd8dde0), 0, 0.58, 0, cooler);
box(0.75, 0.35, 0.05, std(0x4a565e), 0, 0.55, 0.49, cooler);
cyl(0.3, 0.3, 0.72, std(C.water, { transparent: true, opacity: 0.85 }), 0, 1.55, 0, cooler);

// cardboard boxes near the front
box(0.9, 0.7, 0.9, std(0xb98a5d), 6.2, 0.35, 4.6);
box(0.7, 0.55, 0.7, std(0xa87a4f), 2.8, 0.28, 5.2);

// rug under meeting area
const rug = new THREE.Mesh(new THREE.CircleGeometry(4.4, 40), std(0xd9b48c, { roughness: 1 }));
rug.rotation.x = -Math.PI / 2;
rug.position.set(-3.1, 0.012, -3.1);
rug.receiveShadow = true;
scene.add(rug);

/* ---------- agent desk ---------- */
const desk = new THREE.Group();
desk.position.set(4.7, 0, 1.0);
scene.add(desk);
box(4.2, 0.16, 1.85, std(C.wood, { roughness: 0.68 }), 0, 1.02, 0, desk);
box(0.14, 1.0, 0.14, std(C.metal), -1.9, 0.51, -0.78, desk);
box(0.14, 1.0, 0.14, std(C.metal), 1.9, 0.51, -0.78, desk);
box(0.14, 1.0, 0.14, std(C.metal), -1.9, 0.51, 0.78, desk);
box(0.14, 1.0, 0.14, std(C.metal), 1.9, 0.51, 0.78, desk);

// monitor (screen faces the agent / +z)
const monitor = new THREE.Group();
monitor.position.set(0.15, 1.56, -0.32);
desk.add(monitor);
box(1.55, 0.95, 0.09, std(C.dark), 0, 0, 0, monitor);
const screenMat = new THREE.MeshStandardMaterial({
  color: 0x0e1b26, emissive: new THREE.Color(0x38bdf8), emissiveIntensity: 0.55, roughness: 0.35
});
const screen = box(1.38, 0.8, 0.03, screenMat, 0, 0, 0.055, monitor);
box(0.1, 0.38, 0.1, std(C.dark), 0, -0.66, 0, monitor);
box(0.55, 0.05, 0.35, std(C.dark), 0, -0.86, 0, monitor);
// fake UI bars on screen
box(0.5, 0.05, 0.01, std(0xbfdbfe, { emissive: 0x60a5fa, emissiveIntensity: 0.5 }), -0.35, 0.24, 0.075, monitor);
box(0.85, 0.04, 0.01, std(0x93c5fd, { emissive: 0x3b82f6, emissiveIntensity: 0.45 }), 0.12, 0.08, 0.075, monitor);
box(0.65, 0.04, 0.01, std(0x86efac, { emissive: 0x22c55e, emissiveIntensity: 0.45 }), 0.0, -0.08, 0.075, monitor);

// keyboard, mug, papers
box(1.2, 0.05, 0.4, std(0x2f383f), 0.1, 1.13, 0.55, desk);
box(0.26, 0.05, 0.42, std(0x33414b), 0.78, 1.14, 0.62, desk).rotation.y = 0.12;
const mug = cyl(0.11, 0.13, 0.22, std(0xd9e2ea), -0.82, 1.2, 0.5, desk, 18);
box(0.22, 0.03, 0.3, std(C.paper), 0.95, 1.12, 0.18, desk).rotation.y = -0.18;
box(0.16, 0.16, 0.02, std(0x1f2937), 0.4, 1.13, 0.2, desk).rotation.x = -0.9;

// office chair
const officeChair = new THREE.Group();
officeChair.position.set(4.7, 0, 2.45);
scene.add(officeChair);
box(0.82, 0.15, 0.8, std(C.chairSeat), 0, 0.62, 0, officeChair);
box(0.82, 1.0, 0.14, std(C.chair), 0, 1.12, 0.38, officeChair);
box(0.1, 0.55, 0.1, std(C.dark), 0, 0.3, 0, officeChair);
cyl(0.36, 0.42, 0.08, std(C.dark), 0, 0.05, 0, officeChair, 18);
for (let i = 0; i < 5; i++) {
  const a = (i / 5) * Math.PI * 2;
  box(0.46, 0.06, 0.1, std(C.dark), Math.cos(a) * 0.26, 0.05, Math.sin(a) * 0.26, officeChair).rotation.y = -a;
}

/* ---------- props used by the agent's breaks ---------- */
// coffee corner against the right wall
const coffeeStation = new THREE.Group();
coffeeStation.position.set(7.95, 0, 2.85);
scene.add(coffeeStation);
box(1.0, 0.9, 0.86, std(C.woodDark, { roughness: 0.72 }), 0, 0.45, 0, coffeeStation);
box(1.06, 0.07, 0.92, std(C.wood, { roughness: 0.6 }), 0, 0.94, 0, coffeeStation);
box(0.52, 0.55, 0.44, std(0x2f383f, { roughness: 0.5 }), 0, 1.24, -0.16, coffeeStation);
box(0.4, 0.06, 0.34, std(0x8a99a3, { metalness: 0.35, roughness: 0.4 }), 0, 1.0, -0.16, coffeeStation);
box(0.3, 0.03, 0.12, std(0x4a565e), 0, 1.44, 0.02, coffeeStation);
const counterCup = cyl(0.05, 0.045, 0.1, std(0xf2f0e8, { roughness: 0.6 }), -0.33, 1.0, 0.12, coffeeStation, 12);

// prayer mat, shown only during the prayer routine
const prayerMat = new THREE.Group();
prayerMat.position.set(0.2, 0.02, 3.0);
scene.add(prayerMat);
box(1.9, 0.03, 2.9, std(0x1f6b52, { roughness: 1 }), 0, 0, 0, prayerMat);
box(1.66, 0.012, 2.66, std(0x2f8a68, { roughness: 1 }), 0, 0.018, 0, prayerMat);
box(1.1, 0.008, 0.6, std(0x256f58, { roughness: 1 }), 0, 0.026, 0.15, prayerMat);
prayerMat.visible = false;

/* ---------- gaming corner on the right wall ---------- */
const gameCorner = new THREE.Group();
gameCorner.position.set(8.63, 0, 1.42);
gameCorner.rotation.y = -Math.PI / 2;   // local +z looks into the room
scene.add(gameCorner);

// low media cabinet + console
box(2.05, 0.62, 0.52, std(0x2e373e, { roughness: 0.6 }), 0, 0.31, 0.22, gameCorner);
box(2.09, 0.05, 0.56, std(0x3d474f, { roughness: 0.45 }), 0, 0.64, 0.22, gameCorner);
box(0.92, 0.46, 0.02, std(0x21282e), 0, 0.33, 0.49, gameCorner);
box(0.66, 0.085, 0.38, std(0xf3f5f6, { roughness: 0.35 }), -0.35, 0.71, 0.22, gameCorner);
box(0.5, 0.014, 0.34, std(0x1f6feb, { emissive: 0x1f6feb, emissiveIntensity: 0.85 }), -0.35, 0.76, 0.22, gameCorner);
box(0.05, 0.035, 0.05, std(0x263038), 0.02, 0.73, 0.22, gameCorner);

// wall-mounted TV
box(2.62, 1.55, 0.11, std(0x111820, { roughness: 0.36 }), 0, 2.42, 0.07, gameCorner);
const tvTex = (() => {
  const c = document.createElement('canvas');
  c.width = 512; c.height = 288;
  const g = c.getContext('2d');
  for (let i = 0; i < 12; i++) {
    g.fillStyle = i % 2 ? '#2f7d4f' : '#368a58';
    g.fillRect(0, i * 24, 512, 24);
  }
  g.strokeStyle = 'rgba(255,255,255,.8)'; g.lineWidth = 4;
  g.strokeRect(26, 20, 460, 248);
  g.beginPath(); g.moveTo(256, 20); g.lineTo(256, 268); g.stroke();
  g.beginPath(); g.arc(256, 144, 50, 0, Math.PI * 2); g.stroke();
  g.strokeRect(26, 88, 62, 112);
  g.strokeRect(424, 88, 62, 112);
  const teamA = [[150, 90], [205, 150], [150, 210], [300, 110], [340, 190]];
  const teamB = [[400, 95], [365, 155], [415, 205], [250, 95], [225, 195]];
  for (const [x, y] of teamA) { g.fillStyle = '#f4f1e7'; g.beginPath(); g.arc(x, y, 8, 0, Math.PI * 2); g.fill(); }
  for (const [x, y] of teamB) { g.fillStyle = '#26303a'; g.beginPath(); g.arc(x, y, 8, 0, Math.PI * 2); g.fill(); }
  g.fillStyle = '#f4f1e7'; g.beginPath(); g.arc(300, 110, 5, 0, Math.PI * 2); g.fill();
  g.fillStyle = 'rgba(8,16,22,.78)'; g.fillRect(172, 8, 168, 34);
  g.fillStyle = '#fff'; g.font = 'bold 24px system-ui, sans-serif'; g.textAlign = 'center';
  g.fillText('2 - 1', 256, 34);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
})();
const tvMat = new THREE.MeshStandardMaterial({
  map: tvTex, emissive: 0xffffff, emissiveMap: tvTex,
  emissiveIntensity: 0.14, roughness: 0.32
});
const tvScreen = new THREE.Mesh(new THREE.PlaneGeometry(2.42, 1.36), tvMat);
tvScreen.position.set(0, 2.42, 0.13);
gameCorner.add(tvScreen);
box(2.26, 0.09, 0.26, std(0x2a333a, { roughness: 0.5 }), 0, 1.34, 0.14, gameCorner); // soundbar

const tvLight = new THREE.PointLight(0x86c8ff, 0, 9, 2);
tvLight.position.set(7.9, 2.4, 1.42);
scene.add(tvLight);

// low gaming chair, raised so the agent sits properly on it
const gamingChair = new THREE.Group();
gamingChair.position.set(7.42, 0, 1.42);
gamingChair.rotation.y = -Math.PI / 2;
scene.add(gamingChair);
box(0.9, 0.16, 0.82, std(0x2a3238, { roughness: 0.62 }), 0, 0.68, 0, gamingChair);
box(0.9, 1.02, 0.18, std(0x262e35, { roughness: 0.62 }), 0, 1.16, 0.35, gamingChair);
box(0.16, 1.06, 0.2, std(0xc4473c, { roughness: 0.66 }), -0.42, 1.16, 0.33, gamingChair); // side bolsters
box(0.16, 1.06, 0.2, std(0xc4473c, { roughness: 0.66 }), 0.42, 1.16, 0.33, gamingChair);
box(0.6, 0.16, 0.06, std(0xc4473c, { roughness: 0.7 }), 0, 1.32, 0.45, gamingChair);
box(0.48, 0.1, 0.05, std(0xc4473c, { roughness: 0.7 }), 0, 0.98, 0.45, gamingChair);
box(0.5, 0.2, 0.1, std(0x353f47, { roughness: 0.72 }), 0, 1.48, 0.34, gamingChair); // headrest
box(0.1, 0.6, 0.1, std(0x1c2328), 0, 0.32, 0, gamingChair);
cyl(0.4, 0.44, 0.08, std(0x1c2328), 0, 0.04, 0, gamingChair, 18);
for (let i = 0; i < 5; i++) {
  const a = (i / 5) * Math.PI * 2;
  box(0.44, 0.055, 0.1, std(0x1c2328), Math.cos(a) * 0.25, 0.04, Math.sin(a) * 0.25, gamingChair).rotation.y = -a;
}

/* ---------- the agent ---------- */
const worker = new THREE.Group();
worker.position.set(4.7, 0, 2.4);
worker.scale.set(1.22, 1.22, 1.22);
scene.add(worker);

const workerShadow = new THREE.Mesh(
  new THREE.PlaneGeometry(2.0, 1.7),
  new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false, opacity: 0.42 })
);
workerShadow.rotation.x = -Math.PI / 2;
workerShadow.position.set(4.7, 0.006, 2.4);
scene.add(workerShadow);

const denimMat = std(C.denim, { roughness: 0.93 });
const denimDarkMat = std(C.denimDark, { roughness: 0.94 });
const denimCuffMat = std(C.denimCuff, { roughness: 0.95 });
const shoeMat = std(C.shoe, { roughness: 0.72 });
const soleMat = std(C.shoeSole, { roughness: 0.6 });
const hoodieMat = std(C.hoodie, { roughness: 0.9 });
const hoodieDarkMat = std(C.hoodieDark, { roughness: 0.92 });
const hoodieLightMat = std(C.hoodieLight, { roughness: 0.9 });
const teeMat = std(C.tee, { roughness: 0.96 });
const navyMat = std(C.navy, { roughness: 0.82 });
const skinMat = std(C.skin, { roughness: 0.7 });
const hairMat = std(C.hairBrown, { roughness: 0.88 });
const hairLightMat = std(C.hairLight, { roughness: 0.88 });
const eyeWhiteMat = std(0xfbf8f1, { roughness: 0.32 });
const irisMat = std(0x5a3722, { roughness: 0.4 });

// pelvis on a hip pivot, with articulated legs so the agent can stand and walk
const hips = new THREE.Group();
hips.position.set(0, 0.80, 0.02);
worker.add(hips);
box(0.88, 0.34, 0.56, denimMat, 0, 0.02, 0.03, hips);
box(0.92, 0.17, 0.58, denimDarkMat, 0, 0.13, 0.03, hips); // waistband
box(0.94, 0.055, 0.6, std(0x2a3138, { roughness: 0.62 }), 0, 0.19, 0.03, hips); // belt
for (const bx of [-0.34, 0, 0.34]) box(0.06, 0.09, 0.02, std(0x2a3138), bx, 0.19, -0.265, hips); // loops
box(0.09, 0.24, 0.02, std(0x323b46), -0.3, -0.03, -0.272, hips).rotation.z = 0.16; // front pocket
box(0.09, 0.24, 0.02, std(0x323b46), 0.3, -0.03, -0.272, hips).rotation.z = -0.16;

function makeLeg(side) {
  const hip = new THREE.Group();
  hip.position.set(side * 0.24, -0.02, 0.04);
  hips.add(hip);
  capsule(0.155, 0.16, denimMat, 0, -0.23, 0, hip, 12);       // thigh
  box(0.02, 0.42, 0.02, std(0x353e49), side * 0.146, -0.23, -0.02, hip); // outer seam
  const knee = new THREE.Group();
  knee.position.set(0, -0.46, 0);
  hip.add(knee);
  capsule(0.132, 0.24, denimMat, 0, -0.25, 0, knee, 12);      // calf
  box(0.31, 0.135, 0.31, denimCuffMat, 0, -0.46, 0, knee);    // rolled cuff
  box(0.315, 0.03, 0.315, std(0x4a5563), 0, -0.405, 0, knee); // cuff stitch
  box(0.3, 0.16, 0.46, shoeMat, 0, -0.58, -0.06, knee);
  box(0.32, 0.06, 0.5, soleMat, 0, -0.66, -0.06, knee);
  box(0.325, 0.025, 0.505, std(0xd9cfae, { roughness: 0.7 }), 0, -0.695, -0.06, knee); // gum edge
  box(0.2, 0.05, 0.14, soleMat, 0, -0.55, -0.16, knee);       // toe cap
  box(0.035, 0.1, 0.4, navyMat, side * 0.152, -0.59, -0.02, knee); // side stripe
  for (let i = 0; i < 3; i++) {
    box(0.15, 0.02, 0.035, std(0xe3d6b4, { roughness: 0.8 }), 0, -0.545 + i * 0.045, -0.215 - i * 0.045, knee);
  }
  return { hip, knee };
}
const legL = makeLeg(-1);
const legR = makeLeg(1);

const torso = new THREE.Group();
torso.position.set(0, 0.18, 0);
hips.add(torso);

// orange hoodie over a white tee
box(0.9, 0.94, 0.52, hoodieMat, 0, 0.5, 0, torso);
box(0.96, 0.22, 0.54, hoodieMat, 0, 0.85, 0, torso);         // shoulder yoke
sphere(0.15, hoodieMat, -0.4, 0.88, 0, torso, 10);            // rounded shoulder caps
sphere(0.15, hoodieMat, 0.4, 0.88, 0, torso, 10);
box(0.94, 0.13, 0.56, hoodieDarkMat, 0, 0.05, 0, torso);     // ribbed hem
box(0.2, 0.02, 0.53, hoodieDarkMat, 0, 0.05, 0, torso);       // hem stitch
box(0.14, 0.16, 0.03, teeMat, 0, 0.86, -0.272, torso);       // tee through the open zip
box(0.28, 0.05, 0.04, teeMat, 0, 0.945, -0.266, torso);      // tee collar
box(0.3, 0.07, 0.035, teeMat, 0, 0.005, -0.28, torso);       // tee hem peeking out
box(0.032, 0.72, 0.03, navyMat, 0, 0.4, -0.276, torso);      // zip below the tee
box(0.024, 0.16, 0.03, navyMat, -0.085, 0.86, -0.276, torso);
box(0.024, 0.16, 0.03, navyMat, 0.085, 0.86, -0.276, torso);
box(0.05, 0.09, 0.035, std(0x2b3c5e, { metalness: 0.4, roughness: 0.4 }), 0, 0.79, -0.283, torso); // zip pull
// kangaroo pocket
box(0.54, 0.2, 0.045, hoodieDarkMat, 0, 0.17, -0.272, torso);
box(0.54, 0.02, 0.05, std(0xb85726), 0, 0.27, -0.274, torso);
box(0.2, 0.15, 0.035, hoodieDarkMat, -0.25, 0.17, -0.276, torso).rotation.z = 0.12;
box(0.2, 0.15, 0.035, hoodieDarkMat, 0.25, 0.17, -0.276, torso).rotation.z = -0.12;
// drawstrings with aglets
box(0.024, 0.27, 0.024, teeMat, -0.075, 0.66, -0.278, torso);
box(0.024, 0.31, 0.024, teeMat, 0.078, 0.64, -0.278, torso);
box(0.034, 0.055, 0.034, std(0x39434b, { metalness: 0.3 }), -0.075, 0.5, -0.278, torso);
box(0.034, 0.055, 0.034, std(0x39434b, { metalness: 0.3 }), 0.078, 0.46, -0.278, torso);
// sleeve seams
box(0.022, 0.4, 0.02, hoodieDarkMat, -0.445, 0.63, 0, torso);
box(0.022, 0.4, 0.02, hoodieDarkMat, 0.445, 0.63, 0, torso);

// hood bunched behind the neck
box(0.62, 0.28, 0.26, hoodieDarkMat, 0, 0.94, 0.19, torso);
box(0.5, 0.14, 0.2, hoodieMat, 0, 1.02, 0.08, torso);
box(0.4, 0.09, 0.18, navyMat, 0, 1.055, 0.05, torso);

const head = new THREE.Group();
head.position.set(0, 1.2, 0);
torso.add(head);

box(0.22, 0.24, 0.22, skinMat, 0, -0.13, -0.01, head);     // neck
box(0.23, 0.045, 0.235, std(0xd6a27c, { roughness: 0.85 }), 0, -0.015, -0.005, head); // collar shadow
const skull = sphere(0.3, skinMat, 0, 0.06, 0, head, 24);
skull.scale.set(1.02, 1.06, 0.99);
const jaw = sphere(0.22, skinMat, 0, -0.11, -0.03, head, 18);
jaw.scale.set(0.98, 0.82, 0.92);
const chin = sphere(0.1, skinMat, 0, -0.235, -0.14, head, 12);
chin.scale.set(1.25, 0.7, 0.95);

const earL = sphere(0.062, skinMat, -0.292, 0.035, 0.02, head, 12);
earL.scale.set(0.5, 1, 0.82);
sphere(0.032, std(0xd9a67f, { roughness: 0.8 }), -0.302, 0.035, 0.02, head, 8).scale.set(0.4, 1, 0.7);
const earR = sphere(0.062, skinMat, 0.292, 0.035, 0.02, head, 12);
earR.scale.set(0.5, 1, 0.82);
sphere(0.032, std(0xd9a67f, { roughness: 0.8 }), 0.302, 0.035, 0.02, head, 8).scale.set(0.4, 1, 0.7);

// big friendly eyes, all parts blink together
const eyeWhites = [];
for (const ex of [-0.115, 0.115]) {
  const white = sphere(0.09, eyeWhiteMat, ex, 0.1, -0.243, head, 14);
  white.scale.set(0.95, 1.02, 0.5);
  white.userData.baseY = 1.02;
  eyeWhites.push(white);
  const iris = sphere(0.041, irisMat, ex * 1.02, 0.097, -0.279, head, 12);
  iris.scale.set(1, 1, 0.58);
  iris.userData.baseY = 1;
  eyeWhites.push(iris);
  const pupil = sphere(0.018, std(0x1d1410, { roughness: 0.35 }), ex * 1.02, 0.095, -0.294, head, 8);
  pupil.userData.baseY = 1;
  eyeWhites.push(pupil);
  const spark = sphere(0.0095, eyeWhiteMat, ex * 1.02 + 0.013, 0.112, -0.301, head, 6);
  spark.userData.baseY = 1;
  eyeWhites.push(spark);
  const lid = box(0.155, 0.022, 0.05, std(0xe2b28c, { roughness: 0.8 }), ex * 1.04, 0.155, -0.242, head);
  lid.rotation.z = ex > 0 ? -0.06 : 0.06;
}
// eyebrows (a little expressive)
const browL = box(0.14, 0.034, 0.05, hairMat, -0.118, 0.178, -0.228, head);
browL.rotation.z = 0.1;
const browR = box(0.14, 0.034, 0.05, hairMat, 0.118, 0.178, -0.228, head);
browR.rotation.z = -0.1;

// nose + soft smile
const nose = sphere(0.052, skinMat, 0, -0.015, -0.278, head, 12);
nose.scale.set(0.85, 0.9, 0.9);
sphere(0.024, std(0xf7d2b4, { roughness: 0.7 }), 0, 0.0, -0.308, head, 8).scale.set(1, 0.8, 0.6);
const mouth = box(0.15, 0.038, 0.035, std(0x9d5850, { roughness: 0.65 }), 0, -0.14, -0.228, head);
for (const mx of [-0.083, 0.083]) {
  const corner = box(0.04, 0.03, 0.03, std(0x9d5850, { roughness: 0.65 }), mx, -0.132, -0.226, head);
  corner.rotation.z = mx < 0 ? 0.45 : -0.45;
}
sphere(0.05, std(0xc77c70, { roughness: 0.7 }), 0, -0.166, -0.222, head, 8).scale.set(1.1, 0.4, 0.35);
for (const bx of [-0.19, 0.19]) {
  const blush = sphere(0.045, std(0xe8a894, { roughness: 0.9 }), bx, -0.035, -0.232, head, 8);
  blush.scale.set(1, 0.7, 0.25);
}

// wavy brown hair: dome cap, side and back volume, swept quiff
const cap = new THREE.Mesh(
  new THREE.SphereGeometry(0.332, 24, 16, 0, Math.PI * 2, 0, Math.PI * 0.48),
  hairMat
);
cap.position.set(0, 0.15, 0.01);
cap.rotation.x = -0.12;
cap.castShadow = true;
cap.receiveShadow = true;
head.add(cap);

const sideHairL = sphere(0.13, hairMat, -0.27, 0.09, 0.02, head, 12);
sideHairL.scale.set(0.6, 1.05, 1.0);
const sideHairR = sphere(0.13, hairMat, 0.27, 0.09, 0.02, head, 12);
sideHairR.scale.set(0.6, 1.05, 1.0);
const backHair = sphere(0.27, hairMat, 0, 0.05, 0.12, head, 16);
backHair.scale.set(1.0, 0.95, 0.85);
box(0.36, 0.16, 0.12, hairMat, 0, -0.16, 0.24, head);      // nape

const lockA = sphere(0.14, hairLightMat, -0.11, 0.42, -0.11, head, 12);
lockA.scale.set(1.3, 0.82, 1.0); lockA.rotation.z = 0.22;
const lockB = sphere(0.12, hairMat, 0.14, 0.41, -0.09, head, 12);
lockB.scale.set(1.15, 0.85, 1.0); lockB.rotation.z = -0.28;
const lockC = sphere(0.11, hairLightMat, 0.0, 0.48, -0.02, head, 12);
lockC.scale.set(1.5, 0.62, 1.1);
const lockD = sphere(0.09, hairMat, -0.2, 0.36, -0.05, head, 10);
lockD.scale.set(1.2, 0.7, 1.0); lockD.rotation.z = 0.5;
const lockE = sphere(0.085, hairMat, 0.22, 0.37, -0.02, head, 10);
lockE.scale.set(1.1, 0.7, 1.0); lockE.rotation.z = -0.45;
box(0.05, 0.13, 0.09, hairMat, -0.278, 0.03, -0.03, head); // sideburns
box(0.05, 0.13, 0.09, hairMat, 0.278, 0.03, -0.03, head);

// gaming headset, shown only while he plays
const headphones = new THREE.Group();
headphones.rotation.x = -0.06;
head.add(headphones);
const cupMat = std(0x1d242b, { roughness: 0.45, metalness: 0.15 });
for (const side of [-1, 1]) {
  box(0.1, 0.23, 0.23, cupMat, side * 0.345, 0.01, 0, headphones);
  box(0.115, 0.25, 0.25, std(0xc4473c, { roughness: 0.55 }), side * 0.35, 0.01, 0.005, headphones);
  box(0.02, 0.07, 0.035, std(0x8ef0c0, { emissive: 0x34d399, emissiveIntensity: 0.8 }), side * 0.4, -0.08, 0.07, headphones);
  box(0.03, 0.05, 0.03, std(0x8a6a4a, { metalness: 0.4, roughness: 0.4 }), side * 0.31, 0.21, 0, headphones);
}
const band = new THREE.Mesh(new THREE.TorusGeometry(0.345, 0.038, 8, 24, Math.PI), std(0x1d242b, { roughness: 0.45 }));
band.position.set(0, 0.07, 0);
band.castShadow = true;
headphones.add(band);
box(0.1, 0.035, 0.05, std(0x2a323a), 0, 0.4, -0.02, headphones); // boom mic
box(0.035, 0.14, 0.035, std(0x2a323a), -0.06, 0.34, -0.03, headphones).rotation.z = 0.3;
sphere(0.028, std(0x14191e, { roughness: 0.5 }), -0.1, 0.27, -0.05, headphones, 8);
headphones.visible = false;

function makeArm(side) {
  const shoulder = new THREE.Group();
  shoulder.position.set(side * 0.54, 0.92, 0);
  torso.add(shoulder);
  capsule(0.108, 0.32, hoodieMat, 0, -0.26, 0, shoulder, 12);   // upper arm
  box(0.2, 0.09, 0.21, hoodieDarkMat, 0, -0.52, 0, shoulder);  // sleeve cuff
  const elbow = new THREE.Group();
  elbow.position.set(0, -0.55, 0);
  shoulder.add(elbow);
  capsule(0.092, 0.15, hoodieMat, 0, -0.16, 0, elbow, 12);     // forearm
  box(0.19, 0.1, 0.2, hoodieDarkMat, 0, -0.34, 0, elbow);      // forearm cuff
  const hand = new THREE.Group();
  hand.position.set(0, -0.47, -0.01);
  elbow.add(hand);
  box(0.17, 0.18, 0.15, skinMat, 0, 0, 0, hand);               // hand
  box(0.15, 0.06, 0.13, skinMat, 0, -0.1, 0, hand);            // fingers
  box(0.045, 0.11, 0.09, skinMat, side * 0.1, -0.02, -0.01, hand).rotation.z = side * -0.5; // thumb
  box(0.16, 0.022, 0.02, std(0xd8a57e, { roughness: 0.8 }), 0, -0.07, -0.07, hand); // finger line
  if (side < 0) {
    // simple wristwatch on the left arm
    box(0.2, 0.06, 0.21, std(0x2c3540, { roughness: 0.5 }), 0, -0.37, 0, elbow);
    box(0.12, 0.02, 0.12, std(0xd7dde2, { metalness: 0.3, roughness: 0.4 }), 0, -0.34, -0.1, elbow);
  }
  return { shoulder, elbow, hand };
}
const armR = makeArm(1);
const armL = makeArm(-1);

// cup held in the right hand during coffee breaks
const coffeeCup = new THREE.Group();
coffeeCup.position.set(0, -0.03, -0.13);
armR.hand.add(coffeeCup);
cyl(0.062, 0.05, 0.13, std(0xf4f1e7, { roughness: 0.55 }), 0, 0, 0, coffeeCup, 16);
cyl(0.066, 0.066, 0.055, std(0xb06a3c, { roughness: 0.85 }), 0, -0.01, 0, coffeeCup, 16); // kraft sleeve
cyl(0.054, 0.054, 0.012, std(0x6b3f22, { roughness: 0.8 }), 0, 0.066, 0, coffeeCup, 16);
box(0.03, 0.07, 0.03, std(0xf4f1e7, { roughness: 0.55 }), 0.072, -0.005, 0, coffeeCup);
coffeeCup.visible = false;

// phone in the left hand (coffee + scrolling)
const phoneTex = (() => {
  const c = document.createElement('canvas');
  c.width = 128; c.height = 232;
  const g = c.getContext('2d');
  g.fillStyle = '#0d1620'; g.fillRect(0, 0, 128, 232);
  g.fillStyle = '#152232'; g.fillRect(6, 6, 116, 220);
  g.fillStyle = '#0f766e'; g.fillRect(6, 6, 116, 26);
  g.fillStyle = '#e7f5f2'; g.font = 'bold 13px system-ui, sans-serif'; g.textAlign = 'center';
  g.fillText('Messages', 64, 24);
  g.fillStyle = '#25405a'; g.fillRect(12, 44, 76, 30);
  g.fillStyle = '#2a6f97'; g.fillRect(44, 84, 72, 34);
  g.fillStyle = '#25405a'; g.fillRect(12, 128, 64, 26);
  g.fillStyle = '#2a6f97'; g.fillRect(52, 164, 64, 30);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
})();
const phone = new THREE.Group();
phone.position.set(0.01, -0.05, -0.14);
phone.rotation.set(-0.72, 0.1, 0.08);
armL.hand.add(phone);
box(0.235, 0.43, 0.038, std(0x1b232b, { roughness: 0.42, metalness: 0.15 }), 0, 0, 0, phone);
const phoneMat = new THREE.MeshStandardMaterial({
  map: phoneTex, emissive: 0xffffff, emissiveMap: phoneTex,
  emissiveIntensity: 0.9, roughness: 0.3
});
const phoneScreen = new THREE.Mesh(new THREE.PlaneGeometry(0.2, 0.375), phoneMat);
phoneScreen.position.set(0, 0, 0.021);
phone.add(phoneScreen);
phone.visible = false;

// game controller in the right hand
const controller = new THREE.Group();
controller.position.set(0.01, -0.04, -0.18);
armR.hand.add(controller);
box(0.42, 0.1, 0.19, std(0x222b33, { roughness: 0.48 }), 0, 0, 0, controller);
box(0.12, 0.18, 0.16, std(0x222b33, { roughness: 0.48 }), -0.22, -0.06, 0.01, controller).rotation.z = 0.42;
box(0.12, 0.18, 0.16, std(0x222b33, { roughness: 0.48 }), 0.22, -0.06, 0.01, controller).rotation.z = -0.42;
box(0.44, 0.03, 0.2, std(0x1a2127, { roughness: 0.6 }), 0, -0.06, 0, controller); // underside
box(0.2, 0.025, 0.06, std(0x7dd3fc, { emissive: 0x0ea5e9, emissiveIntensity: 0.9 }), 0, 0.055, 0.04, controller); // light bar
sphere(0.045, std(0x11181e), -0.1, 0.06, 0.06, controller, 10).scale.set(1, 0.5, 1);
sphere(0.045, std(0x11181e), 0.04, 0.06, 0.06, controller, 10).scale.set(1, 0.5, 1);
for (const [bx, col] of [[0.12, 0x7dd3fc], [0.17, 0xf4a261], [0.12, 0x86efac], [0.07, 0xe879a0]]) {
  sphere(0.02, std(col, { emissive: col, emissiveIntensity: 0.65 }), bx, 0.062, 0.07, controller, 8);
}
box(0.06, 0.022, 0.06, std(0x3a4650), -0.03, 0.06, 0.055, controller);
controller.visible = false;

/* ---------- camera orbit ---------- */
let dragging = false, lastX = 0, lastY = 0;
canvas.addEventListener('pointerdown', (e) => {
  dragging = true; lastX = e.clientX; lastY = e.clientY; canvas.setPointerCapture(e.pointerId);
});
canvas.addEventListener('pointermove', (e) => {
  if (!dragging) return;
  theta -= (e.clientX - lastX) * 0.005;
  phi = Math.min(1.32, Math.max(0.38, phi - (e.clientY - lastY) * 0.004));
  lastX = e.clientX; lastY = e.clientY;
  updateCamera();
});
canvas.addEventListener('pointerup', (e) => { dragging = false; });
canvas.addEventListener('wheel', (e) => {
  e.preventDefault();
  userZoom = Math.min(1.9, Math.max(0.7, userZoom * (1 - e.deltaY * 0.0012)));
  updateCamera();
}, { passive: false });

function resetView() {
  theta = -0.74;
  phi = 0.98;
  userZoom = 1.0;
  updateCamera();
}
canvas.addEventListener('dblclick', resetView);
document.getElementById('resetViewBtn').addEventListener('click', resetView);

/* ---------- animation ---------- */
let state = 'idle';       // idle | thinking | speaking | refused
let talking = false;
let poseUntil = 0;        // keep the turn/wave pose visible for at least this long
let time = 0;
const clock = new THREE.Clock();
const headAnchor = new THREE.Object3D();
headAnchor.position.set(0, 0.86, 0);
head.add(headAnchor);

// Body rig constants. The agent is seated at the desk by default and can get up
// for a coffee, a PlayStation session, or the prayer at its real time.
const SEAT_Y = 0.80, STAND_Y = 1.15;
const SEAT_HIP = 1.34, SEAT_KNEE = -1.34;
const HOME = { x: 4.7, z: 2.4 };
const STAND_HOME = { x: 4.7, z: 3.32 };
const COFFEE_SPOT = { x: 7.16, z: 3.5, face: -0.72 };
const PRAY_SPOT = { x: 0.2, z: 3.98, face: 0 };
const GAME_SPOT = { x: 7.42, z: 1.42, face: -Math.PI / 2 };
const GAME_NEAR = { x: 7.3, z: 1.72 };
const GAME_DOOR = { x: 7.02, z: 2.05 };
const GAME_BACK = { x: 7.02, z: 3.42 };
const WALK_SPEED = 2.35;
const COFFEE_DURATION = 180;   // 3 minutes sitting with the cup and the phone
const GAME_DURATION = 120;     // 2 minutes on the PlayStation
const PRAYER_WINDOW = 40;      // minutes after the adhan
const X_AXIS = new THREE.Vector3(1, 0, 0);

/* ---------- real prayer times for Algiers ---------- */
const ALGIERS = { lat: 36.7538, lng: 3.0588, tz: 1 };
const PRAYER_NAMES = ['Fajr', 'Dhuhr', 'Asr', 'Maghrib', 'Isha'];
const prayedToday = new Set();

function fix360(v) { return ((v % 360) + 360) % 360; }
function fix24(v) { return ((v % 24) + 24) % 24; }
function toRad(d) { return d * Math.PI / 180; }
function toDeg(r) { return r * 180 / Math.PI; }
function julianDate(y, m, d) {
  if (m <= 2) { y -= 1; m += 12; }
  const A = Math.floor(y / 100);
  const B = 2 - A + Math.floor(A / 4);
  return Math.floor(365.25 * (y + 4716)) + Math.floor(30.6001 * (m + 1)) + d + B - 1524.5;
}
function sunAt(jd) {
  const D = jd - 2451545.0;
  const g = toRad(fix360(357.529 + 0.98560028 * D));
  const q = fix360(280.459 + 0.98564736 * D);
  const L = toRad(fix360(q + 1.915 * Math.sin(g) + 0.020 * Math.sin(2 * g)));
  const e = toRad(23.439 - 0.00000036 * D);
  const RA = fix24(Math.atan2(Math.cos(e) * Math.sin(L), Math.cos(L)) * 12 / Math.PI);
  const decl = Math.asin(Math.sin(e) * Math.sin(L)); // radians
  return { decl, eqt: q / 15 - RA };
}
function hourAngle(altDeg, latDeg, declRad) {
  const cosH = (Math.sin(toRad(altDeg)) - Math.sin(toRad(latDeg)) * Math.sin(declRad))
    / (Math.cos(toRad(latDeg)) * Math.cos(declRad));
  if (cosH > 1 || cosH < -1) return NaN;
  return toDeg(Math.acos(cosH)) / 15;
}
function prayerTimes(y, m, d) {
  const jd = julianDate(y, m, d) - ALGIERS.lng / (15 * 24);
  const s = sunAt(jd);
  const noon = fix24(12 + ALGIERS.tz - ALGIERS.lng / 15 - s.eqt);
  const asrAlt = toDeg(Math.atan(1 / (1 + Math.tan(Math.abs(toRad(ALGIERS.lat) - s.decl)))));
  return {
    Fajr: noon - hourAngle(-18, ALGIERS.lat, s.decl),
    Dhuhr: noon,
    Asr: noon + hourAngle(asrAlt, ALGIERS.lat, s.decl),
    Maghrib: noon + hourAngle(-0.833, ALGIERS.lat, s.decl),
    Isha: noon + hourAngle(-17, ALGIERS.lat, s.decl)
  };
}
function algiersNow() {
  const shifted = new Date(Date.now() + ALGIERS.tz * 3600 * 1000);
  return {
    y: shifted.getUTCFullYear(),
    m: shifted.getUTCMonth() + 1,
    d: shifted.getUTCDate(),
    minutes: shifted.getUTCHours() * 60 + shifted.getUTCMinutes() + shifted.getUTCSeconds() / 60
  };
}
function prayerKey(now, name) { return now.y + '-' + now.m + '-' + now.d + ':' + name; }
function formatPrayerTime(h) {
  if (!isFinite(h)) return '—';
  const mins = Math.round(h * 60);
  const hh = Math.floor(mins / 60) % 24;
  return String(hh).padStart(2, '0') + ':' + String(mins % 60).padStart(2, '0');
}
function prayerState() {
  const now = algiersNow();
  const times = prayerTimes(now.y, now.m, now.d);
  const nowH = now.minutes / 60;
  const windowH = PRAYER_WINDOW / 60;
  let active = null;
  for (const name of PRAYER_NAMES) {
    const start = times[name];
    if (isFinite(start) && nowH >= start - 0.5 / 60 && nowH <= start + windowH) {
      active = { name, start };
      break;
    }
  }
  let next = null;
  for (const name of PRAYER_NAMES) {
    if (isFinite(times[name]) && times[name] > nowH) { next = { name, start: times[name] }; break; }
  }
  if (!next) {
    const t = new Date(Date.UTC(now.y, now.m - 1, now.d + 1));
    const tt = prayerTimes(t.getUTCFullYear(), t.getUTCMonth() + 1, t.getUTCDate());
    next = { name: 'Fajr', start: tt.Fajr, tomorrow: true };
  }
  return { now, times, active, next };
}

let mode = 'seated';      // seated | rise | walk | sit | act
let routine = null;       // { i, t, steps }
let routineTimer = null;
let walkTarget = null;
let walkSpeed = WALK_SPEED;
let walkPhase = 0;
let bodyYawTgt = 0;
let twistTgt = 0;
let paused = false;
let carryingCup = false;
let breakTurn = 0;
let pendingPrayer = false;
let autoEnabled = true;

const cur = {
  hipY: SEAT_Y, hipL: SEAT_HIP, hipR: SEAT_HIP, kneeL: SEAT_KNEE, kneeR: SEAT_KNEE,
  pitch: -0.3, roll: 0,
  aLx: 0.45, aLz: 0.03, eLx: 0.25, eLz: 0,
  aRx: 0.45, aRz: -0.03, eRx: 0.25, eRz: 0,
  headX: 0.15, headY: 0
};
const tgt = { ...cur };

function angleDelta(from, to) {
  let d = (to - from + Math.PI) % (Math.PI * 2);
  if (d < 0) d += Math.PI * 2;
  return d - Math.PI;
}
function faceYaw() {
  const dx = camera.position.x - worker.position.x;
  const dz = camera.position.z - worker.position.z;
  return angleDelta(worker.rotation.y, Math.atan2(-dx, -dz));
}
function clamp01(v) { return Math.max(0, Math.min(1, v)); }
function smooth(t) { t = clamp01(t); return t * t * (3 - 2 * t); }
function mix(a, b, t) { return a + (b - a) * t; }
function assign(o) { Object.assign(tgt, o); }

function standPose() {
  return {
    hipY: STAND_Y, hipL: 0, hipR: 0, kneeL: -0.12, kneeR: -0.12,
    pitch: 0, roll: 0,
    aLx: 0.04, aLz: 0.05, eLx: -0.12, eLz: 0,
    aRx: 0.04, aRz: -0.05, eRx: -0.12, eRz: 0,
    headX: 0, headY: 0
  };
}

function seatedBase() {
  assign({
    hipY: SEAT_Y, hipL: SEAT_HIP, hipR: SEAT_HIP, kneeL: SEAT_KNEE, kneeR: SEAT_KNEE,
    pitch: -0.3, roll: 0, headX: 0.15, headY: 0,
    aLx: 0.45, aLz: 0.03, eLx: 0.25 + Math.sin(time * 9) * 0.1, eLz: 0,
    aRx: 0.45, aRz: -0.03, eRx: 0.25 - Math.sin(time * 9) * 0.1, eRz: 0
  });
  if (state === 'thinking') {
    assign({ aRx: 0.62, aRz: 0.2, eRx: 1.95, eRz: 0, headX: 0.24, headY: 0.07, pitch: -0.2 });
    tgt.eLx += Math.sin(time * 18) * 0.16;
  } else if (state === 'speaking') {
    assign({ aRx: -0.15, aRz: 1.78 + Math.sin(time * 8.5) * 0.24,
      eRx: -0.2, eRz: 0.8 + Math.sin(time * 8.5) * 0.2,
      aLx: 0.45, aLz: 0.03, eLx: 0.25, headX: 0.08, pitch: -0.1 });
  } else if (state === 'refused') {
    assign({ aRx: 1.2, aRz: 0.5, eRx: 1.35, eRz: 0, aLx: 1.2, aLz: -0.5, eLx: 1.35, eLz: 0,
      headX: 0.02, pitch: -0.05 });
  }
}

function update(dt) {
  time += dt;

  if (routine) updateRoutine(dt);

  if (mode === 'seated') {
    if (!routine) seatedBase();
    twistTgt = state === 'speaking' || state === 'refused'
      ? faceYaw()
      : (state === 'thinking' ? 0.16 : 0);
    bodyYawTgt = 0;
    worker.position.x += (HOME.x - worker.position.x) * Math.min(1, dt * 8);
    worker.position.z += (HOME.z - worker.position.z) * Math.min(1, dt * 8);
  } else if (mode === 'walk' || mode === 'rise' || mode === 'sit') {
    twistTgt = 0;
  } else if (mode === 'act') {
    twistTgt = Math.sin(time * 0.5) * 0.05;
  }

  worker.rotation.y += angleDelta(worker.rotation.y, bodyYawTgt) * Math.min(1, dt * 7);
  torso.rotation.y += angleDelta(torso.rotation.y, twistTgt) * Math.min(1, dt * 4.2);
  if (mode === 'seated') {
    // the office chair swivels with him so its back stays behind his back
    officeChair.rotation.y += angleDelta(officeChair.rotation.y, torso.rotation.y) * Math.min(1, dt * 3.2);
  }

  const k = Math.min(1, dt * 12);
  for (const key in cur) cur[key] += (tgt[key] - cur[key]) * k;

  hips.position.y = cur.hipY;
  legL.hip.rotation.x = cur.hipL;
  legR.hip.rotation.x = cur.hipR;
  legL.knee.rotation.x = cur.kneeL;
  legR.knee.rotation.x = cur.kneeR;
  torso.rotation.x = cur.pitch;
  torso.rotation.z = cur.roll;
  armL.shoulder.rotation.x = cur.aLx;
  armL.shoulder.rotation.z = cur.aLz;
  armL.elbow.rotation.x = cur.eLx;
  armL.elbow.rotation.z = cur.eLz;
  armR.shoulder.rotation.x = cur.aRx;
  armR.shoulder.rotation.z = cur.aRz;
  armR.elbow.rotation.x = cur.eRx;
  armR.elbow.rotation.z = cur.eRz;

  head.rotation.x = cur.headX + (mode === 'seated' ? Math.sin(time * 1.4) * 0.02 : 0);
  head.rotation.y = cur.headY + (mode === 'seated' ? Math.sin(time * 1.1) * 0.04 : 0);

  const mouthOpen = talking ? (0.5 + Math.abs(Math.sin(time * 17)) * 1.8) : 0.4;
  mouth.scale.y += (mouthOpen - mouth.scale.y) * Math.min(1, dt * 14);
  torso.position.y = 0.18 + Math.sin(time * 1.6) * 0.006;

  screenMat.emissiveIntensity = state === 'thinking'
    ? 0.75 + Math.sin(time * 10) * 0.35
    : 0.5 + Math.sin(time * 2) * 0.06;

  const blink = (time % 4.7) > 4.56 ? 0.08 : 1;
  for (const eye of eyeWhites) {
    const baseY = eye.userData.baseY || 1;
    eye.scale.y += (baseY * blink - eye.scale.y) * Math.min(1, dt * 24);
  }

  // expressive eyebrows + soft contact shadow under the agent
  const browLift = state === 'thinking' ? 0.012 : 0;
  browL.position.y = 0.178 + browLift + Math.sin(time * 1.3) * 0.002;
  browR.position.y = 0.178 + browLift + Math.sin(time * 1.3 + 0.4) * 0.002;
  workerShadow.position.set(worker.position.x, 0.006, worker.position.z);
  const shadowScale = mode === 'seated' ? 0.92 : (mode === 'act' && routine && routine.kind === 'coffee' ? 0.94 : 1);
  workerShadow.scale.set(shadowScale, shadowScale, 1);

  // keep the cup upright in the hand, whatever the arm is doing
  if (coffeeCup.visible) {
    const cupTilt = -(cur.aRx + cur.eRx);
    coffeeCup.rotation.x = cupTilt;
    coffeeCup.position.set(0, 0, -0.1).applyAxisAngle(X_AXIS, cupTilt);
  }
  // keep the phone screen turned toward his face
  if (phone.visible) {
    phone.rotation.x = -0.72 - (cur.aLx + cur.eLx);
  }
  if (controller.visible) {
    controller.rotation.x = -0.55 - (cur.aRx + cur.eRx);
  }
  if (!routine || routine.steps[routine.i].type !== 'play') {
    tvMat.emissiveIntensity += (0.12 - tvMat.emissiveIntensity) * Math.min(1, dt * 2.5);
    tvLight.intensity += (0 - tvLight.intensity) * Math.min(1, dt * 3);
  }
}

/* ---------- idle routine: coffee, PlayStation, prayer at its real time ---------- */
function walkStep(dt, speed) {
  const dx = walkTarget.x - worker.position.x;
  const dz = walkTarget.z - worker.position.z;
  const dist = Math.hypot(dx, dz);
  if (dist < 0.07) return true;
  const step = Math.min(dist, speed * dt);
  worker.position.x += (dx / dist) * step;
  worker.position.z += (dz / dist) * step;
  bodyYawTgt = Math.atan2(-dx, -dz);

  walkPhase += dt * 8.6 * (speed / WALK_SPEED);
  const s = Math.sin(walkPhase);
  assign({
    hipY: STAND_Y + Math.abs(Math.cos(walkPhase)) * 0.035 - 0.018,
    hipL: 0.08 + s * 0.5,
    hipR: 0.08 - s * 0.5,
    kneeL: -0.18 - Math.max(0, Math.sin(walkPhase + 0.7)) * 0.55,
    kneeR: -0.18 - Math.max(0, Math.sin(walkPhase + 0.7 + Math.PI)) * 0.55,
    pitch: -0.05, roll: Math.sin(walkPhase) * 0.025,
    aLx: 0.05 - s * 0.42, aLz: 0.05, eLx: -0.25, eLz: 0,
    aRx: carryingCup ? 0.52 : 0.05 + s * 0.42,
    aRz: carryingCup ? -0.14 : -0.05,
    eRx: carryingCup ? 1.32 : -0.25, eRz: 0,
    headX: carryingCup ? 0.05 : 0.02, headY: 0
  });
  return false;
}

function buildRoutine(kind) {
  if (kind === 'pray') {
    return [
      { type: 'rise', dur: 1.15 },
      { type: 'walk', to: PRAY_SPOT, face: PRAY_SPOT.face, speed: WALK_SPEED },
      { type: 'pray', dur: 30.5 },
      { type: 'walk', to: STAND_HOME, face: 0, speed: WALK_SPEED },
      { type: 'sit', dur: 1.15 }
    ];
  }
  if (kind === 'play') {
    return [
      { type: 'rise', dur: 1.15 },
      { type: 'walk', to: GAME_BACK, face: GAME_SPOT.face, speed: WALK_SPEED },
      { type: 'walk', to: GAME_DOOR, face: GAME_SPOT.face, speed: WALK_SPEED },
      { type: 'walk', to: GAME_NEAR, face: GAME_SPOT.face, speed: WALK_SPEED },
      { type: 'walk', to: GAME_SPOT, face: GAME_SPOT.face, speed: WALK_SPEED },
      { type: 'play', dur: GAME_DURATION },
      { type: 'walk', to: GAME_NEAR, face: Math.PI / 2, speed: WALK_SPEED },
      { type: 'walk', to: GAME_DOOR, face: Math.PI, speed: WALK_SPEED },
      { type: 'walk', to: GAME_BACK, face: Math.PI, speed: WALK_SPEED },
      { type: 'walk', to: STAND_HOME, face: 0, speed: WALK_SPEED },
      { type: 'sit', dur: 1.15 }
    ];
  }
  return [
    { type: 'rise', dur: 1.15 },
    { type: 'walk', to: COFFEE_SPOT, face: COFFEE_SPOT.face, speed: WALK_SPEED },
    { type: 'takeCup', dur: 2.1 },
    { type: 'walk', to: STAND_HOME, face: 0, speed: WALK_SPEED },
    { type: 'sit', dur: 1.15 },
    { type: 'coffeeSit', dur: COFFEE_DURATION },
    { type: 'rise', dur: 1.15 },
    { type: 'walk', to: COFFEE_SPOT, face: COFFEE_SPOT.face, speed: WALK_SPEED },
    { type: 'returnCup', dur: 1.5 },
    { type: 'walk', to: STAND_HOME, face: 0, speed: WALK_SPEED },
    { type: 'sit', dur: 1.15 }
  ];
}

function activityLabel(type) {
  if (type === 'pray') return 'Praying';
  if (type === 'play') return 'Gaming';
  if (type === 'coffee' || type === 'coffeeSit' || type === 'takeCup' || type === 'returnCup') return 'Coffee break';
  return 'On a break';
}

function startRoutine(kind = 'coffee') {
  if (routine || state !== 'idle' || mode !== 'seated') return;
  setBubble('', false);
  routine = { i: 0, t: 0, kind, steps: buildRoutine(kind) };
  statusBadge.textContent = kind === 'pray' ? 'Praying' : kind === 'play' ? 'Gaming' : 'Coffee break';
  statusBadge.className = 'badge';
  enterStep(routine.steps[0]);
}

function startBreak() {
  const ps = prayerState();
  if (ps.active && !prayedToday.has(prayerKey(ps.now, ps.active.name))) {
    prayedToday.add(prayerKey(ps.now, ps.active.name));
    updatePrayerChip();
    startRoutine('pray');
    return;
  }
  startRoutine(breakTurn % 2 === 0 ? 'coffee' : 'play');
  breakTurn += 1;
}

function endRoutine() {
  routine = null;
  mode = 'seated';
  bodyYawTgt = 0;
  twistTgt = 0;
  carryingCup = false;
  worker.position.set(HOME.x, 0, HOME.z);
  prayerMat.visible = false;
  coffeeCup.visible = false;
  counterCup.visible = true;
  phone.visible = false;
  controller.visible = false;
  headphones.visible = false;
  tvMat.emissiveIntensity = 0.12;
  tvLight.intensity = 0;
  if (pendingPrayer && state === 'idle') {
    pendingPrayer = false;
    startRoutine('pray');
    return;
  }
  if (state === 'idle') {
    statusBadge.textContent = 'Ready';
    statusBadge.className = 'badge';
    scheduleRoutine(15000);
  }
}

function nextStep() {
  if (!routine) return;
  routine.i += 1;
  routine.t = 0;
  const step = routine.steps[routine.i];
  if (!step) { endRoutine(); return; }
  enterStep(step);
}

function enterStep(step) {
  if (step.type === 'walk') {
    mode = 'walk';
    walkTarget = step.to;
    walkSpeed = step.speed || WALK_SPEED;
    if (step.face != null) bodyYawTgt = step.face;
  } else if (step.type === 'rise') {
    mode = 'rise';
    bodyYawTgt = 0;
  } else if (step.type === 'sit') {
    mode = 'sit';
    bodyYawTgt = 0;
  } else {
    mode = 'act';
    if (step.face != null) bodyYawTgt = step.face;
    if (step.type === 'pray') prayerMat.visible = true;
    if (step.type === 'coffeeSit') { coffeeCup.visible = true; phone.visible = true; counterCup.visible = false; }
    if (step.type === 'play') { controller.visible = true; phone.visible = false; coffeeCup.visible = false; }
  }
  if (state === 'idle') statusBadge.textContent = activityLabel(step.type);
}

function updateRoutine(dt) {
  if (!routine) return;
  const step = routine.steps[routine.i];
  if (!step) { endRoutine(); return; }
  routine.t += dt;
  const t = routine.t;

  if (step.type === 'rise') {
    const p = smooth(t / step.dur);
    worker.position.x = HOME.x;
    worker.position.z = mix(HOME.z, STAND_HOME.z, p);
    assign({
      ...standPose(),
      hipY: mix(SEAT_Y, STAND_Y, p),
      hipL: mix(SEAT_HIP, 0, p), hipR: mix(SEAT_HIP, 0, p),
      kneeL: mix(SEAT_KNEE, 0, p), kneeR: mix(SEAT_KNEE, 0, p),
      aLx: mix(0.45, 0.04, p), eLx: mix(0.25, -0.12, p),
      aRx: mix(0.45, 0.04, p), eRx: mix(0.25, -0.12, p),
      headX: mix(0.15, 0, p), pitch: mix(-0.3, 0, p)
    });
    if (p >= 1) nextStep();
  } else if (step.type === 'walk') {
    if (walkStep(dt, walkSpeed)) {
      worker.position.x = step.to.x;
      worker.position.z = step.to.z;
      if (step.face != null) bodyYawTgt = step.face;
      nextStep();
    }
  } else if (step.type === 'takeCup') {
    takeCupPose(t, step.dur);
    if (t >= step.dur) {
      carryingCup = true;
      coffeeCup.visible = true;
      counterCup.visible = false;
      nextStep();
    }
  } else if (step.type === 'coffeeSit') {
    coffeeSitPose(t, step.dur);
    if (t >= step.dur) { phone.visible = false; nextStep(); }
  } else if (step.type === 'returnCup') {
    returnCupPose(t, step.dur);
    if (t >= step.dur) {
      carryingCup = false;
      coffeeCup.visible = false;
      counterCup.visible = true;
      nextStep();
    }
  } else if (step.type === 'pray') {
    prayPose(t, step.dur);
    if (t >= step.dur) { prayerMat.visible = false; nextStep(); }
  } else if (step.type === 'play') {
    playPose(t, step.dur);
    if (t >= step.dur) {
      controller.visible = false;
      headphones.visible = false;
      tvMat.emissiveIntensity = 0.12;
      tvLight.intensity = 0;
      nextStep();
    }
  } else if (step.type === 'sit') {
    const p = smooth(t / step.dur);
    worker.position.x = HOME.x;
    worker.position.z = mix(STAND_HOME.z, HOME.z, p);
    assign({
      ...standPose(),
      hipY: mix(STAND_Y, SEAT_Y, p),
      hipL: mix(0, SEAT_HIP, p), hipR: mix(0, SEAT_HIP, p),
      kneeL: mix(0, SEAT_KNEE, p), kneeR: mix(0, SEAT_KNEE, p),
      aLx: mix(0.04, 0.45, p), eLx: mix(-0.12, 0.25, p),
      aRx: mix(0.04, 0.45, p), eRx: mix(-0.12, 0.25, p),
      headX: mix(0, 0.15, p), pitch: mix(0, -0.3, p)
    });
    if (p >= 1) {
      if (routine && routine.i < routine.steps.length - 1) nextStep();
      else endRoutine();
    }
  }
}

function interruptRoutine() {
  clearTimeout(routineTimer);
  prayerMat.visible = false;
  coffeeCup.visible = false;
  counterCup.visible = true;
  phone.visible = false;
  controller.visible = false;
  headphones.visible = false;
  tvMat.emissiveIntensity = 0.12;
  tvLight.intensity = 0;
  carryingCup = false;
  if (!routine) return;
  if (mode === 'seated') { routine = null; return; }
  // Hurry back to the desk, then sit down as if nothing happened.
  routine = {
    i: 0, t: 0, kind: 'return',
    steps: [
      { type: 'walk', to: STAND_HOME, face: 0, speed: 4.6 },
      { type: 'sit', dur: 0.85 }
    ]
  };
  enterStep(routine.steps[0]);
}

function prayPose(t, dur) {
  const key = (t0, o) => ({ t: t0, pose: Object.assign(standPose(), { headX: 0.06 }, o) });
  const qiyam = { aLx: 0.5, aLz: -0.05, eLx: 1.55, aRx: 0.55, aRz: 0.05, eRx: 1.75, pitch: -0.03, headX: 0.1 };
  const sujud = { hipY: 0.44, hipL: -0.32, hipR: -0.32, kneeL: -1.28, kneeR: -1.28, pitch: -1.42,
    aLx: 1.15, aLz: -0.22, eLx: 0.35, aRx: 1.15, aRz: 0.22, eRx: 0.35, headX: 0.45 };
  const jalsa = { hipY: 0.62, hipL: 0.16, hipR: 0.16, kneeL: -1.3, kneeR: -1.3,
    aLx: 0.7, aLz: -0.08, eLx: 1.0, aRx: 0.72, aRz: 0.08, eRx: 1.0, headX: 0.1 };
  const ruku = { pitch: -1.02, hipY: 1.08, hipL: 0.12, hipR: 0.12, kneeL: -0.22, kneeR: -0.22,
    aLx: 1.0, aLz: -0.04, eLx: 0.05, aRx: 1.0, aRz: 0.04, eRx: 0.05, headX: 0.35 };
  const salamR = { ...jalsa, headY: -0.5 };
  const salamL = { ...jalsa, headY: 0.5 };
  const keys = [
    key(0.0, {}),
    key(0.9, { aLx: 0.35, aLz: -0.55, eLx: 1.85, aRx: 0.35, aRz: 0.55, eRx: 1.85, headX: -0.04 }),
    key(2.0, qiyam),
    key(5.4, qiyam),
    key(6.6, ruku),
    key(7.8, qiyam),
    key(9.0, sujud),
    key(10.6, jalsa),
    key(12.0, sujud),
    key(13.6, jalsa),
    key(14.8, qiyam),
    key(18.4, qiyam),
    key(19.6, ruku),
    key(20.8, qiyam),
    key(22.0, sujud),
    key(23.6, jalsa),
    key(25.0, sujud),
    key(26.6, jalsa),
    key(27.8, salamR),
    key(28.6, salamL),
    key(29.8, {}),
    key(30.5, {})
  ];

  let i = 0;
  while (i < keys.length - 2 && t > keys[i + 1].t) i++;
  const A = keys[i], B = keys[i + 1];
  const span = Math.max(0.001, B.t - A.t);
  const u = smooth((t - A.t) / span);
  for (const field in A.pose) tgt[field] = mix(A.pose[field], B.pose[field], u);
}

function playPose(t, dur) {
  const seated = smooth(t / 0.9) * smooth((dur - t) / 0.9);
  assign({
    hipY: mix(STAND_Y, SEAT_Y, seated),
    hipL: mix(0, SEAT_HIP, seated), hipR: mix(0, SEAT_HIP, seated),
    kneeL: mix(-0.12, SEAT_KNEE, seated), kneeR: mix(-0.12, SEAT_KNEE, seated),
    pitch: mix(0, -0.12, seated), roll: Math.sin(t * 1.7) * 0.025 * seated,
    headX: mix(0, -0.02, seated), headY: Math.sin(t * 0.9) * 0.04 * seated,
    aLx: mix(0.04, 0.32, seated), aLz: mix(0.05, 0.45, seated),
    eLx: mix(-0.12, 1.55, seated), eLz: 0,
    aRx: mix(0.04, 0.32, seated), aRz: mix(-0.05, -0.45, seated),
    eRx: mix(-0.12, 1.55, seated), eRz: 0
  });

  const into = seated > 0.55;
  controller.visible = into;
  headphones.visible = into;
  tvMat.emissiveIntensity = into ? 0.62 + Math.sin(t * 8) * 0.14 : 0.12;
  tvLight.intensity = into ? 0.55 + Math.sin(t * 3.4) * 0.14 : 0;
  if (into) {
    const jig = Math.sin(t * 12);
    tgt.eLx += jig * 0.018;
    tgt.eRx -= jig * 0.018;
    tgt.aLx += Math.sin(t * 2.3) * 0.02;
    tgt.aRx -= Math.sin(t * 2.3) * 0.02;
    tgt.roll += Math.sin(t * 2.1) * 0.02;
    tgt.headY += Math.sin(t * 1.3) * 0.03;
    tgt.headX = 0.07 + Math.sin(t * 1.6) * 0.02;
    tgt.kneeL += Math.sin(t * 0.9) * 0.03;
    tgt.kneeR -= Math.sin(t * 0.9) * 0.03;
    controller.rotation.z = jig * 0.05;
  }
}

function takeCupPose(t, dur) {
  assign({ ...standPose(), pitch: 0.22, headX: 0.32 });
  const p = smooth(t / 0.55);
  tgt.aRx = mix(0.04, 0.9, p);
  tgt.aRz = mix(-0.05, 0.05, p);
  tgt.eRx = mix(-0.12, 1.15, p);
  tgt.aLx = mix(0.04, 0.5, p);
  tgt.eLx = mix(-0.12, 0.6, p);
  coffeeCup.visible = t > 0.55;
  if (t > 0.55) counterCup.visible = false;
}

function returnCupPose(t, dur) {
  assign({ ...standPose(), pitch: 0.18, headX: 0.28 });
  const p = smooth(t / 0.5);
  tgt.aRx = mix(0.9, 0.04, p);
  tgt.aRz = mix(0.05, -0.05, p);
  tgt.eRx = mix(1.15, -0.12, p);
  coffeeCup.visible = t < dur * 0.55;
  if (t >= dur * 0.55) counterCup.visible = true;
}

function coffeeSitPose(t, dur) {
  const sipPhase = t % 22;
  const sip = sipPhase < 4.2 ? Math.sin((sipPhase / 4.2) * Math.PI) : 0;
  assign({
    hipY: SEAT_Y, hipL: SEAT_HIP, hipR: SEAT_HIP, kneeL: SEAT_KNEE, kneeR: SEAT_KNEE,
    pitch: -0.22 + sip * 0.03, roll: Math.sin(t * 0.8) * 0.012,
    headX: 0.22 - sip * 0.42, headY: 0.18 + Math.sin(t * 0.7) * 0.04,
    aLx: 0.72, aLz: 0.3, eLx: 1.42, eLz: -0.2,
    aRx: mix(0.55, 0.95, sip), aRz: -0.16, eRx: mix(1.02, 2.35, sip), eRz: 0
  });
  coffeeCup.visible = true;
  counterCup.visible = false;
  phone.visible = true;
  phone.position.set(0.01, -0.05 + Math.sin(t * 5.2) * 0.008, -0.14);
  tgt.eLx += Math.sin(t * 7.5) * 0.02;
}

function scheduleRoutine(ms) {
  if (!autoEnabled) return;
  clearTimeout(routineTimer);
  routineTimer = setTimeout(() => {
    if (state === 'idle' && !routine && mode === 'seated') startBreak();
  }, ms);
}

function updatePrayerChip() {
  const chip = document.getElementById('prayerChip');
  const label = document.getElementById('prayerLabel');
  if (!chip || !label) return;
  const ps = prayerState();
  const activeKey = ps.active ? prayerKey(ps.now, ps.active.name) : null;
  if (ps.active && activeKey && !prayedToday.has(activeKey)) {
    label.innerHTML = 'Prayer <b>' + ps.active.name + '</b> now';
    chip.classList.add('live');
  } else {
    const when = ps.next.tomorrow ? 'tomorrow' : '';
    label.innerHTML = 'Next <b>' + ps.next.name + '</b> ' + formatPrayerTime(ps.next.start)
      + (when ? ' ' + when : '');
    chip.classList.remove('live');
  }
}

setInterval(() => {
  if (!autoEnabled) return;
  updatePrayerChip();
  const ps = prayerState();
  if (!ps.active) return;
  const key = prayerKey(ps.now, ps.active.name);
  if (prayedToday.has(key)) return;
  if (state !== 'idle') return;
  prayedToday.add(key);
  updatePrayerChip();
  clearTimeout(routineTimer);
  if (!routine && mode === 'seated') {
    startRoutine('pray');
  } else if (routine && routine.kind !== 'pray') {
    // The adhan has priority: stop the break and come back to pray.
    pendingPrayer = true;
    if (routine.kind !== 'return') interruptRoutine();
  }
}, 12000);



function animate() {
  requestAnimationFrame(animate);
  if (!paused) update(Math.min(0.05, clock.getDelta()));
  positionBubble();
  renderer.render(scene, camera);
}

/* ---------- speech bubble ---------- */
const bubble = document.getElementById('bubble');
const bubbleText = document.getElementById('bubbleText');
const projectVec = new THREE.Vector3();

function positionBubble() {
  if (!bubble.classList.contains('show')) return;
  headAnchor.getWorldPosition(projectVec);
  projectVec.project(camera);
  let x = (projectVec.x * 0.5 + 0.5) * window.innerWidth;
  let y = (-projectVec.y * 0.5 + 0.5) * window.innerHeight;
  if (projectVec.z > 1) { bubble.style.opacity = '0'; return; }
  bubble.style.opacity = '';

  // Keep the bubble clear of the answer card, the HUD and the screen edges.
  const half = bubble.offsetWidth / 2;
  const height = bubble.offsetHeight;
  if (answerCard.classList.contains('show') && window.innerWidth >= 900) {
    const cardRect = answerCard.getBoundingClientRect();
    const maxX = cardRect.left - 12 - half;
    if (x > maxX) x = maxX;
  }
  const sideCheck = document.getElementById('checkPanel');
  if (sideCheck && !sideCheck.hidden && window.innerWidth >= 900) {
    const checkRect = sideCheck.getBoundingClientRect();
    const maxX = checkRect.left - 12 - half;
    if (x > maxX) x = maxX;
  }
  x = Math.max(half + 10, Math.min(window.innerWidth - half - 10, x));
  const minTop = window.innerWidth < 760 ? 168 : 8;
  y = Math.max(minTop + height + 14, y);

  bubble.style.left = x + 'px';
  bubble.style.top = (y - 14) + 'px';
}

function setBubble(html, show = true) {
  bubbleText.innerHTML = html;
  const plain = bubbleText.textContent || '';
  bubbleText.dir = /[\u0600-\u06FF]/.test(plain) ? 'rtl' : 'auto';
  bubble.classList.toggle('show', show);
}

/* ---------- UI / API ---------- */
const statusBadge = document.getElementById('statusBadge');
const answerCard = document.getElementById('answerCard');
const answerBody = document.getElementById('answerBody');
const answerMeta = document.getElementById('answerMeta');
const proofBlock = document.getElementById('proofBlock');
const questionBlock = document.getElementById('questionBlock');
const questionText = document.getElementById('questionText');
const qLabel = document.getElementById('qLabel');
const cardTitle = document.getElementById('cardTitle');
const copyBtn = document.getElementById('copyBtn');
const input = document.getElementById('input');
const form = document.getElementById('form');
const sendBtn = document.getElementById('sendBtn');
const micBtn = document.getElementById('micBtn');
const ttsBtn = document.getElementById('ttsBtn');
const langSel = document.getElementById('langSel');
const closeCard = document.getElementById('closeCard');
const waveBtn = document.getElementById('waveBtn');
const betaBadge = document.getElementById('betaBadge');
const feedbackRow = document.getElementById('feedbackRow');
const feedbackBtn = document.getElementById('feedbackBtn');
const feedbackNote = document.getElementById('feedbackNote');

let ttsOn = true;
let idleTimer = null;
let bubbleTimer = null;
let lastQuestion = '';
let lastAnswer = '';
let lastLanguage = 'en';

const BETA_LABELS = {
  en: 'Beta - not legal advice',
  fr: 'Bêta - pas un avis juridique',
  ar: 'نسخة تجريبية - ليست استشارة قانونية',
  'ary-dz': 'نسخة تجريبية - ماشي استشارة قانونية'
};

const FEEDBACK_TEXT = {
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

function resetFeedback(lang) {
  const key = languageKey(lang);
  lastLanguage = key;
  feedbackBtn.textContent = FEEDBACK_TEXT[key].button;
  feedbackBtn.disabled = false;
  feedbackBtn.hidden = false;
  feedbackNote.textContent = '';
  feedbackNote.classList.remove('error');
}

function syncPlaceholder() {
  input.placeholder = window.innerWidth < 640
    ? 'Ask your question…'
    : 'Ask about your startup, the label, or customer data…';
}
syncPlaceholder();
window.addEventListener('resize', syncPlaceholder);

function escapeHtml(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}
function formatInline(text) {
  return escapeHtml(text)
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>');
}

/* Split the four-line answer into labelled sections, in any supported language. */
const SECTION_DEFS = [
  { role: 'answer', icon: '💬', fallback: 'From your question',
    re: /^\s*(?:\*\*)?\s*(from your question|d[’']après votre question|من سؤالك)\s*[:：]\s*(?:\*\*)?\s*/i },
  { role: 'duty', icon: '✅', fallback: 'What you must do',
    re: /^\s*(?:\*\*)?\s*(what you must do|ce que vous devez faire|ما يجب عليك فعله|واش لازم تدير)\s*[:：]\s*(?:\*\*)?\s*/i },
  { role: 'risk', icon: '⚠️', fallback: "If you don't",
    re: /^\s*(?:\*\*)?\s*(if you don[’']?t|si vous ne le faites pas|إذا لم تفعل|إذا ما درتوش)\s*[:：]\s*(?:\*\*)?\s*/i },
  { role: 'source', icon: '📖', fallback: 'I got it from',
    re: /^\s*(?:\*\*)?\s*(i got it from|je l[’']ai trouvé dans|أخذته من|لقيتها في)\s*[:：]\s*(?:\*\*)?\s*/i }
];

function splitAnswer(text) {
  const out = [];
  String(text || '').split(/\n+/).forEach(raw => {
    const line = raw.trim();
    if (!line) return;
    let hit = null;
    for (const def of SECTION_DEFS) {
      const m = line.match(def.re);
      if (m) {
        hit = { role: def.role, icon: def.icon, label: m[1].trim(), value: line.slice(m[0].length).trim() };
        break;
      }
    }
    if (hit) out.push(hit);
    else if (out.length) out[out.length - 1].value += ' ' + line.replace(/^\*\*|\*\*$/g, '');
    else out.push({ role: 'answer', icon: '💬', label: 'Answer', value: line });
  });
  return out;
}

function bubbleSnippet(text) {
  const sections = splitAnswer(text);
  const main = sections.find(s => s.role === 'answer') || sections[0];
  let s = (main ? main.value : String(text)).replace(/\*\*/g, '').replace(/`/g, '').trim();
  const limit = window.innerWidth < 640 ? 120 : 230;
  if (s.length > limit) s = s.slice(0, limit - 3).replace(/[,;.\s]+$/, '') + '…';
  return s;
}

function setState(next) {
  state = next;
  statusBadge.className = 'badge';
  statusBadge.removeAttribute('title');
  if (next === 'thinking') { statusBadge.textContent = 'Checking the law…'; statusBadge.classList.add('thinking'); }
  else if (next === 'speaking') { statusBadge.textContent = 'Explaining'; }
  else if (next === 'refused') {
    statusBadge.textContent = 'Refused';
    statusBadge.classList.add('refused');
    statusBadge.title = 'Illegal request — the agent only explains the legal path';
  }
  else { statusBadge.textContent = 'Ready'; }
}

function scheduleIdle(ms) {
  clearTimeout(idleTimer);
  // Never drop the speaking pose before the minimum hold, so the turn/wave is visible
  // even when the browser voice ends instantly (or is unavailable).
  const wait = Math.max(ms, poseUntil - Date.now());
  idleTimer = setTimeout(() => {
    setState('idle');
    if (pendingPrayer && mode === 'seated' && !routine) {
      pendingPrayer = false;
      clearTimeout(routineTimer);
      startRoutine('pray');
      return;
    }
    setBubble('Ask me another question.', true);
    scheduleRoutine(6500);
  }, wait);
}

function speak(text, lang) {
  if (!ttsOn || !('speechSynthesis' in window)) return false;
  try {
    window.speechSynthesis.cancel();
    const plain = text.replace(/\*\*/g, '').replace(/`/g, '').replace(/\n+/g, ' ').slice(0, 1400);
    const utter = new SpeechSynthesisUtterance(plain);
    const map = { en: 'en-US', fr: 'fr-FR', ar: 'ar-SA', 'ary-dz': 'ar-DZ' };
    utter.lang = map[lang] || 'en-US';
    utter.rate = 1.02;
    utter.pitch = 1.0;
    const voices = window.speechSynthesis.getVoices();
    const voice = voices.find(v => v.lang && v.lang.toLowerCase().slice(0, 2) === utter.lang.slice(0, 2).toLowerCase());
    if (voice) utter.voice = voice;
    utter.onstart = () => { talking = true; };
    utter.onend = () => { talking = false; scheduleIdle(900); };
    utter.onerror = () => { talking = false; scheduleIdle(900); };
    window.speechSynthesis.speak(utter);
    return true;
  } catch (e) {
    return false;
  }
}

function waitForDesk(maxMs = 2600) {
  return new Promise(resolve => {
    const t0 = performance.now();
    const step = () => {
      if (mode === 'seated' || performance.now() - t0 > maxMs) return resolve();
      setTimeout(step, 80);
    };
    step();
  });
}

const FALLBACK_TEXT = {
  en: 'Live AI is temporarily unavailable — showing the grounded offline answer from the local legal corpus.',
  fr: "L'IA en direct est temporairement indisponible — réponse hors ligne vérifiée à partir du corpus juridique local.",
  ar: 'الذكاء الاصطناعي المباشر غير متاح مؤقتاً — هذه إجابة محلية موثّقة من النصوص القانونية المحلية.',
  'ary-dz': 'الذكاء الاصطناعي المباشر ما راهوش متاح دوكا — هادي إجابة محلية موثّقة من النصوص القانونية.'
};

function openLoadingCard(q) {
  answerCard.classList.remove('refused', 'rtl');
  answerCard.setAttribute('dir', 'ltr');
  answerCard.setAttribute('aria-busy', 'true');
  cardTitle.textContent = 'Checking…';
  qLabel.textContent = 'You asked';
  questionText.textContent = q;
  questionBlock.hidden = !q;
  answerBody.innerHTML = '<div class="card-loading" role="status"><span class="loading-dots" aria-hidden="true"><i></i><i></i><i></i></span>Checking the Algerian legal texts…</div>';
  proofBlock.innerHTML = '';
  answerMeta.innerHTML = '';
  feedbackRow.hidden = true;
  feedbackNote.textContent = '';
  answerCard.classList.add('show');
  const scroll = answerCard.querySelector('.answer-scroll');
  if (scroll) scroll.scrollTop = 0;
  updateCamera();
}

function renderStreaming(text) {
  const rtl = /[\u0600-\u06FF]/.test(text);
  answerCard.classList.toggle('rtl', rtl);
  answerCard.setAttribute('dir', rtl ? 'rtl' : 'ltr');
  qLabel.textContent = rtl ? 'سؤالك' : 'You asked';
  answerBody.innerHTML = '<div class="stream-text" dir="auto">'
    + formatInline(text).replace(/\n/g, '<br>')
    + '<span class="stream-cursor" aria-hidden="true">▌</span></div>';
  const scroll = answerCard.querySelector('.answer-scroll');
  if (scroll) scroll.scrollTop = scroll.scrollHeight;
}

function showAnswerError(message) {
  answerCard.removeAttribute('aria-busy');
  cardTitle.textContent = 'Error';
  answerBody.innerHTML = '<div class="card-error" role="alert">' + escapeHtml(message) + '</div>';
  proofBlock.innerHTML = '';
  answerMeta.innerHTML = '';
  feedbackRow.hidden = true;
  feedbackNote.textContent = '';
  answerCard.classList.add('show');
  setState('idle');
  statusBadge.textContent = 'Error';
  setBubble(escapeHtml(message), true);
  updateCamera();
}

async function streamAsk(q, onDelta) {
  const res = await fetch('/api/ask/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Accept': 'text/event-stream' },
    body: JSON.stringify({ question: q })
  });
  const ctype = res.headers.get('Content-Type') || '';
  if (!res.ok || !res.body || ctype.indexOf('text/event-stream') === -1) {
    let msg = 'Server error';
    try { const j = await res.json(); if (j && j.error) msg = j.error; } catch (e) {}
    const err = new Error(msg);
    err.status = res.status;
    throw err;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = '';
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
    else if (event === 'done') donePayload = payload;
    else if (event === 'error') streamError = new Error(payload.error || 'The request failed.');
  };
  while (!streamError) {
    const chunk = await reader.read();
    if (chunk.done) break;
    buf += decoder.decode(chunk.value, { stream: true });
    let idx;
    while ((idx = buf.indexOf('\n\n')) !== -1) {
      const block = buf.slice(0, idx);
      buf = buf.slice(idx + 2);
      if (block.trim()) handle(block);
    }
  }
  if (buf.trim() && !streamError) handle(buf);
  if (streamError) throw streamError;
  if (!donePayload) throw new Error('The stream ended before a final answer arrived.');
  return donePayload;
}

async function ask(question) {
  const q = (question || '').trim();
  if (!q) return;
  closeCheckPanelForAsk();
  lastQuestion = q;
  input.value = '';
  clearTimeout(idleTimer);
  clearTimeout(routineTimer);
  interruptRoutine();
  poseUntil = 0;
  setState('thinking');
  const shown = q.length > 110 ? q.slice(0, 107) + '…' : q;
  setBubble('<span class="bubble-q">“' + escapeHtml(shown) + '”</span>'
    + '<span class="bubble-think">Checking the Algerian texts</span>', true);
  sendBtn.disabled = true;
  openLoadingCard(q);
  let streamed = '';
  let data = null;
  try {
    data = await streamAsk(q, (text) => {
      if (!text) return;
      streamed += text;
      renderStreaming(streamed);
    });
  } catch (streamErr) {
    if (streamErr && streamErr.status === 429) {
      showAnswerError(streamErr.message || 'Too many requests. Please wait a moment.');
      sendBtn.disabled = false;
      return;
    }
    // Fallback to the plain JSON endpoint when streaming is unavailable.
    try {
      const res = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: q })
      });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || 'Server error');
      data = payload;
    } catch (err) {
      showAnswerError('Request failed: ' + (err && err.message ? err.message : err));
      sendBtn.disabled = false;
      return;
    }
  }
  sendBtn.disabled = false;
  if (mode !== 'seated') await waitForDesk();
  showAnswer(data);
}

const LANG_NAMES = { en: 'English', fr: 'Français', ar: 'العربية', 'ary-dz': 'Darija', ary: 'Darija' };
const MODE_NAMES = {
  offline: 'Offline knowledge base', llm: 'AI model', 'llm+rag': 'AI + sources',
  gemini: 'Gemini AI', openai: 'OpenAI', anthropic: 'Claude'
};

function renderSections(data) {
  const sections = splitAnswer(data.answer);
  const pieces = [];
  if (data.fallback_reason) {
    const note = document.createElement('div');
    note.className = 'fallback-note';
    note.setAttribute('role', 'note');
    note.dataset.fallback = data.fallback_reason;
    note.setAttribute('dir', 'auto');
    note.textContent = FALLBACK_TEXT[data.language] || FALLBACK_TEXT.en;
    pieces.push(note.outerHTML);
  }
  sections.forEach(sec => {
    const def = SECTION_DEFS.find(d => d.role === sec.role);
    const label = sec.label || (def ? def.fallback : '');
    let html = '<section class="section ' + sec.role + '">'
      + '<div class="sec-head"><span class="sec-icon" aria-hidden="true">' + sec.icon + '</span>'
      + '<span class="sec-label" dir="auto">' + escapeHtml(label) + '</span></div>'
      + '<div class="sec-value" dir="auto">' + formatInline(sec.value) + '</div>';
    if (sec.role === 'source') {
      // Only add a link chip when the portal is not already named in the source line.
      const cited = sections.map(s => s.value).join(' ').toLowerCase();
      const chips = [];
      (data.portals || []).slice(0, 3).forEach(url => {
        const clean = String(url).replace(/^https?:\/\//, '').replace(/\/$/, '');
        const domain = clean.split('/')[0].replace(/^www\./, '').toLowerCase();
        if (cited.includes(domain)) return;
        chips.push('<a class="pill" href="' + escapeHtml(url) + '" target="_blank" rel="noopener noreferrer">' + escapeHtml(clean) + '</a>');
      });
      if (chips.length) html += '<div class="chips">' + chips.join('') + '</div>';
    }
    pieces.push(html + '</section>');
  });
  answerBody.innerHTML = pieces.join('');
}

function renderMeta(data) {
  answerMeta.innerHTML = '';
  const add = (text, cls) => {
    const s = document.createElement('span');
    s.className = 'pill' + (cls ? ' ' + cls : '');
    s.textContent = text;
    answerMeta.appendChild(s);
  };
  if (data.mode) add(MODE_NAMES[data.mode] || data.mode);
  if (data.fallback_reason) add('Offline fallback', 'context');
  if (data.cached) add('Cached');
  if (data.language) add(LANG_NAMES[String(data.language).toLowerCase()] || String(data.language).toUpperCase());
  const evidenceCount = (data.article_evidence || []).length;
  if (evidenceCount) add(evidenceCount + ' article summar' + (evidenceCount > 1 ? 'ies' : 'y'), 'verified');
  else if (!data.refused) add('Retrieved context only', 'context');
}

function renderProof(data) {
  const evidence = data.article_evidence || [];
  if (!evidence.length) { proofBlock.innerHTML = ''; return; }
  const rtl = data.language === 'ar' || data.language === 'ary-dz' || /[\u0600-\u06FF]/.test(data.answer || '');
  const items = evidence.map(a => {
    const body = rtl && a.body_ar ? a.body_ar : (a.body_en || a.body_ar || '');
    const title = rtl && a.title_ar ? a.title_ar : (a.title_en || a.title_ar || '');
    const quote = body.length > 700 ? body.slice(0, 700) + '…' : body;
    const link = a.portal
      ? '<a href="' + escapeHtml(a.portal) + '" target="_blank" rel="noopener noreferrer">' + (rtl ? 'الموقع الرسمي ↗' : 'Official portal ↗') + '</a>'
      : '';
    const head = rtl
      ? 'القانون ' + escapeHtml(String(a.law_code || '')) + ' — المادة ' + escapeHtml(String(a.article || ''))
      : 'Law ' + escapeHtml(String(a.law_code || '')) + ' — Article ' + escapeHtml(String(a.article || ''));
    return '<div class="proof-item" dir="auto">'
      + '<div class="pi-head">' + head + '</div>'
      + (title ? '<div class="pi-title">' + escapeHtml(title) + '</div>' : '')
      + '<blockquote>' + escapeHtml(quote) + '</blockquote>'
      + link + '</div>';
  }).join('');
  proofBlock.innerHTML = '<details class="proof"><summary>'
    + (rtl ? 'ملخص المادة (' : 'Article summary (') + evidence.length + ')</summary>'
    + '<div class="proof-list">' + items + '</div></details>';
}

function showAnswer(data) {
  const refused = !!data.refused;
  const rtl = data.language === 'ar' || data.language === 'ary-dz' || /[\u0600-\u06FF]/.test(data.answer || '');
  lastAnswer = String(data.answer || '');
  setBetaLanguage(data.language);
  resetFeedback(data.language);
  feedbackRow.hidden = false;
  poseUntil = Date.now() + Math.max(6000, Math.min(18000, lastAnswer.length * 25));
  setState(refused ? 'refused' : 'speaking');
  setBubble(bubbleSnippet(lastAnswer), true);
  // On phones the answer card owns the screen; the bubble would collide with it.
  if (window.innerWidth < 760) setBubble('', false);

  answerCard.removeAttribute('aria-busy');
  answerCard.classList.toggle('refused', refused);
  answerCard.classList.toggle('rtl', rtl);
  answerCard.setAttribute('dir', rtl ? 'rtl' : 'ltr');
  cardTitle.textContent = refused ? (rtl ? 'طلب مرفوض' : 'Request refused') : (rtl ? 'الجواب' : 'Answer');
  qLabel.textContent = rtl ? 'سؤالك' : 'You asked';
  questionText.textContent = lastQuestion;
  questionBlock.hidden = !lastQuestion;
  renderSections(data);
  renderProof(data);
  renderMeta(data);
  answerCard.classList.add('show');
  const scroll = answerCard.querySelector('.answer-scroll');
  if (scroll) scroll.scrollTop = 0;
  updateCamera();

  const spoken = speak(lastAnswer, data.language);
  if (!spoken) {
    const ms = Math.min(12000, 2600 + lastAnswer.length * 32);
    talking = true;
    setTimeout(() => { talking = false; scheduleIdle(900); }, ms);
  }
}

form.addEventListener('submit', (e) => { e.preventDefault(); ask(input.value); });
input.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); ask(input.value); }
});
document.querySelectorAll('.chip').forEach(chip => {
  chip.addEventListener('click', () => ask(chip.dataset.q));
});
closeCard.addEventListener('click', () => {
  answerCard.classList.remove('show');
  updateCamera();
});
copyBtn.addEventListener('click', async () => {
  if (!lastAnswer) return;
  const original = copyBtn.textContent;
  try {
    await navigator.clipboard.writeText(lastAnswer);
    copyBtn.textContent = '✓';
  } catch (e) {
    copyBtn.textContent = '!';
  }
  setTimeout(() => { copyBtn.textContent = original; }, 1200);
});
feedbackBtn.addEventListener('click', async () => {
  if (!lastQuestion || !lastAnswer) return;
  const key = languageKey(lastLanguage);
  feedbackBtn.disabled = true;
  feedbackNote.textContent = '';
  feedbackNote.classList.remove('error');
  try {
    const res = await fetch('/api/feedback', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: lastQuestion, answer: lastAnswer })
    });
    const payload = await res.json();
    if (!res.ok) throw new Error((payload && payload.error) || ('HTTP ' + res.status));
    feedbackBtn.hidden = true;
    feedbackNote.textContent = FEEDBACK_TEXT[key].stored;
  } catch (err) {
    feedbackBtn.disabled = false;
    feedbackNote.classList.add('error');
    feedbackNote.textContent = FEEDBACK_TEXT[key].error;
  }
});
ttsBtn.addEventListener('click', () => {
  ttsOn = !ttsOn;
  ttsBtn.classList.toggle('on', ttsOn);
  ttsBtn.setAttribute('aria-pressed', ttsOn ? 'true' : 'false');
  ttsBtn.textContent = ttsOn ? '🔊' : '🔇';
  if (!ttsOn && 'speechSynthesis' in window) window.speechSynthesis.cancel();
});
waveBtn.addEventListener('click', () => {
  const greetings = {
    'en-US': 'Hello! Ask me about starting your startup in Algeria, the Startup label, or customer data.',
    'fr-FR': 'Bonjour ! Posez-moi une question sur la création de votre startup en Algérie ou les données clients.',
    'ar-DZ': 'مرحبا! اسألني عن تأسيس شركتك الناشئة في الجزائر أو معطيات الزبائن.'
  };
  const msg = greetings[langSel.value] || greetings['en-US'];
  clearTimeout(routineTimer);
  interruptRoutine();
  poseUntil = Date.now() + 6000;
  setState('speaking');
  setBubble(msg, true);
  const spoken = speak(msg, langSel.value.startsWith('fr') ? 'fr' : langSel.value.startsWith('ar') ? 'ar' : 'en');
  if (!spoken) { talking = true; setTimeout(() => { talking = false; scheduleIdle(900); }, 4200); }
});

/* voice input */
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
micBtn.addEventListener('click', () => {
  if (!SR) {
    setBubble('Voice input is not supported by this browser. Please type your question.', true);
    return;
  }
  const rec = new SR();
  rec.lang = langSel.value;
  rec.interimResults = false;
  rec.maxAlternatives = 1;
  micBtn.classList.add('listening');
  rec.onresult = (e) => {
    const text = e.results[0][0].transcript;
    input.value = text;
    ask(text);
  };
  rec.onerror = (e) => { setBubble('Microphone error: ' + escapeHtml(e.error || 'unknown'), true); };
  rec.onend = () => micBtn.classList.remove('listening');
  rec.start();
});

if ('speechSynthesis' in window) {
  window.speechSynthesis.onvoiceschanged = () => window.speechSynthesis.getVoices();
  window.speechSynthesis.getVoices();
}

/* ---------- Check my startup (separate from the Q&A answer card) ---------- */
const checkToggle = document.getElementById('checkToggle');
const checkPanel = document.getElementById('checkPanel');
const checkClose = document.getElementById('checkClose');
const checkTitle = document.getElementById('checkTitle');
const checkIntro = document.getElementById('checkIntro');
const checkPrivacy = document.getElementById('checkPrivacy');
const checkStartBox = document.getElementById('checkStartBox');
const checkDescription = document.getElementById('checkDescription');
const checkStartBtn = document.getElementById('checkStartBtn');
const checkFallback = document.getElementById('checkFallback');
const checkQuestion = document.getElementById('checkQuestion');
const checkProgress = document.getElementById('checkProgress');
const checkQText = document.getElementById('checkQText');
const checkOptions = document.getElementById('checkOptions');
const checkAnswerInput = document.getElementById('checkAnswerInput');
const checkAnswerBtn = document.getElementById('checkAnswerBtn');
const checkSkipBtn = document.getElementById('checkSkipBtn');
const checkBuildBtn = document.getElementById('checkBuildBtn');
const checkStepsWrap = document.getElementById('checkStepsWrap');
const checkStepsTitle = document.getElementById('checkStepsTitle');
const checkSteps = document.getElementById('checkSteps');
const checkResult = document.getElementById('checkResult');
const checkMessage = document.getElementById('checkMessage');
const checkChecklist = document.getElementById('checkChecklist');
const checkRestartRow = document.getElementById('checkRestartRow');
const checkRestartBtn = document.getElementById('checkRestartBtn');
const checkStatus = document.getElementById('checkStatus');
const checkState = { payload: null, busy: false, labels: null };

function checkPost(url, body) {
  return fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body || {})
  }).then(async res => {
    let data = {};
    try { data = await res.json(); } catch (e) {}
    if (!res.ok) {
      const err = new Error((data && data.error) || ('HTTP ' + res.status));
      err.status = res.status;
      throw err;
    }
    return data;
  });
}

function checkSetBusy(busy) {
  checkState.busy = !!busy;
  [checkStartBtn, checkAnswerBtn, checkSkipBtn, checkBuildBtn, checkRestartBtn].forEach(btn => {
    if (btn) btn.disabled = !!busy;
  });
  checkOptions.querySelectorAll('button').forEach(btn => { btn.disabled = !!busy; });
  checkPanel.setAttribute('aria-busy', busy ? 'true' : 'false');
}

function checkApplyLabels(labels) {
  const l = labels || {};
  if (l.title) checkTitle.textContent = l.title;
  if (l.intro) checkIntro.textContent = l.intro;
  if (l.privacy) checkPrivacy.textContent = l.privacy;
  if (l.placeholder) checkDescription.placeholder = l.placeholder;
  if (l.start) checkStartBtn.textContent = l.start;
  if (l.close) checkClose.setAttribute('aria-label', l.close);
  if (l.step_title) checkStepsTitle.textContent = l.step_title;
  if (l.question_progress) checkProgress.textContent = l.question_progress;
  if (l.answer_placeholder) checkAnswerInput.placeholder = l.answer_placeholder;
  if (l.answer_send) checkAnswerBtn.textContent = l.answer_send;
  if (l.skip) checkSkipBtn.textContent = l.skip;
  if (l.build_now) checkBuildBtn.textContent = l.build_now;
  if (l.restart) checkRestartBtn.textContent = l.restart;
  checkToggle.textContent = checkPanel.hidden ? (l.open || 'Check my startup') : (l.close || 'Close');
}

function checkField(label, text) {
  const p = document.createElement('p');
  p.className = 'check-field';
  const strong = document.createElement('strong');
  strong.textContent = (label || '') + ': ';
  p.appendChild(strong);
  const span = document.createElement('span');
  span.textContent = text || '';
  p.appendChild(span);
  return p;
}

function checkItem(item, labels, sectionId) {
  const art = document.createElement('article');
  art.className = 'check-item check-item-' + (item.status || sectionId);
  art.dataset.topic = item.topic_id || '';
  art.dataset.status = item.status || sectionId;
  const h4 = document.createElement('h4');
  h4.textContent = item.title || item.topic_id || '';
  art.appendChild(h4);
  art.appendChild(checkField(labels.what || 'What to do', item.what));
  art.appendChild(checkField(labels.why || 'Why it applies to you', item.why));
  art.appendChild(checkField(labels.risk || "If you don't", item.risk));
  art.appendChild(checkField(labels.source || 'Source', item.source));
  const arts = Array.isArray(item.source_articles) ? item.source_articles : [];
  const portals = Array.isArray(item.portals) ? item.portals : [];
  if (arts.length || portals.length) {
    const ul = document.createElement('ul');
    ul.className = 'check-src-list';
    arts.forEach(a => {
      const li = document.createElement('li');
      li.textContent = (a.law_code || '') + (a.article ? ' — ' + a.article : '') + (a.title ? ' — ' + a.title : '');
      if (a.portal && /^https?:\/\//i.test(a.portal)) {
        li.appendChild(document.createTextNode(' '));
        const link = document.createElement('a');
        link.href = a.portal;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.textContent = '↗';
        li.appendChild(link);
      }
      ul.appendChild(li);
    });
    portals.forEach(url => {
      if (!/^https?:\/\//i.test(url)) return;
      const li = document.createElement('li');
      const link = document.createElement('a');
      link.href = url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      link.textContent = url.replace(/^https?:\/\//, '').replace(/\/$/, '');
      li.appendChild(link);
      ul.appendChild(li);
    });
    art.appendChild(ul);
  }
  return art;
}

function renderCheckChecklist(data, labels, intro) {
  checkChecklist.innerHTML = '';
  if (intro) {
    const lead = document.createElement('p');
    lead.className = 'check-intro';
    lead.textContent = intro;
    checkChecklist.appendChild(lead);
  }
  const badge = document.createElement('span');
  badge.className = 'check-badge';
  badge.textContent = data.not_legal_advice || labels.not_legal_advice || '';
  checkChecklist.appendChild(badge);

  const facts = Array.isArray(data.facts_summary) ? data.facts_summary : [];
  if (facts.length) {
    const details = document.createElement('details');
    details.className = 'check-facts';
    details.open = true;
    const summary = document.createElement('summary');
    summary.textContent = labels.checklist_facts || 'What you told us';
    details.appendChild(summary);
    const ul = document.createElement('ul');
    facts.forEach(f => {
      const li = document.createElement('li');
      const strong = document.createElement('strong');
      strong.textContent = (f.label || '') + ': ';
      li.appendChild(strong);
      li.appendChild(document.createTextNode(f.answer || ''));
      ul.appendChild(li);
    });
    details.appendChild(ul);
    checkChecklist.appendChild(details);
  }

  const sections = Array.isArray(data.sections) ? data.sections : [];
  sections.forEach(sec => {
    const items = Array.isArray(sec.items) ? sec.items : [];
    const wrap = document.createElement('section');
    wrap.className = 'check-section check-section-' + sec.id;
    const h3 = document.createElement('h3');
    h3.textContent = (sec.title || '') + ' (' + items.length + ')';
    wrap.appendChild(h3);
    const groups = Array.isArray(sec.groups) ? sec.groups : [];
    if (groups.length) {
      groups.forEach(grp => {
        const g = document.createElement('div');
        g.className = 'check-group';
        g.dataset.group = grp.id || '';
        const gt = document.createElement('h5');
        gt.className = 'check-group-title';
        gt.textContent = grp.title || grp.id || '';
        g.appendChild(gt);
        const gitems = Array.isArray(grp.items) ? grp.items : [];
        gitems.forEach(item => g.appendChild(checkItem(item, labels, sec.id)));
        wrap.appendChild(g);
      });
    } else {
      items.forEach(item => wrap.appendChild(checkItem(item, labels, sec.id)));
    }
    checkChecklist.appendChild(wrap);
  });

  if (data.disclaimer) {
    const p = document.createElement('p');
    p.className = 'check-disclaimer';
    p.textContent = data.disclaimer;
    checkChecklist.appendChild(p);
  }
}

function checkRender(payload) {
  if (!payload || typeof payload !== 'object') return;
  checkState.payload = payload;
  const labels = Object.assign({}, payload.labels || {});
  checkState.labels = labels;
  const lang = payload.language || 'en';
  const rtl = lang === 'ar' || lang === 'ary-dz';
  checkPanel.setAttribute('dir', rtl ? 'rtl' : 'ltr');
  checkPanel.setAttribute('lang', lang === 'ary-dz' ? 'ar-DZ' : lang);
  checkApplyLabels(labels);
  setBetaLanguage(lang);

  checkFallback.hidden = !payload.fallback;
  checkFallback.textContent = payload.fallback ? (labels.fallback_notice || '') : '';

  const history = Array.isArray(payload.history) ? payload.history : (payload.steps || []);
  checkSteps.innerHTML = '';
  history.forEach(step => {
    const li = document.createElement('li');
    li.textContent = step;
    checkSteps.appendChild(li);
  });
  checkStepsWrap.hidden = history.length === 0;

  checkOptions.innerHTML = '';
  checkChecklist.innerHTML = '';
  checkResult.hidden = true;
  checkResult.classList.remove('refused');
  checkQuestion.hidden = true;
  checkStartBox.hidden = true;
  checkChecklist.hidden = true;
  checkRestartRow.hidden = false;

  const status = payload.status;
  if (status === 'question' && payload.question) {
    const q = payload.question;
    checkQuestion.hidden = false;
    checkQText.textContent = q.text || '';
    checkAnswerInput.value = '';
    (q.options || []).forEach(opt => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'check-option';
      btn.dataset.key = opt.key;
      btn.textContent = opt.label;
      btn.addEventListener('click', () => checkAnswer('answer', opt.key, q.fact_id));
      checkOptions.appendChild(btn);
    });
    checkStatus.textContent = '';
  } else if (status === 'checklist' && payload.checklist) {
    checkChecklist.hidden = false;
    renderCheckChecklist(payload.checklist, labels, payload.message || '');
    checkStatus.textContent = '';
  } else if (status === 'out_of_scope' || status === 'refused') {
    checkResult.hidden = false;
    if (status === 'refused') checkResult.classList.add('refused');
    checkMessage.textContent = payload.message || '';
    checkStatus.textContent = '';
  } else {
    checkStartBox.hidden = false;
    checkRestartRow.hidden = true;
  }
  checkSetBusy(false);
  const scroller = checkPanel.querySelector('.check-scroll');
  if (scroller) scroller.scrollTop = 0;
  // Show the latest plain-language agent step in the office bubble (desktop).
  if (Array.isArray(payload.steps) && payload.steps.length && window.innerWidth >= 760) {
    setBubble(escapeHtml(payload.steps[payload.steps.length - 1]), true);
  }
}

async function checkStart() {
  if (checkState.busy) return;
  const desc = checkDescription.value.trim();
  if (!desc) {
    checkStatus.textContent = 'Please describe your business.';
    checkDescription.focus();
    return;
  }
  checkSetBusy(true);
  checkStatus.textContent = '…';
  try {
    const next = await checkPost('/api/check/start', { description: desc });
    checkRender(next);
  } catch (err) {
    checkStatus.textContent = (err && err.message) || 'The check could not start.';
    checkSetBusy(false);
  }
}

async function checkAnswer(action, answer, factId) {
  if (checkState.busy) return;
  const payload = checkState.payload;
  const q = payload && payload.question;
  const fact = factId || (q && q.fact_id) || null;
  const body = { action: action };
  if (fact) body.fact_id = fact;
  if (action === 'answer') {
    const text = String(answer || '').trim();
    if (!text) {
      checkStatus.textContent = 'Please choose an option or type an answer.';
      checkAnswerInput.focus();
      return;
    }
    body.answer = text;
  }
  checkSetBusy(true);
  checkStatus.textContent = '…';
  try {
    const next = await checkPost('/api/check/answer', body);
    checkRender(next);
  } catch (err) {
    checkStatus.textContent = (err && err.message) || 'The check could not continue.';
    checkSetBusy(false);
  }
}

function checkResetLocal() {
  checkState.payload = null;
  checkDescription.value = '';
  checkOptions.innerHTML = '';
  checkChecklist.innerHTML = '';
  checkSteps.innerHTML = '';
  checkQuestion.hidden = true;
  checkChecklist.hidden = true;
  checkResult.hidden = true;
  checkResult.classList.remove('refused');
  checkStepsWrap.hidden = true;
  checkFallback.hidden = true;
  checkRestartRow.hidden = true;
  checkStartBox.hidden = false;
  checkStatus.textContent = '';
  checkSetBusy(false);
}

async function checkRestart() {
  if (checkState.busy) return;
  checkSetBusy(true);
  try { await checkPost('/api/check/reset', {}); } catch (e) {}
  checkResetLocal();
  checkDescription.focus();
}

function closeCheckPanelForAsk() {
  if (checkPanel.hidden) return;
  checkPanel.hidden = true;
  checkToggle.setAttribute('aria-expanded', 'false');
  checkApplyLabels(checkState.labels || {});
  updateCamera();
}

checkToggle.addEventListener('click', () => {
  const opening = checkPanel.hidden;
  if (opening) {
    // Only one side panel at a time on small screens and on desktop.
    answerCard.classList.remove('show');
  }
  checkPanel.hidden = !opening;
  checkToggle.setAttribute('aria-expanded', opening ? 'true' : 'false');
  checkApplyLabels(checkState.labels || {});
  if (opening) {
    if (checkState.payload) checkRender(checkState.payload);
    else checkDescription.focus();
  } else {
    checkToggle.focus();
  }
  updateCamera();
});
checkClose.addEventListener('click', () => {
  checkPanel.hidden = true;
  checkToggle.setAttribute('aria-expanded', 'false');
  checkApplyLabels(checkState.labels || {});
  checkToggle.focus();
  updateCamera();
});
checkStartBtn.addEventListener('click', checkStart);
checkDescription.addEventListener('keydown', e => {
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); checkStart(); }
});
checkAnswerBtn.addEventListener('click', () => checkAnswer('answer', checkAnswerInput.value));
checkAnswerInput.addEventListener('keydown', e => {
  if (e.key === 'Enter') { e.preventDefault(); checkAnswer('answer', checkAnswerInput.value); }
});
checkSkipBtn.addEventListener('click', () => checkAnswer('skip'));
checkBuildBtn.addEventListener('click', () => checkAnswer('build'));
checkRestartBtn.addEventListener('click', checkRestart);

/* ---------- start ---------- */
window.__officeReady = true;
window.__officeDebug = () => ({
  state,
  talking,
  twist: Number(torso.rotation.y.toFixed(3)),
  poseLeft: Math.max(0, Math.round(poseUntil - Date.now())),
  scale: worker.scale.x,
  pos: { x: Number(worker.position.x.toFixed(2)), z: Number(worker.position.z.toFixed(2)) },
  mode,
  routineKind: routine ? routine.kind : null,
  routineStep: routine ? routine.steps[routine.i].type : null,
  routineT: routine ? Number(routine.t.toFixed(2)) : null,
  carryingCup,
  yaw: Number(worker.rotation.y.toFixed(3)),
  hipY: Number(cur.hipY.toFixed(3)),
  hipL: Number(cur.hipL.toFixed(3)),
  kneeL: Number(cur.kneeL.toFixed(3)),
  aRx: Number(cur.aRx.toFixed(3)),
  eRx: Number(cur.eRx.toFixed(3)),
  cameraFrame
});
window.__officePause = (v) => { paused = !!v; return paused; };
window.__officeAuto = (v) => {
  autoEnabled = !!v;
  if (!autoEnabled) { clearTimeout(routineTimer); clearTimeout(idleTimer); }
  return autoEnabled;
};
window.__officeStartRoutine = (kind = 'coffee') => { startRoutine(kind); return window.__officeDebug(); };
window.__officeScreen = () => {
  headAnchor.getWorldPosition(projectVec);
  projectVec.project(camera);
  return {
    x: (projectVec.x * 0.5 + 0.5) * window.innerWidth,
    y: (-projectVec.y * 0.5 + 0.5) * window.innerHeight
  };
};
window.__officeSeek = (t) => { if (routine) routine.t = t; return routine ? routine.t : null; };
window.__officePrayerTimes = () => {
  const ps = prayerState();
  const out = {};
  for (const name of PRAYER_NAMES) out[name] = formatPrayerTime(ps.times[name]);
  return {
    times: out,
    raw: ps.times,
    active: ps.active ? ps.active.name : null,
    activeStart: ps.active ? ps.active.start : null,
    next: ps.next.name,
    nextTime: formatPrayerTime(ps.next.start),
    minutesNow: ps.now.minutes
  };
};
window.__officePrayerState = prayerState;
window.__officeActivity = (name) => {
  // Jump straight to a break pose, used for visual verification.
  setBubble('', false);
  interruptRoutine();
  if (name === 'coffee') {
    worker.position.set(HOME.x, 0, HOME.z);
    worker.rotation.y = 0;
    bodyYawTgt = 0;
    mode = 'act';
    routine = { i: 0, t: 6, kind: 'coffee', steps: [{ type: 'coffeeSit', dur: COFFEE_DURATION }] };
    enterStep(routine.steps[0]);
    coffeeCup.visible = true;
    phone.visible = true;
    counterCup.visible = false;
  } else if (name === 'play') {
    worker.position.set(GAME_SPOT.x, 0, GAME_SPOT.z);
    worker.rotation.y = GAME_SPOT.face;
    bodyYawTgt = GAME_SPOT.face;
    mode = 'act';
    routine = { i: 0, t: 6, kind: 'play', steps: [{ type: 'play', dur: GAME_DURATION }] };
    enterStep(routine.steps[0]);
    controller.visible = true;
  } else {
    worker.position.set(PRAY_SPOT.x, 0, PRAY_SPOT.z);
    worker.rotation.y = PRAY_SPOT.face;
    bodyYawTgt = PRAY_SPOT.face;
    mode = 'act';
    routine = { i: 0, t: 9, kind: 'pray', steps: [{ type: 'pray', dur: 30.5 }] };
    enterStep(routine.steps[0]);
    prayerMat.visible = true;
  }
  return window.__officeDebug();
};
window.__officeTick = (steps = 40, dt = 0.05) => {
  for (let i = 0; i < steps; i++) update(dt);
  positionBubble();
  renderer.render(scene, camera);
  return window.__officeDebug();
};
document.getElementById('loading').classList.add('hidden');
setState('idle');
setBubble('Welcome! Ask me about creating your startup in Algeria or using customer data.', true);
clearTimeout(bubbleTimer);
bubbleTimer = setTimeout(() => {
  if (state === 'idle' && !routine) setBubble('', false);
}, 9000);
updatePrayerChip();
scheduleRoutine(12000);
animate();

// Optional deep link: /office?q=... asks the question on load.
const initialQuestion = new URLSearchParams(location.search).get('q');
if (initialQuestion && initialQuestion.trim()) {
  ask(initialQuestion.trim());
}
</script>
</body>
</html>
"""
