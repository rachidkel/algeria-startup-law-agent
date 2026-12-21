# Algeria Startup & Data Law Assistant

A multilingual AI agent (Arabic, French, English, and Algerian Darija) that answers founders' questions about **starting and running a startup in Algeria** and **complying with Algerian personal data protection & e-commerce laws**.

## What Was Collected & Verified (`knowledge/`)
- `01_startup_labels_20_254_25_311.md` — Executive Decree `20-254` & Executive Decree `25-311` (1 Dec 2025): Startup (4 years, renewable once, <= 8 yrs, <= 250 employees), Scale-up (4 years, renewable, >= 20% turnover growth over 3 yrs, >= 3% R&D), Innovative Project, Incubator, and `Law 22-09` SAS.
- `02_company_creation_legal_forms.md` — `EURL`, `SARL` (`Law 15-20` abolished statutory minimum capital vs bank deposit practice), `SPA`, `SAS/SPAS`, CNRC/Notary/NIF/CASNOS/CNAS workflow, and foreign ownership (`2020 Finance Law` + `Investment Law 22-18`).
- `03_data_protection_18_07_25_11.md` — `Law 18-07` & `Law 25-11` (24 July 2025), `ANPDP Deliberation No. 01` (24 Dec 2025) on DPOs, Art. 7 explicit consent, `espace-rt.anpdp.dz` declarations/authorizations, Art. 45 bis 8 (5-day breach notification), Art. 44–45 cross-border transfers & data sovereignty, and Art. 67 penalties.
- `04_ecommerce_and_digital_18_05.md` — `Law 18-05` on E-Commerce (Art. 8 local hosting in Algeria + `.com.dz`/`.dz` domain, Art. 9 CNRC domain deposit, Art. 5/38/42 penalties), `Law 18-04`, and `Order 09-04`.
- `05_taxes_auto_entrepreneur_social_security.md` — Finance Laws 2024–2026 (`TAP` abolished, 4-year + 2-year Startup exemption under Art. 100 LF 2026), `Auto-Entrepreneur` (`Law 22-23` / `anae.dz` / 0.5% IFU / CNRC exemption), `CASNOS`, and `CNAS`.
- `06_official_portals_and_gaps.md` — Official portals & dynamic rules requiring pre-filing verification.
- `ar_01_startup_and_corporate.md` & `ar_02_data_protection_and_ecommerce.md` — Verified Arabic legal reference guides (covering `المادة` citations, `20-254`/`25-311`, `22-09`, `22-18`, `22-23`, `18-07`/`25-11`, and `18-05`).
- `knowledge/custom/` — Drop-in folder (or use `python -m src.ingest` / Web UI **"Add Arabic Data"**) to ingest Arabic/French/English articles and immediately query them.
- `knowledge/pdfs/` — Drop official JORADP PDFs here to automatically index and cite primary text pages.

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

The obligations and consequences come from `src/obligations.py` (grounded in the curated knowledge files) and are injected into both the LLM prompt and the offline synthesizer. Prison terms and fine amounts are never invented: the agent says "possible imprisonment" only where the sources report criminal penalties.

## Quick Start
1. Run the CLI (works immediately in grounded offline mode, or copy `.env.example` to `.env` and add `GEMINI_API_KEY`, `OPENAI_API_KEY`, or `ANTHROPIC_API_KEY`):
   ```bash
   python -m src.cli
   ```
   Or ask a single question:
   ```bash
   python -m src.cli --ask "Can I store my customers' phone numbers on AWS?"
   ```
2. Run the Web Chat UI:
   ```bash
   python -m src.web
   ```
   Then open `http://127.0.0.1:8000` for the text chat, or `http://127.0.0.1:8000/office` for the 3D office.
3. Use the 3D office:
   - The agent types at his desk while thinking, then turns to you, nods and waves while reading the answer.
   - When you leave him alone he lives a normal office day: he fetches a coffee and sits back down to sip it while scrolling his phone for 3 minutes, or sits on the gaming chair for a 2-minute PlayStation session on the wall TV.
   - The prayer is not random: the page computes the real prayer times for Algiers (Fajr, Dhuhr, Asr, Maghrib, Isha). When the adhan window opens, he stops whatever he is doing, prays two rakats on the mat, and then returns to his desk. The HUD chip shows the next prayer, or "Prayer now" during the window.
   - Asking a question brings him straight back to the desk before he answers.
   - Drag to orbit the camera and scroll to zoom.
   - Click 🎙 and allow the microphone to ask by voice (Chrome/Edge), or type your question.
   - Click 🔊 to toggle the spoken answer; the answer card on the right always shows the four-line answer and sources.
   - The page uses the vendored `static/three.module.js`, so it works fully offline.
   - Branding: the full LexDZ logo (`static/logo-2026-full.svg`) hangs as a lit wall sign in the office, and the icon (`static/logo-2026-icon.svg`) is used for the favicon and the header/HUD brand mark on both pages.
   - Deep link: `/office?q=How%20do%20I%20get%20the%20startup%20label%3F` asks that question on load.
4. Trust and sessions:
   - Each browser gets its own `lexdz_sid` HttpOnly cookie and its own conversation history; visitors never share context. Use **Reset** to clear only your session. Ingested custom texts are shared in the knowledge base.
   - Answers show an **Exact article text (N)** drawer with the article title, the verbatim corpus text and the official portal link. The meta chip counts exact article matches; "Retrieved context only" means no exact article was matched.
   - Both pages carry an informational-only / not-legal-advice note pointing to JORADP.
   - If the LLM provider errors or all fallback models are unavailable (503/429/404), the answer is produced by the offline synthesizer instead of failing.
5. Evaluate answer quality:
   ```bash
   python scripts/eval_answers.py --mode offline   # fast, free, deterministic
   python scripts/eval_answers.py --mode live      # configured LLM (.env), real latency
   python scripts/eval_answers.py --mode live --only en-aws-phone --strict --json eval/last_run.json
   ```
   `eval/golden.json` holds 19 golden questions across English, French, Arabic and Darija (including refusal cases). Each item is scored on language detection, the four labelled lines in the expected language/order, refusal behaviour, expected law citations and latency.
6. Run tests:
   ```bash
   pytest -v
   ```
