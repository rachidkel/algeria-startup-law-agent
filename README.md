# LexDZ — Algeria Startup & Data Law Assistant

[![CI](https://github.com/rachidkel/algeria-startup-law-agent/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/rachidkel/algeria-startup-law-agent/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A multilingual AI agent (**Arabic, French, English and Algerian Darija**) that answers founders' questions about **starting and running a startup in Algeria** and **complying with Algerian personal-data protection and e-commerce laws**.

It answers in exactly four short labelled lines, grounds every reply in a local legal corpus, shows the **Article summary** behind each answer, and runs as a text chat or as a fully local **low-poly 3D isometric office** with a reactive agent.

![LexDZ 3D office with an answer card and the Article summary proof drawer open](docs/screenshots/office-3d.jpg)

## Highlights

- **Four-line answers in the user's language** — direct answer, obligation, consequence if ignored, and sources. Refuses requests to falsify documents, evade the ANPDP, or hide personal data: deterministic regex rules run first (and remain the offline fallback), and when a live model is connected an intent classifier also catches rephrased evasion requests. Offline Arabic and Darija answers are Arabic-only (no English sentences or English law names leak in). Breach questions first state that Art. 43 applies to service providers on public electronic communications networks open to the public (who must notify the ANPDP without delay), then tell non-providers to secure the data, record what happened and ask a lawyer whether to notify. In live Gemini mode the model only selects topic ids from a fixed list that includes `unknown` (`generic` is not routable); obligations, consequences and sources are built in code from the curated article-backed duty records, never drafted by the model. Unknown/unsure/out-of-scope questions get a localized "I don't have enough information to answer this" sentence followed by the covered topics, with no citations, portals or article proof — never generic database advice. Answers treat foreign services such as AWS, Firebase, Google Analytics and foreign AI APIs as cross-border transfers (Arts. 44–45 with prior ANPDP authorization), require prior consent and a right to object for commercial marketing (Art. 36, Law 18-07), state that the law fixes no specific data-retention duration, explain that deletion requests are not automatically granted (free erasure/rectification within 10 days where processing does not comply, Art. 35; objection for legitimate reasons, Art. 36; consent withdrawal, Art. 7), require explicit consent (Art. 7) and informing the caller first (Art. 32) for recording client calls while saying other call-recording rules are not covered and need legal advice, state that crypto/virtual-asset activity is banned under Law 25-10 (Art. 6 bis of Law 05-01 inserted by Art. 5; penalty Art. 31 bis inserted by Art. 13: 2 months–1 year and/or 200,000–1,000,000 DZD), with a first line tailored to the question (payments, holding, trading, exchange or mining), and give tax amounts/durations directly for Startup labels and Auto-Entrepreneurs. Answers always start with the rule itself and never prepend an automatic Yes/No/Non/نعم/لا prefix: "Is it illegal to sell online without registering?" starts "Selling online in Algeria requires registration…", consent questions state that explicit consent is required unless a legal exception in Art. 7 of Law 18-07 applies (withdrawal at any time; Art. 55 penalty), and the routing handles hosting/processor questions phrased as "the company that hosts my data" as well as Darija online-selling questions. Access requests cite Law 18-07 Art. 34 (confirmation, purposes, categories, recipients, intelligible copy and origin; no invented penalty for refusing), and hosting/processor contracts cite Law 18-07 Arts. 38–39 and 65.
- **Streaming answers** — the text chat and the 3D office consume `POST /api/ask/stream` (Server-Sent Events) and show the answer as soon as it is generated and validated (the delta is sent once, after Gemini validation), with a graceful fallback to the plain JSON endpoint.
- **Article-summary proof** — each answer returns matching **Article summaries** (`ملخص المادة`) from the local corpus with an official portal link, and the UI separates "N article summaries" from "retrieved context only". They summarise the article and are not certified verbatim JORADP wording; the proof drawer and answer card mirror right-to-left for Arabic/Darija.
- **Honest legal framing** — both interfaces carry a visible **Beta - not legal advice** badge (localized in English, French, Arabic and Darija once the answer language is known) and an informational-only / not-legal-advice note pointing to JORADP; fines, prison terms and articles are never invented.
- **Wrong-answer feedback** — every answer in the text chat and the 3D office answer card has a **Mark as wrong** button. Reporting stores only the timestamp, question and answer in local `data/feedback.jsonl` (git-ignored), tells the user the report was stored, and collects no names, contact details, session IDs or IP addresses.
- **Check my startup** — a separate guided mode in both the text chat and the 3D office. The user describes the business in one or two sentences; with Gemini configured, the model only chooses one validated action at a time from a fixed list (`ask_question`, `lookup_topic`, `build_checklist`, `out_of_scope`), for at most 8 action steps and 12 model calls. Code runs each action, extracts only clearly stated facts, asks one missing question at a time (with buttons and free text), and builds the checklist from the curated duty/article records — the model never writes a duty, risk, article number or deadline. The checklist separates **Applies to you**, **May apply — ask a lawyer** and **Not covered**; each item shows what to do, why it applies to the user, the risk and the source. Unanswered, skipped or "not sure" facts stay unknown/uncertain and are never treated as "no". Without a key, on a non-Gemini provider, after an invalid reply, a model error or the call cap, the same flow continues as a fixed questionnaire (localized in EN / FR / AR / Darija, with the not-legal-advice badge). Agent steps are shown in plain words in the panel and, in the 3D office, in the agent's bubble. The mode never asks for names or contact details, and descriptions/answers stay only in the in-memory browser session (nothing is saved or logged). Existing Q&A is unchanged.
- **3D isometric office** — a young agent works at his desk, greets you, types while checking the law, and lives an office day: 3-minute coffee break, 2-minute PlayStation session, and prayer on the mat at the real Algiers prayer times. Drag to orbit, scroll to zoom, ask by voice or text. On phones the answer card becomes a compact bottom sheet and the camera re-frames the whole office above it.
- **Private per-browser sessions** — each visitor gets an HttpOnly `lexdz_sid` cookie and an isolated conversation history (in-memory, 2-hour TTL).
- **Resilient by design** — Gemini is the default live provider with retries/backoff and model fallbacks. In Gemini mode the model acts only as a strict JSON topic router: it must choose one or more ids from the fixed topic list (including `unknown`; never `generic`) and never drafts legal text. The reply is parsed strictly, retried once with a JSON-only corrective prompt if invalid, and falls back to deterministic offline routing with `fallback_reason: "invalid_topic_choice"` if both replies are unusable; provider failures fall back with `unavailable`, `timeout` or `rate_limited`. The four labelled lines are then assembled in code from the selected curated duty records and emitted as one buffered delta. The earlier four-line model-draft validation helpers (`_prepare_gemini_answer`, `normalize_short_answer`, `validate_gemini_answer`, `_gemini_correction_prompt`, `canonicalize_labels`) remain in `src/llm_client.py`/`src/answer_quality.py` for tests and the unchanged OpenAI/Anthropic legacy paths. If no API key is configured, the offline synthesizer answers instead, the UI shows a visible "offline fallback" notice, and a bounded TTL cache serves repeated fresh questions instantly. The 3D page uses a vendored Three.js module, so it works without a CDN.
- **Hardened local server** — per-IP rate limits, security headers, question-size guards, and `/api/ingest` that always requires a matching `X-Admin-Token` (even on localhost; unset token disables ingestion).
- **Tested and evaluated** — 126 core automated tests, 8 Playwright UI smoke tests, a 37-question golden evaluation and a separate 15-question held-out evaluation across EN / FR / AR / Darija with semantic key-fact and line-2 duty checks, including offline and mocked-Gemini topic-choice tests for the five required questions, rule-first answers with no automatic Yes/No prefix, consent Art. 7 exceptions, access-request and hosting-contract topics, crypto wording, unknown-topic localization and forbidden-content checks, run in CI on Python 3.11 and 3.12.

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

Only sources actually compared with official JORADP texts are called compared; the rest are marked as secondary summaries. `knowledge/manifest.json` records `review_status`, `last_reviewed`, and the compared / not-compared lists for every document, plus a top-level `source_review` summary. `docs/lawyer_review.md` is a claim-by-claim hand-off checklist for a qualified Algerian lawyer: it lists each legal claim, its article, and its official-text check status (including DPO duty Art. 41 bis, breach notification Art. 43, foreign cloud transfers Arts. 44–45, and ANPDP Deliberation No. 01). No lawyer has reviewed or approved the corpus yet. `docs/lawyer_review.md` also lists the crypto/virtual-asset ban under Law 25-10 (Art. 6 bis of Law 05-01 inserted by Art. 5; penalty Art. 31 bis inserted by Art. 13).

- `01_startup_labels_20_254_25_311.md` — Executive Decree `20-254` & Executive Decree `25-311` (1 Dec 2025, JORADP No. 81 of 7 Dec 2025): Startup (4 years, renewable once, ≤ 8 yrs, ≤ 250 employees), Scale-up (Arts. 31 bis 2–31 bis 7: 4 years renewable, ≥ 20% turnover growth over 3 yrs, ≥ 3% R&D, 30-day review + 15-day cure), Innovative Project, Incubator (5 years renewable), and `Law 22-09` SAS.
- `02_company_creation_legal_forms.md` — `EURL`, `SARL` (`Law 15-20` abolished statutory minimum capital vs bank deposit practice), `SPA`, `SAS/SPAS`, CNRC/Notary/NIF/CASNOS/CNAS workflow, and foreign ownership (`2020 Finance Law` + `Investment Law 22-18`).
- `03_data_protection_18_07_25_11.md` — `Law 18-07` as amended by `Law 25-11` (24 July 2025; both compared with official JORADP texts), including Law 25-11 Art. 2 changes to Law 18-07 Arts. 3 and 6 (new definitions; national defence/security exclusion), new Art. 27 bis (ANPDP regional control and audit poles), mandatory DPO designation with contact details sent to the ANPDP (Art. 41 bis), processing register (Art. 41 bis 2) and automated operations log (Art. 41 bis 3) with no specific penalty stated in Law 25-11, `ANPDP Deliberation No. 01` (24 Dec 2025) on DPOs (secondary reference, not compared with JORADP), Art. 7 explicit consent, `espace-rt.anpdp.dz` declarations/authorizations, Art. 38 security, Art. 43 breach notification — addressed to **service providers on public electronic communications networks open to the public**, a scope Law 25-11 did not widen — Arts. 44–45 cross-border transfers, and Arts. 55/56/65/66/67 penalties. Title V bis (Arts. 45 bis–45 bis 14, including the 5-day breach notice in Art. 45 bis 8 and DPIA in Art. 45 bis 6) applies only to law-enforcement processing, not ordinary startup data. ANPDP portal rules and adequacy lists are dynamic and must be checked on the portal.
- `04_ecommerce_and_digital_18_05.md` — `Law 18-05` on E-Commerce (Art. 8 hosting in Algeria + `.com.dz` domain only, Art. 9 national e-supplier file and CNRC domain deposit, Arts. 10–12 offer/contract, Art. 25 registers; Art. 38 fine only for Art. 5 breaches, Art. 39 for Arts. 11–12, Art. 42 domain suspension), `Law 18-04`, and `Order 09-04`.
- `05_taxes_auto_entrepreneur_social_security.md` — Finance Laws 2024–2026 (`TAP` abolished, 4-year + 2-year Startup exemption under Art. 100 LF 2026), `Auto-Entrepreneur` (`Law 22-23` / `anae.dz` / 0.5% IFU / CNRC exemption), `CASNOS`, and `CNAS`.
- `06_official_portals_and_gaps.md` — Official portals & dynamic rules requiring pre-filing verification.
- `ar_01_startup_and_corporate.md` & `ar_02_data_protection_and_ecommerce.md` — Arabic legal reference guides (`20-254`/`25-311` and `18-07`/`25-11` compared with official JORADP texts; `22-09`, `22-18`, `22-23`, `15-20`, Finance Law 2026 incentives, the ANPDP Deliberation and the Arabic summary of `18-05` are secondary summaries not compared with JORADP).
- `knowledge/articles.json` — 39 article records: **36 compared with official JORADP texts** (Law 18-07: 18; Law 25-11: 4; Law 25-10: 2; Law 18-05: 7; Decree 20-254: 4; Decree 25-311: 1) and **3 secondary summaries not compared with JORADP** (Law 22-09 SAS, Law 22-18 Investment, Law 22-23 Auto-Entrepreneur). The two Law 25-10 (24 July 2025, Official Journal No. 48 of 2025) records were compared with the official French and Arabic JORADP PDFs: Art. 5 inserts Art. 6 bis into Law 05-01 banning issuing, buying, selling, using, holding, trading or promoting virtual assets, creating/operating/exploiting exchange platforms and crypto mining; Art. 13 inserts Art. 31 bis punishing breaches by 2 months–1 year and/or a 200,000–1,000,000 DZD fine. Each record has a law code, article number, Arabic/English titles and summaries, and an official portal, and is indexed into SQLite FTS5 at startup (`knowledge/legal_index.db` is generated and git-ignored).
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

Unknown, unclear, unsure or out-of-scope questions (and any Gemini selection that includes `unknown`) return only the localized "I don't have enough information to answer this" sentence followed by the covered topics list: Startup/Scale-up labels, SAS and company creation, foreign ownership, Auto-Entrepreneur, e-commerce, personal-data duties (declaration, consent, security, DPO, retention, marketing, deletion, access requests, call recording), hosting/processor contracts, cross-border data transfers, breach notification and crypto/virtual assets. They return no citations, portals, matched articles or article evidence and never fall back to generic "specify your activity" or database advice.

Foreign services (AWS, Firebase, Google Analytics, Supabase, Vercel, foreign AI APIs or any server abroad) are treated as cross-border transfers under Law 18-07: prior ANPDP authorization and a sufficient level of protection (Arts. 44–45; penalty Art. 67), plus declaration (Arts. 12–13), consent (Art. 7) and security (Art. 38). Deletion/account-closure requests are not automatically granted: where processing does not comply with Law 18-07, the controller must update, rectify, erase or lock the data free of charge within 10 days of notification (Art. 35); the customer may object for legitimate reasons (Art. 36) and may withdraw consent at any time (Art. 7). Recording client calls requires explicit consent (Art. 7), informing the caller first (Art. 32) and security measures (Art. 38), and says that other rules on recording calls are not covered and need legal advice. Crypto/virtual-asset questions state the ban under Law 25-10, which prohibits virtual assets, exchange platforms and crypto mining (Art. 6 bis of Law 05-01 inserted by Art. 5) with 2 months–1 year and/or a 200,000–1,000,000 DZD penalty (Art. 31 bis inserted by Art. 13); the first line is tailored to whether the question asks about payments, holding, trading, exchange or mining instead of always mentioning an exchange startup. Access requests under Law 18-07 Art. 34 state the data subject's rights (confirmation, purposes, categories, recipients, an intelligible copy and origin) and the controller's ability to ask the ANPDP for deadlines or object to manifestly abusive requests while bearing the burden of proof, with no invented penalty. Hosting/processor questions cite Law 18-07 Arts. 38–39: choose a processor with sufficient security guarantees, ensure they are respected, and bind it by a written contract or legal act to act only on your instructions; the Art. 65 fine is 200,000–500,000 DZD. Consent questions state that explicit consent is required unless a legal exception in Art. 7 applies, that consent may be withdrawn at any time, and that processing without consent carries the Art. 55 penalty. Commercial marketing/prospecting answers cite Art. 36: prior consent (opt-in) and the customer's right to object at any time. Retention questions state explicitly that Law 18-07 and Law 25-11 fix no specific retention duration, then explain necessity, security (Art. 38), the register/log duties (Arts. 41 bis 2 and 41 bis 3) and the Art. 65 fine instead of inventing a number. Tax questions give the figures directly in line 1: Startup label full exemption from IBS/IRG/IFU (0%) for 4 years, extended by 2 years on renewal (up to 6 years under the 2026 Finance Law), VAT exemption and reduced customs duty (commonly 5%); Auto-Entrepreneur 0.5% IFU capped at 5,000,000 DZD/year, VAT exemption below the cap, free registration on `anae.dz` (not CNRC) and a 5-year card.

The obligations, consequences and sources come from `src/obligations.py` as fixed topic duty records whose articles resolve against `knowledge/articles.json`. Both the offline synthesizer and the live Gemini flow use these code-built four-line answers: Gemini only selects topic ids from the fixed routing list (`ROUTING_TOPICS`, including `unknown`; `generic` is not routable), then `duties_for_topics` and `_answer_from_duties` assemble the reply in code. `_answer_from_duties` receives the original question only to tailor the direct line (crypto category and the rule-first SAS wording); it never prepends a Yes/No prefix. Unknown selections return the localized no-information answer with empty citations/portals/articles/evidence. The former model-draft helpers (`_prepare_gemini_answer`, `normalize_short_answer`, `validate_gemini_answer`, `_gemini_correction_prompt`, `canonicalize_labels`) remain for unit tests and the unchanged OpenAI/Anthropic legacy paths, so a Darija answer never drifts into MSA labels or vice versa. Prison terms and fine amounts are never invented: the agent says "possible imprisonment" only where the sources report criminal penalties.

## Check My Startup

Both interfaces expose **Check my startup** (the header button on `/chat` and the HUD button in the 3D office) as a panel that is hidden until opened. It is independent from the normal Q&A flow: asking a regular question in the office closes the check panel and shows the answer card, and reopening the panel restores the last check state.

```
description
  → guardrails (evasion refusal) + deterministic fact extraction (only clearly stated facts)
  → no key / non-Gemini provider? fixed questionnaire
  → Gemini action loop (bounded): one strict-JSON action per call
       ask_question(fact_id) | lookup_topic(topic_id) | build_checklist() | out_of_scope()
     code validates and runs the action, returns a structured observation to the model
  → stop on build_checklist / out_of_scope / refusal / 8 action steps
     (invalid JSON is retried once with a correction; second invalid reply, provider error
      or the 12-call cap switches permanently to the fixed questionnaire)
  → checklist built in code from TOPIC_DUTIES + article records (never drafted by the model)
  → plain-language steps + one question at a time (buttons + free text) + final checklist
```

- **Facts asked only when needed:** what the business does (`ecommerce`, `saas`, `crypto`, `services`, `other`), whether it sells online, whether it collects personal data and which kind, where data is hosted, whether it sends marketing, and the company form. One question is shown at a time, with answer buttons and an optional free-text field; users can also skip a question or build the checklist immediately.
- **Code-built checklist:** the 13 checklist topics are `crypto`, `ecommerce`, `company_creation`, `auto_entrepreneur`, `sas`, `startup_label`, `data_consent`, `data_declare`, `data_protect`, `data_dpo`, `data_transfer`, `hosting_contract` and `data_marketing`. Every item contains the code-generated **what to do**, **why it applies** (using the user's own structured answers), **risk** and **source** (law/article references from the curated records plus the existing article summaries and official portals). The model's reply text is never copied into an item.
- **Three sections:** **Applies to you**, **May apply — ask a lawyer**, and **Not covered**. A skipped, unanswered or "not sure" fact stays unknown/uncertain: the dependent topics are placed in "May apply — ask a lawyer" and explicitly say a missing answer is never treated as "no". Explicit "no", local-hosting or "none" answers can place a topic in "Not covered". Crypto ideas are in scope: Law 25-10 makes crypto the single "Applies" item and places the other topics in "Not covered" with a crypto-priority reason.
- **Fixed-questionnaire fallback:** when no Gemini key is configured, the active provider is not Gemini, or Gemini fails, replies invalidly or hits the call cap, the same state machine continues with the fixed questionnaire and the same code builder. The payload reports `mode: "questionnaire"`, `fallback: true` and `fallback_reason` (`no_key`, `invalid_reply`, `model_error` or `call_limit`), and the UI shows a visible fallback notice.
- **Languages and limits:** all labels, questions, option labels, agent steps, checklist titles/reasons, section titles and the "Beta - not legal advice" label exist in `en`, `fr`, `ar` and `ary-dz`; Arabic and Darija panels switch to RTL. Limits are 8 action steps and 12 model calls per check session. Descriptions and answers are capped at 4,000 characters.
- **Privacy:** the mode never asks for a name, email, phone number or other contact details. The description and raw answers are used only inside the in-memory per-browser check state and are never echoed back as raw text in API payloads, saved to disk, or logged. Reset clears the check state (`/api/check/reset`) or the whole session (`/api/reset`).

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
   Then open `http://127.0.0.1:8000` (or `http://127.0.0.1:8000/office`) for the 3D office home page, or `http://127.0.0.1:8000/chat` for the text chat.
3. **Use the 3D office:**
   - The agent types at his desk while thinking, then turns to you, nods and waves while reading the answer.
   - When you leave him alone he lives a normal office day: he fetches a coffee and sits back down to sip it while scrolling his phone for 3 minutes, or sits on the gaming chair for a 2-minute PlayStation session on the wall TV.
   - The prayer is not random: the page computes the real prayer times for Algiers (Fajr, Dhuhr, Asr, Maghrib, Isha). When the adhan window opens, he stops whatever he is doing, prays two rakats on the mat, and then returns to his desk. The HUD chip shows the next prayer, or "Prayer now" during the window.
   - Asking a question brings him straight back to the desk before he answers. The validated answer streams into the card as soon as it is ready.
   - Drag to orbit the camera and scroll to zoom.
   - Click 🎙 and allow the microphone to ask by voice (Chrome/Edge), or type your question.
   - Click 🔊 to toggle the spoken answer; the answer card on the right always shows the four-line answer, proof drawer and disclaimer. On a phone the card docks at the bottom and the camera re-frames so the office stays visible above it.
   - The page uses the vendored `static/three.module.js`, so it works fully offline.
   - Branding: the full LexDZ logo (`static/logo-2026-full.svg`) hangs as a lit wall sign in the office, and the icon (`static/logo-2026-icon.svg`) is used for the favicon and the header/HUD brand mark on both pages.
   - Deep link: `/?q=How%20do%20I%20get%20the%20startup%20label%3F` (or `/office?q=...`) asks that question on load.
4. **Trust and sessions:**
   - Each browser gets its own `lexdz_sid` HttpOnly, SameSite=Lax cookie (2-hour TTL, max 200 sessions) and its own conversation history; visitors never share context. Use **Reset** to clear only your session. Ingested custom texts are shared in the knowledge base.
   - Answers show an **Article summary (N)** drawer with the article title, the summary stored in the local corpus and the official portal link. The meta chip counts article summaries; "Retrieved context only" means no article record was matched. Summaries are not certified verbatim JORADP wording — the disclaimer points users to JORADP for the official text.
   - Both pages carry a **Beta - not legal advice** badge (localized in EN / FR / AR / Darija) and an informational-only / not-legal-advice note pointing to JORADP. The badge starts in English on page load and switches to the answer language after each answer.
   - If the LLM provider errors, all fallback models are unavailable (503/429/timeout), or Gemini's topic choice is still invalid JSON after one JSON-only retry, the answer is produced by deterministic offline routing/synthesis instead of failing, and the UI displays an **offline fallback** notice instead of hiding the degradation (`fallback_reason` is `invalid_topic_choice`, `unavailable`, `timeout` or `rate_limited`).
   - Fresh repeated questions are served from a bounded TTL/LRU cache (`ANSWER_CACHE_TTL_SECONDS`, default 10 minutes); the cache is cleared when the knowledge base is reloaded or new data is ingested.
   - **Wrong-answer feedback:** clicking **Mark as wrong** sends only the question and answer to `POST /api/feedback`. The server appends `{timestamp, question, answer}` as one JSON line to `data/feedback.jsonl` and the UI confirms the report was stored locally. No name, email, phone, session or IP is requested or saved. The `data/` folder is git-ignored; delete `data/feedback.jsonl` to erase the reports.
5. **Evaluate answer quality:**
   ```bash
   python scripts/eval_answers.py --mode offline --strict
   python scripts/eval_answers.py --dataset heldout --mode offline --strict
   python scripts/eval_answers.py --mode live --strict
   python scripts/eval_answers.py --mode gemini --answers-out eval/gemini_answers.md --json eval/last_gemini_run.json --strict
   python scripts/eval_answers.py --dataset heldout --mode gemini --answers-out eval/gemini_heldout_answers.md --json eval/last_gemini_heldout_run.json --strict
   python scripts/eval_answers.py --mode gemini --only en-aws-phone --strict
   ```
   `eval/golden.json` holds **37 golden questions** across English, French, Arabic and Darija, including the three Task 1 database/DPO/declaration questions in all four languages, refusal cases and a data-breach case. `eval/heldout.json` holds **15 independently written held-out questions**, scored with the same checks but reported separately (`--dataset golden` is the default; `--dataset heldout` selects `eval/heldout.json`, the `# Held-out evaluation answers` title and `"dataset": "heldout"` in the JSON). Each item is scored on language detection, the four labelled lines in the expected language/order, refusal behaviour, expected law citations, semantic key facts in line 1 (`expect_direct` concepts, accepting different wording with the same meaning), required duties/facts in line 2 (`expect_duties`, shown as `DUTY` / duties %), required and forbidden articles, no trailing `...`, no raw article text pasted from the corpus, and no mixed languages. In `gemini` mode, Gemini selects topic ids from the fixed list (with `unknown` dominating) and the answer is built in code from those duty records; a row is marked `live` only when the answer really came from the live provider, and an offline fallback never passes as a live result. If `GEMINI_API_KEY` is missing, the command prints that live Gemini evaluation was **NOT run** (no answers tested, exit code 2) and writes no report. `--answers-out PATH` saves the full question/answer/check rows as readable Markdown; `--json PATH` writes the machine-readable run summary. The two committed summaries `eval/last_gemini_run.json` and `eval/last_gemini_heldout_run.json` are historical snapshots from the earlier model-drafted flow (2026-12-26); a fresh live run is required to evaluate the current topic-router flow, while future ad-hoc `eval/last_*.json` runs stay git-ignored. Offline CI runs both sets: **37/37 golden** and **15/15 held-out**.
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
| `POST /api/feedback` | Store a wrong-answer report locally. Accepts only `question` and `answer`; extra fields such as name/email/phone are ignored. Appends `{timestamp, question, answer}` to `data/feedback.jsonl` and returns `{"status": "stored", ...}` |
| `POST /api/check/start` | Start a startup check with `{"description": "...", "language"?: "en"\|"fr"\|"ar"\|"ary-dz"}`. Returns a payload with `status` (`question`, `checklist`, `out_of_scope` or `refused`), `mode` (`agent` or `questionnaire`), `fallback`, `fallback_reason`, `steps`, `history`, `question`, `checklist`, `labels` and `progress` |
| `POST /api/check/answer` | Answer the pending question with `{"action": "answer", "answer": "...", "fact_id"?: "..."}`, skip it with `{"action": "skip"}`, or finish immediately with `{"action": "build"}`. Returns the next question or the final checklist/refusal |
| `POST /api/check/reset` | Clear the current browser session's active check (not rate-limited) |
| `POST /api/reset` | Clear the current browser session's conversation history and active check |
| `GET /api/health` | Provider, chunk count, and active security/limit settings |

Both ask endpoints accept `{"question": "..."}` and share a per-IP rate limit (`RATE_LIMIT_ASK_PER_MINUTE`, default 30/min) that returns `429` with `Retry-After`. The two check write endpoints (`/api/check/start` and `/api/check/answer`) use that same ask bucket; `/api/check/reset` and `/api/reset` are not rate-limited. Invalid check payloads return `400`, answering with no active check returns `409`, internal check failures return a generic `500` without exception details, and finished checks reject further answers with `400`. Ingestion has its own limit (`RATE_LIMIT_INGEST_PER_MINUTE`, default 10/min). `/api/feedback` shares the ask rate limit, does not create a session cookie, and stores only the timestamp plus the trimmed question and answer (4,000-character question cap, 20,000-character answer cap).

## How It Works

```
question
  → guardrails (language detection, evasion/fake-document refusal, intake questions)
  → query planner (simple / exact-article / complex multi-reference)
  → hybrid retrieval (34 knowledge chunks) + SQLite FTS5 article lookup (39 articles)
  → deterministic topic router over fixed list including unknown (unknown never falls back to generic) + curated duties
  → answer cache check for fresh questions (TTL/LRU)
  → Gemini topic selection only (strict JSON from fixed list, one retry, unknown dominates) + retries/model fallbacks
  → four-line answer built in code from selected duty/article records (or offline synthesizer fallback)
  → unknown topics: localized no-information answer + covered topics, empty citations/portals/articles/evidence
  → API response with answer, citations, portals, article_evidence and fallback_reason
  → text chat or 3D office answer card + proof drawer + beta badge + wrong-answer feedback
```

| Path | Role |
| --- | --- |
| `src/guardrails.py` | Language detection (EN/FR/AR/Darija), deterministic evasion/fake-document refusal rules and the offline fallback; live provider intent classification (`classify_evasion_intent`) catches rephrasings |
| `src/query_planner.py`, `src/retriever.py`, `src/article_store.py` | Multi-reference planning, hybrid retrieval and exact-article SQLite FTS5 lookup (including Law 25-10 crypto articles) |
| `src/obligations.py`, `src/verifier.py` | Fixed topic router (`ROUTING_TOPICS` incl. `unknown`), grounded duty/consequence/article records, `duties_for_topics`, boundary-aware keyword routing and citation verification |
| `src/llm_client.py` | Gemini strict JSON topic selection (one JSON retry then offline fallback), code-built four-line answer assembly, retries/model fallbacks, provider fallback reasons, Arabic-only offline synthesizer; legacy OpenAI/Anthropic draft path and helpers |
| `src/answer_quality.py` | Shared four-line format, language-purity, complete-ending and validation checks (legacy Gemini draft validation and evaluator) |
| `src/agent.py` | Orchestrator with per-caller history, bounded answer cache, `fallback_reason`, `article_evidence`, selected-topic article resolution and empty-proof unknown answers |
| `src/startup_i18n.py`, `src/startup_extract.py`, `src/startup_check.py` | Check my startup: four-language strings, deterministic fact extraction and strict-JSON action validation, bounded action loop, fixed-questionnaire fallback and code-built three-section checklist |
| `src/web.py`, `src/office_ui.py` | Local web server (SSE, rate limits, security headers, ingest auth, local feedback endpoint, check endpoints), per-session cookies, text chat and 3D office (beta badge, wrong-answer feedback, check panel) |
| `scripts/eval_answers.py`, `eval/golden.json`, `eval/heldout.json` | Golden (37) and held-out (15) evaluation harness with semantic direct/duty checks and live Gemini runner |
| `docs/lawyer_review.md` | Claim-by-claim legal review checklist with article references and official-text check status (including the Law 25-10 crypto ban) |
| `tests/` | 126 core unit/integration tests + 8 Playwright UI smoke tests (sessions, evidence, guardrails, breach scope, Law 25-11 DPO/register/log duties, Law 25-10 crypto ban, fixed topic router and unknown-topic localization, rule-first answers with no automatic Yes/No prefix in four languages, consent Art. 7 exceptions, access-request Art. 34 and hosting-contract Art. 39 topics, crypto question-tailored wording, five required beta questions offline and with mocked Gemini topic choice, model intent classifier, Gemini JSON retry/fallback, fallback reasons, streaming, cache, limits, ingest auth, beta badge, local feedback, golden/held-out evaluation, new offline legal topics, Check my startup online-shop/SaaS/Firebase/crypto/incomplete/evasion/invalid-reply mocked-Gemini flows, 8-step and 12-call limits, fixed-questionnaire fallback, curated three-section checklist and localization, check HTTP endpoints/limits/privacy, and browser check flows in chat and the 3D office) |

## Quality & CI

`.github/workflows/ci.yml` runs on every push and pull request to `main` (and can be started manually):

- **Tests + offline eval** on Python **3.11** and **3.12** (`ubuntu-latest`):
  - `python -m compileall -q src scripts tests`
  - `python -m pytest -q` - **134 tests** total: **126 core** unit/integration tests (including offline and mocked-Gemini topic-choice tests for the five required questions, four-language rule-first answers with no automatic Yes/No prefix, consent Art. 7 exceptions, access Art. 34 and hosting Art. 39 topics, crypto question-tailored wording, unknown-topic localization, mixed-selection unknown dominance, invalid-JSON retry/fallback and forbidden-content checks, plus Check my startup mocked-Gemini action-loop tests for online shop, SaaS/Firebase, crypto, incomplete description, evasion, invalid replies, step/call limits, fallback questionnaire, code-built checklist rules and all four languages, privacy and HTTP endpoints) + **8 Playwright UI smoke tests** (UI tests skip when Playwright is not installed)
  - `python scripts/eval_answers.py --mode offline --strict` — **37/37 golden questions** and `python scripts/eval_answers.py --dataset heldout --mode offline --strict` — **15/15 held-out questions**, scored on format, language, refusal, law citations, semantic direct-answer facts, line-2 duties, required/forbidden articles, no trailing `...`, no raw article text, and language purity
- **UI smoke** on Python **3.12** with Playwright Chromium: `python -m pytest tests/test_ui_smoke.py -q` covers desktop office, Arabic RTL answer + proof + localized beta badge, mobile bottom-sheet framing (office stays visible above the card, no horizontal overflow), streamed chat formatting, beta badge localization and wrong-answer feedback stored locally in both UIs, the visible fallback notice, and the Check my startup offline flow (question buttons, plain-language steps, three-section checklist, restart, Arabic RTL in chat; check panel, agent bubble step, checklist and Q&A panel handoff in the 3D office).

CI forces `LLM_PROVIDER=offline`: no API keys are needed, nothing is billed, and results are deterministic. Live-provider evaluation is optional and manual because it needs a real key and network access.

**Historical live Gemini result (2026-12-26, pre-topic-router — not a current pass):** The committed summaries record an earlier run where Gemini drafted the four-line answers directly: `gemini-3.5-flash-lite` passed **9/37** strict golden questions (format 100%, language 100%, refusal 100%, sources 92%, content 24%, duties 35%, live 100%; avg 3837 ms), and on the **15 independently written held-out questions** — reported separately — passed **1/15** live (format 100%, language 100%, refusal 100%, sources 100%, content 7%, duties 13%, live 100%; avg 13252 ms, max 139943 ms). The readable answers and failed checks are saved in `eval/gemini_answers.md` and `eval/gemini_heldout_answers.md`. That live model often paraphrased without the required line-1 facts/article references, omitted line-2 duties, missed required articles, and in a few DPO/Firebase rows cited unrelated Law 18-07/Art. 43. **Live Gemini was therefore not fully passing in that run, and those numbers do not describe the current topic-router flow**: live mode now only selects topic ids and the legal answer is built in code, so a fresh live evaluation is needed before claiming a live pass. Offline mode remains the deterministic **37/37 golden** and **15/15 held-out** baseline. The held-out set was written independently after the golden set and not used to tune the golden answers; after its first offline run exposed one routing bug (a foreign AI API question misrouted to foreign-ownership answers), that general routing rule was fixed and the held-out set was rerun.

## Security, Privacy & Limits

- **No secrets in Git.** `.env`, `knowledge/legal_index.db`, caches, ad-hoc `eval/last_*.json` runs (except the two committed live summaries) and local feedback files under `data/` are git-ignored; `.env.example` is the tracked template. Never commit a real API key.
- **Local feedback keeps only the report.** `data/feedback.jsonl` stores `{timestamp, question, answer}` per wrong-answer report. The API accepts only `question` and `answer` and ignores any extra name/email/phone/contact fields; it does not set a session cookie or record IP/session metadata. Reports stay on the machine running the server — delete `data/feedback.jsonl` to erase them.
- **Ingestion is protected.** `/api/ingest` always requires an `X-Admin-Token` header matching `LEXDZ_ADMIN_TOKEN`, even from loopback addresses; when the token is unset ingestion is disabled (401). `/api/health` reports `admin_token_required: true`. The server binds to `127.0.0.1` by default; add TLS/reverse-proxy auth before exposing it.
- **Abuse and input limits.** Per-IP sliding-window rate limits return `429` with `Retry-After`; questions are capped at 4,000 characters and ingest bodies at 2 MB. Responses carry CSP, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` and `Permissions-Policy` headers.
- **Sessions are in-memory.** They expire after 2 hours of inactivity and are lost on restart. They isolate conversations, not the shared knowledge base.
- **Corpus scope.** The answer quality is bounded by the 39 curated article records (36 compared with official JORADP texts, including the two Law 25-10 crypto-ban articles, and 3 secondary summaries) and 34 chunks listed above; dynamic rules (fees, thresholds, portal procedures) must be re-verified on official portals. The Article summary drawer shows what the local corpus contains — article summaries, not certified verbatim JORADP text and not a live JORADP lookup. Out-of-scope or unsure questions return the localized no-information answer with the covered-topics list and no citations or generic advice.
- **Informational only (beta).** This project is in beta, is not legal advice, and is not affiliated with ANPDP, CNRC, startup.dz or any Algerian authority. Both interfaces display **Beta - not legal advice** in the user's language. Always verify the current official text before acting; `docs/lawyer_review.md` records which claims have actually been compared with official texts and which have not.

## License

[MIT](LICENSE) © 2026 Kellil Rachid Anis.
