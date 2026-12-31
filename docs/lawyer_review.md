# Lawyer review checklist — legal claims in the LexDZ corpus

This file is a hand-off checklist for a qualified Algerian lawyer. It is **not** a legal opinion and does not mean that a lawyer has reviewed or approved the assistant. Its purpose is to list every legal claim the assistant can rely on, the article it comes from, and whether that claim has actually been compared with the official text.

- Corpus snapshot: `knowledge/manifest.json` (`last_reviewed: 2026-12-23`).
- Article records: **41 total** — **38 compared with official JORADP texts** (including the two Law No. 25-10 crypto-ban articles) and **3 secondary summaries not compared with JORADP**.
- **Status rule:** a claim is marked `Compared with JORADP` only where the corpus record or curated guide was compared with the official JORADP text as recorded in the manifest. Everything else is marked as not compared. Nothing in this file should be described as "verified" unless it has that status.
- "Official-text check" below records the current corpus status. A lawyer should still confirm the current consolidated text, any later amendments, and how the rule applies to the specific startup.

## Status legend

| Status | Meaning |
| --- | --- |
| **Compared with JORADP** | The article record / curated guide was compared with the official JORADP text (as recorded in `knowledge/manifest.json`). |
| **Not compared — secondary summary** | The claim comes from a secondary summary or guide; it was **not** compared with the official JORADP text. |
| **Not compared — dynamic rule** | Portal procedure, fee, threshold, list, or practice that is not a JORADP text and must be checked on the official portal at the time of filing. |
| **Not compared — practice** | Administrative or banking practice described in the corpus, not a legal text. |

## 1. Personal data protection — Law No. 18-07 (10 June 2018) and Law No. 25-11 (24 July 2025)

Both laws are recorded in `knowledge/manifest.json` as compared with official JORADP texts (Law 18-07: 20 article records; Law 25-11: 4 article records plus the described amendments).

| # | Legal claim relied on by the assistant | Article / source | Official-text check | Notes for the lawyer |
| --- | --- | --- | --- | --- |
| 1 | The law protects natural persons' personal data and guarantees their fundamental freedoms and privacy; the ANPDP is the supervisory authority. | Law 18-07, Art. 1 | **Compared with JORADP** | — |
| 2 | Processing requires the data subject's explicit consent, which may be withdrawn at any time; communication to a third party requires a purpose linked to the parties' functions and prior consent; listed exceptions (legal obligation, life, contract, vital interests, public-interest mission, legitimate interest) apply. | Law 18-07, Art. 7 | **Compared with JORADP** | — |
| 3 | Minors' data may only be processed with the legal representative's consent or the competent judge's authorization where applicable. | Law 18-07, Art. 8 | **Compared with JORADP** | — |
| 4 | Every personal data processing operation is subject to prior declaration to, or authorization from, the ANPDP; the declaration includes a compliance commitment; a receipt is delivered/sent immediately or at the latest within 48 hours and processing may start once received. | Law 18-07, Arts. 12–13 | **Compared with JORADP** | Filing happens through `espace-rt.anpdp.dz` — portal procedure is a dynamic rule (see table 6). |
| 5 | Before collecting data, the controller must inform the data subject of its identity, purposes, recipients, whether replies are compulsory and consequences of refusal, rights, and any transfer abroad; additional warning applies on open networks. | Law 18-07, Art. 32 | **Compared with JORADP** | — |
| 6 | The data subject has a right of access to confirmation, purposes, categories, recipients, an intelligible copy and origin; the controller bears the burden of proving a request is manifestly abusive. | Law 18-07, Art. 34 | **Compared with JORADP** | Response deadlines requested from ANPDP are procedural; verify current practice. No specific penalty is stated for refusing an Art. 34 request; do not infer one. |
| 7 | The data subject may obtain free rectification, erasure or locking within 10 days; third parties must be notified where possible; heirs may exercise the right. | Law 18-07, Art. 35 | **Compared with JORADP** | — |
| 8 | The data subject may object for legitimate reasons and may object free of charge to commercial prospecting; legal-obligation and express-authorization exceptions apply. | Law 18-07, Art. 36 | **Compared with JORADP** | — |
| 9 | The controller must implement appropriate technical and organisational security measures, and must choose a processor with sufficient guarantees under a written contract or legal act limiting it to the controller's instructions (Arts. 38–39). | Law 18-07, Arts. 38–39 | **Compared with JORADP** | — |
| 10 | **Breach notification:** where processing on public electronic communications networks open to the public leads to destruction, loss, alteration, disclosure or unauthorised access, the **service provider** must alert the ANPDP without delay and notify the data subject where the breach may affect their private life; an up-to-date breach inventory is required. | Law 18-07, Art. 43 | **Compared with JORADP** | The corpus reads Art. 43 as addressed to service providers on public electronic communications networks open to the public. Confirm with the lawyer whether a particular startup falls in that category; the corpus does not state a general breach-notification duty for every controller. |
| 11 | **Art. 43 scope:** Law 25-11 did not amend or widen Art. 43; the 5-day deadline in Art. 45 bis 8 applies only to Title V bis law-enforcement processing. | Law 25-11 (amending Law 18-07); Art. 45 bis 8 | **Compared with JORADP** | Confirm the consolidated text of Title V bis and its law-enforcement scope. |
| 12 | **Foreign cloud / cross-border transfers:** a controller may not transfer personal data to a foreign State without ANPDP authorization and where that State ensures a sufficient level of protection; transfer is prohibited where it may undermine public security or the State's vital interests. | Law 18-07, Art. 44 | **Compared with JORADP** | Using AWS, foreign SaaS, analytics, email APIs or external AI APIs with personal data can be an international transfer; whether a specific setup triggers Art. 44 requires case-by-case analysis. |
| 13 | **Cross-border derogations:** transfer to a State not meeting Art. 44 conditions is possible with express consent, for listed necessity grounds, under an international agreement to which Algeria is a party, or with ANPDP authorization where processing complies with Art. 2. | Law 18-07, Art. 45 | **Compared with JORADP** | — |
| 14 | Law 25-11 creates no general localisation mandate for ordinary startup data; Title V bis transfer rules (Arts. 45 bis 13–14) concern law-enforcement processing only. | Law 25-11 (Title V bis) | **Compared with JORADP** | Confirm the law-enforcement scope in the official text. |
| 15 | **Penalties:** processing without consent — 1–3 years and 100,000–300,000 DZD (Art. 55); processing without declaration/authorization or false declaration — 2–5 years and 200,000–500,000 DZD (Art. 56); security/processor/retention breaches — 200,000–500,000 DZD fine (Art. 65); failure to notify a breach under Art. 43 — 1–3 years and 100,000–300,000 DZD or either penalty (Art. 66); unlawful transfer abroad — 1–5 years and 500,000–1,000,000 DZD (Art. 67). | Law 18-07, Arts. 55, 56, 65, 66, 67 | **Compared with JORADP** | Art. 66 applies to the service providers addressed by Art. 43. |
| 16 | Law 25-11 contains no separate penalty provisions and states no specific penalty for failing to designate a DPO or keep the processing register or automated operations log. | Law 25-11 | **Compared with JORADP** | Confirm this absence in the official text; do not infer a penalty from other provisions. |
| 17 | **DPO duty:** the controller and the competent authority must each designate a Data Protection Officer; courts are exempt only when exercising judicial functions; one DPO may be designated for several controllers depending on organisational structure and size; the controller must communicate to the ANPDP the information needed to contact the DPO; the DPO informs, advises, controls compliance and is the focal point with the ANPDP. | Law 25-11, Art. 41 bis (and Art. 41 bis 1) | **Compared with JORADP** | Deliberation No. 01 concerns the practical designation framework — see table 2 and it is **not** compared. |
| 18 | **Processing register:** the controller keeps a register of processing activities (and a processor keeps a register of processing carried out on the controller's behalf), paper or electronic, available to the ANPDP on request. | Law 25-11, Art. 41 bis 2 | **Compared with JORADP** | — |
| 19 | **Automated operations log:** controller and processor each keep an automated operations log recording processing operations (purposes, date/time, and where possible persons involved and recipients), available to the ANPDP on request. | Law 25-11, Art. 41 bis 3 | **Compared with JORADP** | — |
| 20 | Law 25-11 Art. 2 amends Law 18-07 Arts. 3 and 6: new definitions (biometric data, profiling, pseudonymisation, competent authority, personal data breach, international organisation) and exclusion of processing relating to national defence and national security. | Law 25-11, Art. 2 | **Compared with JORADP** | — |
| 21 | Law 25-11 Art. 3 inserts Law 18-07 Art. 27 bis: ANPDP regional control and audit poles. | Law 25-11, Art. 3 | **Compared with JORADP** | — |
| 22 | Law 25-11 Art. 6 inserts Title V bis (Arts. 45 bis–45 bis 14) applying only to law-enforcement/public-security processing, including DPIA (Art. 45 bis 6) and 5-day breach notification (Art. 45 bis 8). | Law 25-11, Arts. 6 and 45 bis 8 | **Compared with JORADP** | The 5-day deadline is **not** the general startup deadline and does not replace Art. 43. |
| 23 | Law 25-11 Art. 7 repeals Law 18-07 Arts. 10 and 11. | Law 25-11, Art. 7 | **Compared with JORADP** | — |
| 23 quater | **Sensitive data prohibition:** processing sensitive data (racial/ethnic origin, political opinions, religious/philosophical convictions, trade-union membership, health including genetic data — Art. 3) is prohibited unless an Art. 18 exception applies: indispensable public-interest reasons to guarantee the controller's legal/statutory functions, express consent, a legal provision, ANPDP authorisation, or the listed cases (vital interests of a person unable to consent; non-profit political/philosophical/religious/trade-union body for members/regular contacts without third-party disclosure; data manifestly made public with consent inferable from statements; exclusively recognising, exercising or defending a legal claim; genetic data processed by others than physicians/biologists for preventive medicine, diagnosis, care or treatment), with the law's safeguards remaining guaranteed. | Law 18-07, Arts. 3 and 18 | **Compared with JORADP** | Sensitive-data processing is prohibited by default; the assistant tells the user to see a lawyer before collecting sensitive data. Confirm with the lawyer which Art. 18 exception, if any, covers a specific startup. Law 25-11 did not amend Art. 18. |
| 23 quinquies | **Sensitive-data penalty:** processing sensitive data without the data subject's express consent and outside the cases provided by law is punished by imprisonment of 2–5 years and a fine of 200,000–500,000 DZD. | Law 18-07, Art. 57 | **Compared with JORADP** | Art. 57 is the specific penalty for Art. 18 violations; general Art. 55/56 penalties may also be relevant depending on the breach. |

## 1 bis. Virtual assets and crypto — Law No. 25-10 (24 July 2025)

Law No. 25-10 (Official Journal No. 48 of 2025) is recorded in `knowledge/manifest.json` as compared with the official French and Arabic JORADP PDFs (2 article records). It amends and supplements Law No. 05-01 on money and credit.

| # | Legal claim relied on by the assistant | Article / source | Official-text check | Notes for the lawyer |
| --- | --- | --- | --- | --- |
| 23 bis | **Crypto / virtual assets ban:** Law 25-10 inserts Art. 6 bis into Law 05-01, prohibiting issuing, buying, selling, using, holding, trading or promoting virtual assets in any form, and creating, operating or exploiting virtual-asset exchange platforms, as well as crypto mining. | Law 25-10, Art. 5 inserting Law 05-01, Art. 6 bis | **Compared with JORADP** | Confirm the consolidated text of Law 05-01 and any later amendments; the assistant's answer to crypto-exchange questions is "No". |
| 23 ter | **Crypto penalty:** breach of Art. 6 bis is punishable by imprisonment of 2 months to 1 year and/or a fine of 200,000 to 1,000,000 DZD. | Law 25-10, Art. 13 inserting Law 05-01, Art. 31 bis | **Compared with JORADP** | Confirm the exact penalty wording in the official text and whether other offences/penalties may also apply. |

## 2. ANPDP Deliberation No. 01 (24 December 2025) on DPOs

| # | Legal claim relied on by the assistant | Article / source | Official-text check | Notes for the lawyer |
| --- | --- | --- | --- | --- |
| 24 | Deliberation No. 01 (24 December 2025) defines the conditions, qualifications and procedures for designating a DPO under Law 18-07 Arts. 41 bis and 41 bis 1. | ANPDP Deliberation No. 01 (24 Dec 2025) | **Not compared — secondary summary** | Listed in `knowledge/manifest.json` as a secondary reference **not compared with JORADP or the official ANPDP text**. Confirm the deliberation number, date, publication, and exact designation/qualification requirements on `anpdp.dz` before relying on it. |
| 25 | DPO registration workflow, declaration forms and the ANPDP portal procedure follow the Deliberation and portal guidance. | `anpdp.dz` / `espace-rt.anpdp.dz` | **Not compared — dynamic rule** | Check the current ANPDP portal workflow and forms. |

## 3. E-commerce and digital laws — Law No. 18-05 (10 May 2018)

Law 18-05 is recorded as compared with the official JORADP text (7 article records). The Arabic summary in `ar_02_data_protection_and_ecommerce.md` is **not** compared; the English guide in `04_ecommerce_and_digital_18_05.md` is the compared version.

| # | Legal claim relied on by the assistant | Article / source | Official-text check | Notes for the lawyer |
| --- | --- | --- | --- | --- |
| 26 | E-commerce transactions involving sensitive materials/equipment/products defined by regulation, or undermining national defence, public order or security, are prohibited. | Law 18-05, Art. 5 | **Compared with JORADP** | — |
| 27 | E-commerce activity requires registration in the commercial or crafts register; the website/page must be hosted in Algeria, published under a `.com.dz` domain (the article states `.com.dz` only; no `.dz` alternative), and include supplier-authentication tools. | Law 18-05, Art. 8 | **Compared with JORADP** | — |
| 28 | Exercising e-commerce requires depositing the domain name with the CNRC; a national e-supplier file is created at the CNRC and published electronically. | Law 18-05, Art. 9 | **Compared with JORADP** | — |
| 29 | An electronic commercial offer and electronic contract validated by the consumer are required; mandatory Art. 11 disclosures and the Art. 12 three-step order process must be provided. | Law 18-05, Arts. 10–12 | **Compared with JORADP** | — |
| 30 | E-suppliers keep transaction registers and transmit them electronically to the CNRC. | Law 18-05, Art. 25 | **Compared with JORADP** | — |
| 31 | Penalties: Art. 38 (500,000–2,000,000 DZD fine, possible site closure and commercial-register deregistration) applies **only to Art. 5** violations; Art. 39 (50,000–500,000 DZD, possible e-payment suspension up to 6 months) covers Arts. 11–12; Art. 40 (50,000–500,000 DZD) covers Arts. 30–32 and 34; Art. 41 (20,000–200,000 DZD) covers Art. 25; Art. 42 provides systematic domain-registration suspension for unregistered e-commerce. | Law 18-05, Arts. 38, 39, 40, 41, 42 | **Compared with JORADP** | Do not describe Art. 38 as the penalty for missing CNRC registration or local hosting. |
| 32 | Law 18-04 on Post and Electronic Communications regulates telecom/ISP licensing via ARPCE; Order 09-04 covers ICT offences. | Law 18-04; Order 09-04 | **Not compared — secondary summary** | Secondary references only; check official texts before relying on them. |

## 4. Startup, Scale-up and Incubator labels — Executive Decrees No. 20-254 (15 September 2020) and No. 25-311 (1 December 2025)

Decree 20-254 (4 article records) and Decree 25-311 (1 article record: Art. 31 bis 2) are recorded as compared with official JORADP texts. National Committee ceilings and portal practice are separate dynamic rules (see table 6).

| # | Legal claim relied on by the assistant | Article / source | Official-text check | Notes for the lawyer |
| --- | --- | --- | --- | --- |
| 33 | Startup label eligibility: Algerian company, at most 8 years old, innovative business model/product/service, strong growth potential, at most 250 employees, capital at least 50% held by natural persons/approved investment funds/other labelled startups, turnover within the ceiling set by the National Committee. | Decree 20-254, Art. 11 (unchanged by Decree 25-311) | **Compared with JORADP** | The turnover ceiling itself is set by the Committee and published on `startup.dz` — dynamic rule, not compared. |
| 34 | Startup label application is filed on the national startup portal; the Committee's review and cure deadlines apply (30-day response and 15-day cure for missing items). | Decree 20-254, Arts. 12–13 | **Compared with JORADP** | Confirm which deadlines are general and which are specific to Scale-up under Art. 31 bis 4. |
| 35 | Startup label is granted for 4 years, renewable once; renewal dossier requirements include performance indicators, last three years' revenue, customer growth, fundraising, patents/software and a 3-minute video. | Decree 20-254, Art. 14 and Arts. 14 bis–14 bis 2 as amended/added by Decree 25-311 | **Compared with JORADP** (Decree 25-311 guide) | Article records in `articles.json` do not separately enumerate Arts. 14 bis–14 bis 2; confirm wording in the official Decree 25-311. |
| 36 | Scale-up label eligibility: Algerian-law company with innovative product/service/business model, turnover growth of at least 20% over the last 3 years, and at least 3% of revenue or capital invested in R&D. | Decree 25-311, Art. 31 bis 2 | **Compared with JORADP** | — |
| 37 | Scale-up application, 30-day Committee review with 15-day cure, 4-year renewable duration, publication of decisions and renewal assessment. | Decree 25-311, Arts. 31 bis 3–31 bis 7 | **Compared with JORADP** (Decree 25-311 guide) | Confirm each sub-article in the official text. |
| 38 | Incubator label duration is 5 years, renewable, with renewal conditions in Arts. 31 bis–31 bis 1 added by Decree 25-311. | Decree 20-254 Art. 27 as amended by Decree 25-311; Arts. 31 bis–31 bis 1 | **Compared with JORADP** (Decree 25-311 guide) | Confirm article numbering in the official text. |
| 39 | Innovative Project (`Projet Innovant`) label targets individuals/teams at idea or prototype stage before company creation. | Decree 20-254 labelling framework | **Not isolated in article record** | The corpus describes this label but the specific article number is not separately recorded in `articles.json`; confirm the article in the official Decree 20-254 before citing it. |
| 40 | Law 22-09 reserves SAS/SPAS/SPASU to companies holding the Startup label. | Law 22-09 (5 May 2022) | **Not compared — secondary summary** | — |
| 41 | Startup label tax exemption (IBS/IRG/IFU) for 4 years, extended by 2 years on renewal under Finance Law 2026 Art. 100 (up to 6 years), plus VAT/customs benefits. | Finance Law 2026, Art. 100; Finance Laws | **Not compared — secondary summary** | Verify the current Finance Law and DGI practice before relying on the amounts or conditions. |

## 5. Company creation, investment, taxes and social security — secondary summaries

These documents and their article records are **not compared with JORADP** (`knowledge/manifest.json` records 3 secondary-summary article records: Law 22-09 SAS, Law 22-18 Investment, Law 22-23 Auto-Entrepreneur; the guides for `02_company_creation_legal_forms.md` and `05_taxes_auto_entrepreneur_social_security.md` are marked `secondary_summary_not_joradp_compared`).

| # | Legal claim relied on by the assistant | Article / source | Official-text check | Notes for the lawyer |
| --- | --- | --- | --- | --- |
| 42 | EURL, SARL, SPA, and SAS/SPAS/SPASU legal forms; SAS is reserved to labelled startups, with no statutory minimum share capital. | Commercial Code / Law 22-09 | **Not compared — secondary summary** | Check the Commercial Code and Law 22-09 official texts. |
| 43 | Law 15-20 abolished the 100,000 DZD statutory minimum capital for SARL/EURL; partners freely set capital in the notarised articles. | Commercial Code as amended by Law 15-20 | **Not compared — secondary summary** | — |
| 44 | Company-creation steps: CNRC name certificate, lease/domiciliation, notarised articles, blocked capital account, CNRC registration, NIF, CASNOS/CNAS registration, bank account, and AAPI registration where applicable. | Commercial Code; CNRC/notary/DGI/CASNOS/CNAS practice | **Not compared — practice** | Procedures, fees and required documents vary; confirm with the CNRC/notary and official portals. |
| 45 | The 2020 Finance Law ended the 51/49 domestic-majority rule for non-strategic sectors, allowing up to 100% foreign ownership; strategic sectors still require 51% Algerian ownership. | Finance Law 2020; Investment Law 22-18 | **Not compared — secondary summary** | Confirm the current strategic-sector list and any later amendments. |
| 46 | Investment Law 22-18 guarantees equal treatment, AAPI one-stop-shop transparency and transfer of invested capital and profits, subject to Bank of Algeria/foreign-exchange rules. | Investment Law 22-18 | **Not compared — secondary summary** | — |
| 47 | Standard taxes: IBS, VAT/TVA, TAP abolished from 1 January 2024, and periodic/monthly G50 declarations with the DGI. | Finance Laws 2024–2026 | **Not compared — secondary summary** | Verify the current annual Finance Law and DGI rules. |
| 48 | Auto-Entrepreneur status (Law 22-23 / ANAE): exemption from commercial-register registration, annual turnover ceiling of 5,000,000 DZD, flat 0.5% IFU, registration documents, NIF and 5-year card; limits on hiring/investors. | Law 22-23; Decree 23-197; `anae.dz` | **Not compared — secondary summary** | — |
| 49 | Social security: CASNOS mandatory for non-salaried managers/owners and auto-entrepreneurs; CNAS mandatory for employers hiring salaried staff. | Social-security rules / CNAS–CASNOS practice | **Not compared — secondary summary** | Confirm current rates, thresholds and procedures with CNAS/CASNOS. |

## 6. Dynamic portal rules and known gaps (never JORADP-comparable)

| # | Item | Where it comes from | Official-text check | Action |
| --- | --- | --- | --- | --- |
| 50 | National Committee turnover ceiling, current application documents and review practice for Startup/Scale-up labels. | `startup.dz` / `mde.gov.dz` | **Not compared — dynamic rule** | Check the portal before filing. |
| 51 | ANPDP adequacy list of countries, authorization templates, declaration forms and DPO registration workflow. | `anpdp.dz` / `espace-rt.anpdp.dz` | **Not compared — dynamic rule** | Check the portal before any transfer or DPO filing. |
| 52 | CNRC stamp duties, notary fees, customs rates, tax thresholds and bank capital-deposit practice (including informal ~100,000 DZD requests). | Portals / practice | **Not compared — dynamic/practice** | Confirm with the authority, notary, bank or accountant. |
| 53 | Sector-specific authorizations (ARPCE, Ministry of Transport, Bank of Algeria, fintech/payment rules) and cross-border customs/foreign-exchange rules. | Portals / practice | **Not compared — dynamic rule** | Check with the relevant regulator before launch. |

## 7. What the corpus does **not** claim to have verified

The following were **not** compared with official texts and must not be presented as verified:

- ANPDP Deliberation No. 01 (24 December 2025) on DPOs — secondary reference only.
- Law No. 22-09 (SAS), Law No. 22-18 (Investment) and Law No. 22-23 (Auto-Entrepreneur) — secondary summaries.
- Law No. 18-04, Order No. 09-04, the Algerian Commercial Code / Law No. 15-20, Finance Laws 2024–2026 (including Finance Law 2026 Art. 100), Decree No. 23-197, and CNAS/CASNOS practice.
- The Arabic summary of Law 18-05 in `knowledge/ar_02_data_protection_and_ecommerce.md` (the English guide in `knowledge/04_ecommerce_and_digital_18_05.md` is the compared version).
- Dynamic portal rules, fees, ceilings, adequacy lists, forms and registration workflows.
- Whether a specific startup's use of a foreign cloud/SaaS/AI provider is an international transfer requiring ANPDP authorization, or whether a specific startup is a "service provider on public electronic communications networks open to the public" for Art. 43 purposes — these are application questions for the lawyer.

## 8. Lawyer sign-off

No lawyer has reviewed or approved this corpus yet. Use the block below when the review happens (one line per claim or per table row, as preferred):

| Claim # | Reviewer decision (confirmed / corrected / removed) | Corrected text or article | Reviewer initials | Date |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |
|  |  |  |  |  |
