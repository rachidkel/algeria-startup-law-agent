# LexDZ — Algeria Startup & Data Law Assistant

[![CI](https://github.com/rachidkel/algeria-startup-law-agent/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/rachidkel/algeria-startup-law-agent/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A multilingual AI agent (**Arabic, French, English and Algerian Darija**) that answers founders' questions about **starting and running a startup in Algeria** and **complying with Algerian personal-data protection and e-commerce laws**.

It answers in exactly four short labelled lines, grounds every reply in a local legal corpus, shows the **Article summary** behind each answer, and runs as a text chat or as a fully local **low-poly 3D isometric office** with a reactive agent.

![LexDZ 3D office with an answer card and the Article summary proof drawer open](docs/screenshots/office-3d.jpg)

## Highlights

- **Four-line answers in the user's language** — direct answer, obligation, consequence if ignored, and sources. Refuses requests to falsify documents, evade the ANPDP, or hide personal data: deterministic regex rules run first (and remain the offline fallback), and when a live model is connected an intent classifier also catches rephrased evasion requests. Offline Arabic and Darija answers are Arabic-only (no English sentences or English law names leak in). Breach questions first state that Art. 43 applies to service providers on public electronic communications networks open to the public (who must notify the ANPDP without delay), then tell non-providers to secure the data, record what happened and ask a lawyer whether to notify.
- **Streaming answers** — the text chat and the 3D office consume `POST /api/ask/stream` (Server-Sent Events) and show the answer as it is generated, with a graceful fallback to the plain JSON endpoint.
- **Article-summary proof** — each answer returns matching **Article summaries** (`ملخص المادة`) from the local corpus with an official portal link, and the UI separates "N article summaries" from "retrieved context only". They summarise the article and are not certified verbatim JORADP wording; the proof drawer and answer card mirror right-to-left for Arabic/Darija.
- **Honest legal framing** — both interfaces carry an informational-only / not-legal-advice note pointing to JORADP; fines, prison terms and articles are never invented.
- **3D isometric office** — a young agent works at his desk, greets you, types while checking the law, and lives an office day: 3-minute coffee break, 2-minute PlayStation session, and prayer on the mat at the real Algiers prayer times. Drag to orbit, scroll to zoom, ask by voice or text. On phones the answer card becomes a compact bottom sheet and the camera re-frames the whole office above it.
- **Private per-browser sessions** — each visitor gets an HttpOnly `lexdz_sid` cookie and an isolated conversation history (in-memory, 2-hour TTL).
- **Resilient by design** — Gemini is the default live provider with retries/backoff and model fallbacks; if the provider still fails or no API key is configured, the grounded offline synthesizer answers instead, the UI shows a visible "offline fallback" notice, and a bounded TTL cache serves repeated fresh questions instantly. The 3D page uses a vendored Three.js module, so it works without a CDN.
- **Hardened local server** — per-IP rate limits, security headers, question-size guards, and `/api/ingest` that always requires a matching `X-Admin-Token` (even on localhost; unset token disables ingestion).
- **Tested and evaluated** - 46 core automated tests, 5 Playwright UI smoke tests, and a 25-question golden evaluation across EN / FR / AR / Darija, run in CI on Python 3.11 and 3.12.

## Screenshots

**Answer card with the Article summary proof drawer open** — English and Arabic (card and proof mirrored right-to-left) — and **mobile layout**:

<p align="center">
  <img src="docs/screenshots/answer-card.png" width="300" alt="Answer card showing the four labelled lines, article summary count and not-legal-advice note" />
  &nbsp;&nbsp;
  <img src="docs/screenshots/answer-card-rtl.png" width="300" alt="Arabic answer card mirrored right-to-left with the Arabic proof drawer open" />
  &nbsp;&nbsp;
  <img src="docs/screenshots/mobile-office.png" width="200" alt="LexDZ 3D office on a 390px mobile viewport" />
</p>

**Arabic answer in the 3D office** (right-to-left card and proof drawer):

![Arabic answer in the 3D office with a right-to-left answer card and proof drawer](docs/screenshots/office-rtl.jpg)

**Text chat with the same proof drawer and disclaimer:**

![Text chat with Article summary proof and disclaimer](docs/screenshots/chat-proof.jpg)

**Office routines — coffee break, PlayStation session and prayer:**

<p align="center">
  <img src="docs/media/office-routines.gif" width="420" alt="Office routines: coffee break, PlayStation session and prayer on the mat" />
</p>

## What Is Collected & Reviewed (`knowledge/`)

Only sources actually compared with official JORADP texts are called compared; the rest are marked as secondary summaries. `knowledge/manifest.json` records `review_status`, `last_reviewed`, and the compared / not-compared lists for every document, plus a top-level `source_review` summary.

- `01_startup_labels_20_254_25_311.md` — Executive Decree `20-254` & Executive Decree `25-311` (1 Dec 2025, JORADP No. 81 of 7 Dec 2025): Startup (4 years, renewable once, ≤ 8 yrs, ≤ 250 employees), Scale-up (Arts. 31 bis 2–31 bis 7: 4 years renewable, ≥ 20% turnover growth over 3 yrs, ≥ 3% R&D, 30-day review + 15-day cure), Innovative Project, Incubator (5 years renewable), and `Law 22-09` SAS.
- `02_company_creation_legal_forms.md` — `EURL`, `SARL` (`Law 15-20` abolished statutory minimum capital vs bank deposit practice), `SPA`, `SAS/SPAS`, CNRC/Notary/NIF/CASNOS/CNAS workflow, and foreign ownership (`2020 Finance Law` + `Investment Law 22-18`).
- `03_data_protection_18_07_25_11.md` — `Law 18-07` as amended by `Law 25-11` (24 July 2025; both compared with official JORADP texts), including Law 25-11 Art. 2 changes to Law 18-07 Arts. 3 and 6 (new definitions; national defence/security exclusion), new Art. 27 bis (ANPDP regional control and audit poles), mandatory DPO designation with contact details sent to the ANPDP (Art. 41 bis), processing register (Art. 41 bis 2) and automated operations log (Art. 41 bis 3) with no specific penalty stated in Law 25-11, `ANPDP Deliberation No. 01` (24 Dec 2025) on DPOs (secondary reference, not compared with JORADP), Art. 7 explicit consent, `espace-rt.anpdp.dz` declarations/authorizations, Art. 38 security, Art. 43 breach notification — addressed to **service providers on public electronic communications networks open to the public**, a scope Law 25-11 did not widen — Arts. 44–45 cross-border transfers, and Arts. 55/56/65/66/67 penalties. Title V bis (Arts. 45 bis–45 bis 14, including the 5-day breach notice in Art. 45 bis 8 and DPIA in Art. 45 bis 6) applies only to law-enforcement processing, not ordinary startup data. ANPDP portal rules and adequacy lists are dynamic and must be checked on the portal.
- `04_ecommerce_and_digital_18_05.md` — `Law 18-05` on E-Commerce (Art. 8 hosting in Algeria + `.com.dz` domain only, Art. 9 national e-supplier file and CNRC domain deposit, Arts. 10–12 offer/contract, Art. 25 registers; Art. 38 fine only for Art. 5 breaches, Art. 39 for Arts. 11–12, Art. 42 domain suspension), `Law 18-04`, and `Order 09-04`.
- `05_taxes_auto_entrepreneur_social_security.md` — Finance Laws 2024–2026 (`TAP` abolished, 4-year + 2-year Startup exemption under Art. 100 LF 2026), `Auto-Entrepreneur` (`Law 22-23` / `anae.dz` / 0.5% IFU / CNRC exemption), `CASNOS`, and `CNAS`.
- `06_official_portals_and_gaps.md` — Official portals & dynamic rules requiring pre-filing verification.
- `ar_01_startup_and_corporate.md` & `ar_02_data_protection_and_ecommerce.md` — Arabic legal reference guides (`20-254`/`25-311` and `18-07`/`25-11` compared with official JORADP texts; `22-09`, `22-18`, `22-23`, `15-20`, Finance Law 2026 incentives, the ANPDP Deliberation and the Arabic summary of `18-05` are secondary summaries not compared with JORADP).
- `knowledge/articles.json` — 37 article records: **34 compared with official JORADP texts** (Law 18-07: 18; Law 25-11: 4; Law 18-05: 7; Decree 20-254: 4; Decree 25-311: 1) and **3 secondary summaries not compared with JORADP** (Law 22-09 SAS, Law 22-18 Investment, Law 22-23 Auto-Entrepreneur). Each record has a law code, article number, Arabic/English titles and summaries, and an official portal, and is indexed into SQLite FTS5 at startup (`knowledge/legal_index.db` is generated and git-ignored).
- `knowledge/custom/` — Drop-in folder (or use `python -m src.ingest` / Web UI **"Add Arabic Data"**) to ingest Arabic/French/English articles and immediately query them.
- `knowledge/pdfs/` — Drop official JORADP PDFs here to automatically index and cite primary text pages.

The knowledge base currently holds **8 curated documents + 1 official portal snapshot**, split into **34 retrieval chunks**, with a manifest `last_reviewed` date of **2026-12-23**. Per-document `review_status` (6 `partially_joradp_compared`, 2 `secondary_summary_not_joradp_compared`) and the explicit compared / not-compared source lists live in `knowledge/manifest.json`.

## Answer Format

Every answer is intentionally ultra-short and uses exactly four labelled lines (translated into the user's language):

```
**From your question:** <1–2 sentence direct answer>
**What you must do:** <the obligation in one sentence>
**If you don't:** <fine / shutdown / loss of status / possible jail, only if the sources say so>
**I got it from:** <law/decree + article + official portal>
```

- Arabic: `**من سؤالك:**` / `**ما يجب عليك فعله:**` / `**إذا لم تفعل:**` / `**أخذته من:**`
- Darija: `**من سؤالك:**` / `**واش لازم تدير:**` / `**إذا ما درتوش:**` / `**لقيتها في:**`
- French: `**D'après votre question :**` / `**Ce que vous devez faire :**` / `**Si vous ne le faites pas :**` / `**Je l'ai trouvé dans :**`

Breach questions (`leaked`, `breach`, `fuite`, `تسرب`, …) first state that Art. 43 applies to service providers on public electronic communications networks open to the public and that those providers must notify the ANPDP without delay. If the user is not such a provider, the answer says Art. 43 may not apply: secure the data, record what happened, and ask a lawyer whether to notify; they also remind controllers of the mandatory DPO/contact details sent to the ANPDP (Art. 41 bis), processing register (Art. 41 bis 2) and automated operations log (Art. 41 bis 3), noting that Law 25-11 states no specific penalty for these. They note that Law 25-11 did not widen Art. 43 and that the 5-day deadline in Art. 45 bis 8 covers law-enforcement processing only, not startups.

Database and personal-data answers in all four languages include the mandatory DPO and contact details sent to the ANPDP (Art. 41 bis), the processing register (Art. 41 bis 2) and the automated operations log (Art. 41 bis 3), with no invented penalty for missing them.

The obligations and consequences come from `src/obligations.py` (grounded in the curated knowledge files) and are injected into both the LLM prompt and the offline synthesizer. Labels are canonicalized to the detected language after generation (`canonicalize_labels` in `src/llm_client.py`), so a Darija answer never drifts into MSA labels or vice versa. Prison terms and fine amounts are never invented: the agent says "possible imprisonment" only where the sources report criminal penalties.

## Quick Start

Requires **Python 3.11+**. Works on Windows, Linux and macOS.

```bash
python -m pip install -r requirements.txt
```

1. **Run the CLI** (works immediately in grounded offline mode, or copy `.env.example` to `.env` and add `GEMINI_API_KEY`, `OPENAI_API_KEY`, or `ANTHROPIC_API_KEY`):
   ```bash
   python -m src.cli
   ```
   Or ask a single question:
   ```bash
   python -m src.cli --ask "Can I store my customers' phone numbers on AWS?"
   ```
   With no API key the agent runs offline. With Gemini configured, `.env` defaults to `GEMINI_MODEL=gemini-3.5-flash-lite`; the client also falls back across `gemini-3.1-flash-lite` and `gemini-3.8-flash` if the preferred model is unavailable.
2. **Run the Web Chat UI:**
   ```bash
   python -m src.web
   ```
   Then open `http://127.0.0.1:8000` for the text chat, or `http://127.0.0.1:8000/office` for the 3D office.
3. **Use the 3D office:**
   - The agent types at his desk while thinking, then turns to you, nods and waves while reading the answer.
   - When you leave him alone he lives a normal office day: he fetches a coffee and sits back down to sip it while scrolling his phone for 3 minutes, or sits on the gaming chair for a 2-minute PlayStation session on the wall TV.
   - The prayer is not random: the page computes the real prayer times for Algiers (Fajr, Dhuhr, Asr, Maghrib, Isha). When the adhan window opens, he stops whatever he is doing, prays two rakats on the mat, and then returns to his desk. The HUD chip shows the next prayer, or "Prayer now" during the window.
   - Asking a question brings him straight back to the desk before he answers. The answer streams into the card while it is generated.
   - Drag to orbit the camera and scroll to zoom.
   - Click 🎙 and allow the microphone to ask by voice (Chrome/Edge), or type your question.
   - Click 🔊 to toggle the spoken answer; the answer card on the right always shows the four-line answer, proof drawer and disclaimer. On a phone the card docks at the bottom and the camera re-frames so the office stays visible above it.
   - The page uses the vendored `static/three.module.js`, so it works fully offline.
   - Branding: the full LexDZ logo (`static/logo-2026-full.svg`) hangs as a lit wall sign in the office, and the icon (`static/logo-2026-icon.svg`) is used for the favicon and the header/HUD brand mark on both pages.
   - Deep link: `/office?q=How%20do%20I%20get%20the%20startup%20label%3F` asks that question on load.
4. **Trust and sessions:**
   - Each browser gets its own `lexdz_sid` HttpOnly, SameSite=Lax cookie (2-hour TTL, max 200 sessions) and its own conversation history; visitors never share context. Use **Reset** to clear only your session. Ingested custom texts are shared in the knowledge base.
   - Answers show an **Article summary (N)** drawer with the article title, the summary stored in the local corpus and the official portal link. The meta chip counts article summaries; "Retrieved context only" means no article record was matched. Summaries are not certified verbatim JORADP wording — the disclaimer points users to JORADP for the official text.
   - Both pages carry an informational-only / not-legal-advice note pointing to JORADP.
   - If the LLM provider errors or all fallback models are unavailable (503/429/timeout), the answer is produced by the offline synthesizer instead of failing, and the UI displays an **offline fallback** notice instead of hiding the degradation.
   - Fresh repeated questions are served from a bounded TTL/LRU cache (`ANSWER_CACHE_TTL_SECONDS`, default 10 minutes); the cache is cleared when the knowledge base is reloaded or new data is ingested.
5. **Evaluate answer quality:**
   ```bash
   python scripts/eval_answers.py --mode offline   # fast, free, deterministic
   python scripts/eval_answers.py --mode live      # configured LLM (.env), real latency
   python scripts/eval_answers.py --mode live --only en-aws-phone --strict --json eval/last_run.json
   ```
   `eval/golden.json` holds 25 golden questions across English, French, Arabic and Darija (including refusal cases and a data-breach case). Each item is scored on language detection, the four labelled lines in the expected language/order, refusal behaviour, expected law citations and latency.
6. **Run tests:**
   ```bash
   python -m pytest -q
   ```

## API

| Endpoint | Purpose |
| --- | --- |
| `POST /api/ask` | JSON answer: `answer`, `language`, `mode`, `citations`, `portals`, `article_evidence`, `fallback_reason`, `cached` |
| `POST /api/ask/stream` | Server-Sent Events (`status`, `delta`, `done`) for live streaming; the `done` event carries the full JSON payload |
| `POST /api/ingest` | Index custom Arabic/French/English legal text. Always requires a matching `X-Admin-Token` header; if `LEXDZ_ADMIN_TOKEN` is unset, ingestion is disabled (401) |
| `POST /api/reset` | Clear the current browser session's conversation history |
| `GET /api/health` | Provider, chunk count, and active security/limit settings |

Both ask endpoints accept `{"question": "..."}` and share a per-IP rate limit (`RATE_LIMIT_ASK_PER_MINUTE`, default 30/min) that returns `429` with `Retry-After`. Ingestion has its own limit (`RATE_LIMIT_INGEST_PER_MINUTE`, default 10/min).

## How It Works

```
question
  → guardrails (language detection, evasion/fake-document refusal, intake questions)
  → query planner (simple / exact-article / complex multi-reference)
  → hybrid retrieval (34 knowledge chunks) + SQLite FTS5 article lookup (36 articles)
  → obligations + citations + verifier
  → answer cache check for fresh questions (TTL/LRU)
  → Gemini streaming with retries + model fallbacks (or offline grounded synthesizer)
  → four-label canonicalizer + Arabic-only offline synthesis
  → API response with answer, citations, portals, article_evidence and fallback_reason
  → text chat or 3D office answer card + proof drawer
```

| Path | Role |
| --- | --- |
| `src/guardrails.py` | Language detection (EN/FR/AR/Darija), deterministic evasion/fake-document refusal rules and the offline fallback; live provider intent classification (`classify_evasion_intent`) catches rephrasings |
| `src/query_planner.py`, `src/retriever.py`, `src/article_store.py` | Multi-reference planning, hybrid retrieval and exact-article SQLite FTS5 lookup |
| `src/obligations.py`, `src/verifier.py` | Grounded duties/consequences and citation verification |
| `src/llm_client.py` | Gemini streaming + retries/model fallbacks, provider fallbacks, label canonicalization, Arabic-only offline synthesizer |
| `src/agent.py` | Orchestrator with per-caller history, bounded answer cache, `fallback_reason` and `article_evidence` |
| `src/web.py`, `src/office_ui.py` | Local web server (SSE, rate limits, security headers, ingest auth), per-session cookies, text chat and 3D office |
| `scripts/eval_answers.py`, `eval/golden.json` | Golden-question evaluation harness |
| `tests/` | 46 core unit/integration tests + 5 Playwright UI smoke tests (sessions, evidence, guardrails, breach scope, Law 25-11 DPO/register/log duties, model intent classifier, fallback, streaming, cache, limits, ingest auth, evaluation) |

## Quality & CI

`.github/workflows/ci.yml` runs on every push and pull request to `main` (and can be started manually):

- **Tests + offline eval** on Python **3.11** and **3.12** (`ubuntu-latest`):
  - `python -m compileall -q src scripts tests`
  - `python -m pytest -q` - **51 tests** (the 5 Playwright UI tests skip when Playwright is not installed)
  - `python scripts/eval_answers.py --mode offline --strict` — **25/25 golden questions**, scored on format, language, refusal and law citations
- **UI smoke** on Python **3.12** with Playwright Chromium: `python -m pytest tests/test_ui_smoke.py -q` covers desktop office, Arabic RTL answer + proof, mobile bottom-sheet framing (office stays visible above the card, no horizontal overflow), streamed chat formatting, and the visible fallback notice.

CI forces `LLM_PROVIDER=offline`: no API keys are needed, nothing is billed, and results are deterministic. Live-provider evaluation is optional and manual because it needs a real key and network access.

## Security, Privacy & Limits

- **No secrets in Git.** `.env`, `knowledge/legal_index.db`, caches and `eval/last_*.json` are git-ignored; `.env.example` is the tracked template. Never commit a real API key.
- **Ingestion is protected.** `/api/ingest` always requires an `X-Admin-Token` header matching `LEXDZ_ADMIN_TOKEN`, even from loopback addresses; when the token is unset ingestion is disabled (401). `/api/health` reports `admin_token_required: true`. The server binds to `127.0.0.1` by default; add TLS/reverse-proxy auth before exposing it.
- **Abuse and input limits.** Per-IP sliding-window rate limits return `429` with `Retry-After`; questions are capped at 4,000 characters and ingest bodies at 2 MB. Responses carry CSP, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` and `Permissions-Policy` headers.
- **Sessions are in-memory.** They expire after 2 hours of inactivity and are lost on restart. They isolate conversations, not the shared knowledge base.
- **Corpus scope.** The answer quality is bounded by the 37 curated article records (34 compared with official JORADP texts, 3 secondary summaries) and 34 chunks listed above; dynamic rules (fees, thresholds, portal procedures) must be re-verified on official portals. The Article summary drawer shows what the local corpus contains — article summaries, not certified verbatim JORADP text and not a live JORADP lookup.
- **Informational only.** This project is not legal advice and is not affiliated with ANPDP, CNRC, startup.dz or any Algerian authority. Always verify the current official text before acting.

## License

[MIT](LICENSE) © 2026 Kellil Rachid Anis.
