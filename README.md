# LexDZ — Algeria Startup & Data Law Assistant

[![CI](https://github.com/rachidkel/algeria-startup-law-agent/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/rachidkel/algeria-startup-law-agent/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A multilingual AI agent (**Arabic, French, English and Algerian Darija**) that answers founders' questions about **starting and running a startup in Algeria** and **complying with Algerian personal-data protection and e-commerce laws**.

It answers in exactly four short labelled lines, grounds every reply in a local legal corpus, shows the **exact article text** behind each answer, and runs as a text chat or as a fully local **low-poly 3D isometric office** with a reactive agent.

![LexDZ 3D office with an answer card and the exact-article proof drawer open](docs/screenshots/office-3d.jpg)

## Highlights

- **Four-line answers in the user's language** — direct answer, obligation, consequence if ignored, and sources. Refuses requests to falsify documents, evade the ANPDP, or hide personal data.
- **Exact-article proof** — each answer returns the matching article text from the local corpus with an official portal link, and the UI separates "N exact articles" from "retrieved context only".
- **Honest legal framing** — both interfaces carry an informational-only / not-legal-advice note pointing to JORADP; fines, prison terms and articles are never invented.
- **3D isometric office** — a young agent works at his desk, greets you, types while checking the law, and lives an office day: 3-minute coffee break, 2-minute PlayStation session, and prayer on the mat at the real Algiers prayer times. Drag to orbit, scroll to zoom, ask by voice or text.
- **Private per-browser sessions** — each visitor gets an HttpOnly `lexdz_sid` cookie and an isolated conversation history (in-memory, 2-hour TTL).
- **Resilient by design** — Gemini is the default live provider; if the provider fails or no API key is configured, the grounded offline synthesizer answers instead. The 3D page uses a vendored Three.js module, so it works without a CDN.
- **Tested and evaluated** — 23 automated tests and a 19-question golden evaluation across EN / FR / AR / Darija, run in CI on Python 3.11 and 3.12.

## Screenshots

**Answer card with the exact-article proof drawer open** (3D office) and **mobile layout**:

<p align="center">
  <img src="docs/screenshots/answer-card.png" width="340" alt="Answer card showing the four labelled lines, exact-article count and not-legal-advice note" />
  &nbsp;&nbsp;&nbsp;
  <img src="docs/screenshots/mobile-office.png" width="230" alt="LexDZ 3D office on a 390px mobile viewport" />
</p>

**Text chat with the same proof drawer and disclaimer:**

![Text chat with exact article proof and disclaimer](docs/screenshots/chat-proof.jpg)

**Office routines — coffee break, PlayStation session and prayer:**

<p align="center">
  <img src="docs/media/office-routines.gif" width="420" alt="Office routines: coffee break, PlayStation session and prayer on the mat" />
</p>

## What Was Collected & Verified (`knowledge/`)

- `01_startup_labels_20_254_25_311.md` — Executive Decree `20-254` & Executive Decree `25-311` (1 Dec 2025): Startup (4 years, renewable once, <= 8 yrs, <= 250 employees), Scale-up (4 years, renewable, >= 20% turnover growth over 3 yrs, >= 3% R&D), Innovative Project, Incubator, and `Law 22-09` SAS.
- `02_company_creation_legal_forms.md` — `EURL`, `SARL` (`Law 15-20` abolished statutory minimum capital vs bank deposit practice), `SPA`, `SAS/SPAS`, CNRC/Notary/NIF/CASNOS/CNAS workflow, and foreign ownership (`2020 Finance Law` + `Investment Law 22-18`).
- `03_data_protection_18_07_25_11.md` — `Law 18-07` & `Law 25-11` (24 July 2025), `ANPDP Deliberation No. 01` (24 Dec 2025) on DPOs, Art. 7 explicit consent, `espace-rt.anpdp.dz` declarations/authorizations, Art. 45 bis 8 (5-day breach notification), Art. 44–45 cross-border transfers & data sovereignty, and Art. 67 penalties.
- `04_ecommerce_and_digital_18_05.md` — `Law 18-05` on E-Commerce (Art. 8 local hosting in Algeria + `.com.dz`/`.dz` domain, Art. 9 CNRC domain deposit, Art. 5/38/42 penalties), `Law 18-04`, and `Order 09-04`.
- `05_taxes_auto_entrepreneur_social_security.md` — Finance Laws 2024–2026 (`TAP` abolished, 4-year + 2-year Startup exemption under Art. 100 LF 2026), `Auto-Entrepreneur` (`Law 22-23` / `anae.dz` / 0.5% IFU / CNRC exemption), `CASNOS`, and `CNAS`.
- `06_official_portals_and_gaps.md` — Official portals & dynamic rules requiring pre-filing verification.
- `ar_01_startup_and_corporate.md` & `ar_02_data_protection_and_ecommerce.md` — Verified Arabic legal reference guides (covering `المادة` citations, `20-254`/`25-311`, `22-09`, `22-18`, `22-23`, `18-07`/`25-11`, and `18-05`).
- `knowledge/articles.json` — 22 exact article records (law code, article number, titles and text in Arabic/English, official portal) indexed into SQLite FTS5 at startup (`knowledge/legal_index.db` is generated and git-ignored).
- `knowledge/custom/` — Drop-in folder (or use `python -m src.ingest` / Web UI **"Add Arabic Data"**) to ingest Arabic/French/English articles and immediately query them.
- `knowledge/pdfs/` — Drop official JORADP PDFs here to automatically index and cite primary text pages.

The knowledge base currently holds **8 curated documents + 1 official portal snapshot**, split into **32 retrieval chunks**, with a manifest `last_verified` date of **2026-12-09**. See `knowledge/manifest.json`.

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
   - Asking a question brings him straight back to the desk before he answers.
   - Drag to orbit the camera and scroll to zoom.
   - Click 🎙 and allow the microphone to ask by voice (Chrome/Edge), or type your question.
   - Click 🔊 to toggle the spoken answer; the answer card on the right always shows the four-line answer, proof drawer and disclaimer.
   - The page uses the vendored `static/three.module.js`, so it works fully offline.
   - Branding: the full LexDZ logo (`static/logo-2026-full.svg`) hangs as a lit wall sign in the office, and the icon (`static/logo-2026-icon.svg`) is used for the favicon and the header/HUD brand mark on both pages.
   - Deep link: `/office?q=How%20do%20I%20get%20the%20startup%20label%3F` asks that question on load.
4. **Trust and sessions:**
   - Each browser gets its own `lexdz_sid` HttpOnly, SameSite=Lax cookie (2-hour TTL, max 200 sessions) and its own conversation history; visitors never share context. Use **Reset** to clear only your session. Ingested custom texts are shared in the knowledge base.
   - Answers show an **Exact article text (N)** drawer with the article title, the verbatim corpus text and the official portal link. The meta chip counts exact article matches; "Retrieved context only" means no exact article was matched.
   - Both pages carry an informational-only / not-legal-advice note pointing to JORADP.
   - If the LLM provider errors or all fallback models are unavailable (503/429/404), the answer is produced by the offline synthesizer instead of failing.
5. **Evaluate answer quality:**
   ```bash
   python scripts/eval_answers.py --mode offline   # fast, free, deterministic
   python scripts/eval_answers.py --mode live      # configured LLM (.env), real latency
   python scripts/eval_answers.py --mode live --only en-aws-phone --strict --json eval/last_run.json
   ```
   `eval/golden.json` holds 19 golden questions across English, French, Arabic and Darija (including refusal cases). Each item is scored on language detection, the four labelled lines in the expected language/order, refusal behaviour, expected law citations and latency.
6. **Run tests:**
   ```bash
   python -m pytest -q
   ```

## How It Works

```
question
  → guardrails (language detection, evasion/fake-document refusal, intake questions)
  → query planner (simple / exact-article / complex multi-reference)
  → hybrid retrieval (32 knowledge chunks) + SQLite FTS5 exact-article lookup (22 articles)
  → obligations + citations + verifier
  → Gemini (or offline grounded synthesizer) + four-label canonicalizer
  → API response with answer, citations, portals and article_evidence
  → text chat or 3D office answer card + proof drawer
```

| Path | Role |
| --- | --- |
| `src/guardrails.py` | Language detection (EN/FR/AR/Darija) and refusal rules |
| `src/query_planner.py`, `src/retriever.py`, `src/article_store.py` | Multi-reference planning, hybrid retrieval and exact-article SQLite FTS5 lookup |
| `src/obligations.py`, `src/verifier.py` | Grounded duties/consequences and citation verification |
| `src/llm_client.py` | Gemini resilient client, provider fallbacks, label canonicalization, offline synthesizer |
| `src/agent.py` | Orchestrator with per-caller conversation history and `article_evidence` |
| `src/web.py`, `src/office_ui.py` | Local web server, per-session cookies, text chat and 3D office |
| `scripts/eval_answers.py`, `eval/golden.json` | Golden-question evaluation harness |
| `tests/` | 23 unit/integration tests (sessions, evidence, guardrails, fallback, evaluation) |

## Quality & CI

`.github/workflows/ci.yml` runs on every push and pull request to `main` (and can be started manually):

- Python **3.11** and **3.12** on `ubuntu-latest`
- `python -m compileall -q src scripts tests`
- `python -m pytest -q` — **23 tests**
- `python scripts/eval_answers.py --mode offline --strict` — **19/19 golden questions**, scored on format, language, refusal and law citations

CI forces `LLM_PROVIDER=offline`: no API keys are needed, nothing is billed, and results are deterministic. Live-provider evaluation is optional and manual because it needs a real key and network access.

## Security, Privacy & Limits

- **No secrets in Git.** `.env`, `knowledge/legal_index.db`, caches and `eval/last_*.json` are git-ignored; `.env.example` is the tracked template. Never commit a real API key.
- **Sessions are in-memory.** They expire after 2 hours of inactivity and are lost on restart. They isolate conversations, not the shared knowledge base.
- **Local-first admin endpoints.** `/api/ingest` writes shared custom data and is unauthenticated; the server binds to `127.0.0.1` by default. Put authentication and HTTPS in front before exposing it to the internet.
- **Corpus scope.** The answer quality is bounded by the 22 curated articles and 32 chunks listed above; dynamic rules (fees, thresholds, portal procedures) must be re-verified on official portals. The proof drawer shows what the local corpus contains, not a live JORADP lookup.
- **Informational only.** This project is not legal advice and is not affiliated with ANPDP, CNRC, startup.dz or any Algerian authority. Always verify the current official text before acting.

## License

[MIT](LICENSE) © 2026 Kellil Rachid Anis.
