# Personal Data Protection in Algeria (Law 18-07 & Law 25-11)

Last verified: 2026-12-09
Primary texts: Law No. 18-07 (10 June 2018), Law No. 25-11 (24 July 2025), ANPDP Deliberation No. 01 (24 December 2025).
Official portals: https://anpdp.dz/ | https://espace-rt.anpdp.dz/ | https://www.joradp.dz/

## 1. Legal Framework & Oversight Authority
- **Law No. 18-07 (10 June 2018):** Foundational law on the protection of natural persons in the processing of personal data. Created the **ANPDP** (*Autorité Nationale de Protection des Données à Caractère Personnel*), which became operational in practice in August 2022 / August 2023.
- **Law No. 25-11 (24 July 2025):** Amended and supplemented Law 18-07 to strengthen data sovereignty, modernize definitions (biometric data, profiling, pseudonymisation, data breach), introduce mandatory **Data Protection Officers (DPO)**, processing records, Data Protection Impact Assessments (**DPIA**), and strict breach reporting timelines, and expand ANPDP audit and sanction powers.
- **ANPDP Deliberation No. 01 (24 December 2025):** Defines the conditions, required qualifications, missions, and operational procedures for designating a DPO under **Articles 41 bis and 41 bis 1**.

## 2. Who Must Comply?
Any public or private entity (including startups, apps, SaaS, and e-commerce businesses) that collects, stores, or processes personal data of individuals in Algeria—as well as **foreign entities using automated or non-automated means located in Algeria** (except purely transient transit).

## 3. Core Startup Obligations When Building a Customer Database or App
1. **Explicit Consent (Art. 7, Law 18-07):** You must obtain the data subject's **prior, explicit consent** before collecting or processing personal data (unless a strict statutory exception applies, such as legal obligation or contract performance where applicable—verify scope with ANPDP).
2. **Purpose Limitation & Data Minimization:** Collect data only for explicit, legitimate purposes stated upfront, and retain it no longer than necessary for those purposes.
3. **Prior Declaration to ANPDP (`Déclaration préalable`):** Before launching processing (e.g., customer accounts, user database, CRM), create an account on **`https://espace-rt.anpdp.dz/`** and file a prior declaration with the ANPDP.
4. **Prior Authorization (`Autorisation préalable`) for Higher-Risk Processing:** Stricter prior authorization from ANPDP is required for:
   - **Sensitive data** (health, biometric, genetic, political/religious opinions, criminal records, etc.)
   - **Cross-border transfers** abroad
   - **Communication of data to third parties** or **interconnection of databases**
   - Specific HR/employee or health data workflows (check ANPDP sector decisions).
5. **Privacy Notice / Information Duty:** Inform users clearly about: controller identity, purpose of processing, recipients, retention duration, user rights, and any cross-border transfer.
6. **Data Subject Rights:** Users have rights of information, access, rectification (correction), objection, withdrawal of consent, and deletion.
7. **Security Measures & 5-Day Breach Notification (Art. 45 bis 8, added by Law 25-11):**
   - Implement technical and organizational security controls.
   - Notify the **ANPDP within 5 days** of becoming aware of any personal data breach (with justification if delayed), and notify affected individuals if the breach poses a high risk to their rights and freedoms. Subcontractors/processors must alert the controller immediately.
8. **DPO, Processing Records & DPIAs (Law 25-11 & Deliberation 01/2025):** Maintain registers of processing activities, conduct DPIAs for high-risk processing, and designate/notify a qualified DPO where required by ANPDP rules.

## 4. Cross-Border Data Transfers & Foreign Cloud / SaaS (Articles 44 & 45)
This directly affects startups using foreign hosting (AWS, GCP, Azure, Vercel), foreign analytics/CRM tools, email APIs, or external AI APIs:
- **Article 44 (General Prohibition & Adequacy):** Transferring personal data outside Algeria is **prohibited unless prior authorization is granted by the ANPDP** AND the destination state ensures an **adequate level of protection** of privacy and fundamental rights.
- **Article 45 (Exceptions / Derogations):** Narrowly interpreted exceptions exist (e.g., express consent of the data subject, necessity for contract performance, public interest, defense of legal claims, vital interests), **but** transfers endangering public security or vital State interests remain prohibited.
- **Data Sovereignty & Localization (Law 25-11):** Law 25-11 strongly reinforces data sovereignty—expecting personal data of Algerian residents to be stored/processed domestically unless proper ANPDP authorization/exemptions are in place.
- **Important practical gap:** Check **`anpdp.dz`** directly for the current published list of adequate countries, official authorization forms, and guidance on foreign cloud/social media tools (ANPDP has warned that using foreign platforms or cloud infrastructure can constitute an international transfer). **Safest engineering path for startups:** host primary customer personal databases on servers physically located in Algeria, minimize/anonymize data sent to foreign APIs, and obtain ANPDP guidance/authorization in writing before any foreign transfer.

## 5. Penalties
Processing personal data without consent, failing to file ANPDP declarations, transferring data abroad without authorization (including under **Article 67**), or failing to report breaches carries **administrative sanctions** (formal notices, withdrawal of authorization, administrative fines) and **criminal penalties** (heavy fines and potential imprisonment).
