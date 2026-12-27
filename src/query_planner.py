"""Query decomposition, domain routing, and cross-law interaction analysis."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .arabic_nlp import extract_legal_references, normalize_arabic_and_latin

DOMAIN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "startup_labels": (
        "startup", "scale-up", "scaleup", "innovative project", "projet innovant",
        "incubator", "incubateur", "label", "20-254", "25-311", "startup.dz",
        "ستارتاب", "ناشئ", "متسارع", "مبتكر", "حاضن", "علامه", "وسم", "250", "r&d",
    ),
    "company_creation": (
        "company", "create", "incorporate", "eurl", "sarl", "spa", "sas", "spas",
        "cnrc", "notary", "notaire", "capital", "15-20", "22-09", "22-18",
        "foreign ownership", "foreign owner", "foreign investor", "foreigner",
        "foreign company", "detention etrangere", "investissement etranger",
        "actionnaire etranger", "societe etrangere", "51/49", "100%", "aapi", "sidjilcom",
        "شركه", "تاسيس", "سجل تجاري", "موثق", "راسمال", "ملكيه اجنبيه", "مستثمر اجنبي",
        "شركه اجنبيه", "استثمار", "مساهمه بسيطه",
    ),
    "data_protection": (
        "data", "personal", "privacy", "anpdp", "18-07", "25-11", "dpo", "consent",
        "consentement", "declaration", "declare", "declar", "authorization", "autorisation",
        "processing", "traitem", "breach", "leak", "leaked", "hacked", "compromised",
        "exposed", "aws", "gcp", "azure", "cloud", "transfer", "firebase", "supabase",
        "vercel", "netlify", "heroku", "digitalocean", "cloudflare", "openai", "anthropic",
        "marketing", "prospection", "prospecting", "sms", "retention", "conserver",
        "conservation", "how long", "combien de temps", "مده حفظ", "حفظ", "تسويق",
        "رسايل تسويقيه",
        "transfert", "abroad", "database", "base de donnees", "phone", "client data",
        "localization", "espace-rt", "deliberation", "anpdp.dz", "fuite", "piratage",
        "google analytics", "analytics", "deletion", "delete", "erasure", "effacement",
        "call recording", "record calls", "recording calls", "enregistrement",
        "معطيات", "بيانات", "شخصيه", "موافقه", "تصريح", "ترخيص", "معالجه", "تسريب", "تسرب",
        "خرق", "اختراق", "نقل", "سحابه", "توطين", "مندوب", "حذف", "محو", "تسجيل المكالمات",
        "مكالمات",
    ),
    "ecommerce_digital": (
        "e-commerce", "ecommerce", "18-05", ".dz", ".com.dz", "com.dz", "nic.dz", "hosting",
        "hebergement", "heberger", "delivery", "livraison", "app", "website", "marketplace",
        "domain", "domaine", "online sale", "sell online", "selling online", "vente en ligne",
        "boutique", "arpce", "18-04", "09-04", "تجاره الكترونيه", "الكترونيه", "تجاره",
        "توصيل", "تطبيق", "موقع الكتروني", "موقع بيع", "استضافه الموقع", "نطاق", "متجر",
        "اونلاين", "بيع",
    ),
    "crypto_assets": (
        "crypto", "cryptocurrency", "bitcoin", "virtual asset", "virtual assets",
        "digital asset", "exchange platform", "crypto mining", "25-10", "05-01",
        "عملات مشفره", "عمله مشفره", "اصول افتراضيه", "الاصول الافتراضيه", "منصه تداول",
        "تعدين", "بيتكوين",
    ),
    "taxes_social_autoentrepreneur": (
        "tax", "taxes", "ibs", "tva", "vat", "ifu", "g50", "tap", "dgi", "nif",
        "auto-entrepreneur", "autoentrepreneur", "freelance", "22-23", "anae",
        "casnos", "cnas", "hire", "hiring", "employees", "salaries", "impot", "impots",
        "fiscal", "fiscale", "fisc", "ضرايب", "ضرائب", "ضريبه", "ضريبي", "المقاول الذاتي",
        "مقاول ذاتي", "ضمان", "عمال", "توظيف", "اعفاء", "exoneration", "tax-exempt",
    ),
}

SPLIT_CLAUSE_RE = re.compile(
    r"(?:[?؟;]+|\n+|[,،]\s*(?:and|also|plus|et|ainsi que|هل|و|كذلك|بالإضافة إلى|مع)?\s*|\s+(?:and also|ainsi que|بالإضافة إلى)\s+)",
    re.IGNORECASE,
)

_BREACH_LATIN_RE = re.compile(
    r"\b(?:data\s+breach|breach(?:es)?|leak(?:s|ed|ing|age)?|"
    r"hack(?:s|ed|ing)?|compromis(?:e|ed|ing)|"
    r"stolen\s+(?:data|database|customers?)|"
    r"(?:lost|missing)\s+(?:data|customer\s+data|database)|data\s+loss|"
    r"exposed\s+(?:data|database|customers?)|unauthori[sz]ed\s+access|"
    r"fuite(?:s|r)?(?:\s+de\s+donnees)?|violation\s+(?:de|des)\s+donnees|"
    r"piratage|divulgation(?:\s+de\s+donnees)?|perte\s+de\s+donnees|"
    r"donnees\s+perdues|acces\s+non\s+autorise)\b",
    re.IGNORECASE,
)
_BREACH_ARABIC_RE = re.compile(
    r"(?:تسريب|تسرب|تسربت|اختراق|اخترقت|خرق\s+المعطيات|افشاء|افشائها|"
    r"ولوج\s+غير\s+مرخص|فقدان\s+المعطيات|ضاعت\s+المعطيات|ضاعت\s+البيانات|"
    r"ضاع\s+قاعده\s+بيانات|تسرب\s+قاعده\s+بيانات)"
)


def is_breach_query(text: str) -> bool:
    """True when the question concerns a personal-data breach, leak or unauthorised access."""
    norm = normalize_arabic_and_latin(text or "")
    return bool(_BREACH_LATIN_RE.search(norm) or _BREACH_ARABIC_RE.search(norm))


@dataclass(frozen=True)
class SubQuery:
    """One decomposed sub-question and its matched legal domains."""

    text: str
    domains: tuple[str, ...]
    laws: tuple[str, ...]
    articles: tuple[str, ...]


@dataclass(frozen=True)
class QueryPlan:
    """Structured execution plan for simple or complex multi-part questions."""

    original_query: str
    is_complex: bool
    sub_queries: tuple[SubQuery, ...]
    all_domains: tuple[str, ...]
    interactions: tuple[str, ...]


def detect_domains(text: str) -> tuple[str, ...]:
    """Identify which Algerian legal domains apply to a query or clause."""
    norm = normalize_arabic_and_latin(text)
    matched: list[str] = []
    for domain, keywords in DOMAIN_KEYWORDS.items():
        if any(kw in norm for kw in keywords):
            matched.append(domain)
    return tuple(matched)


def detect_cross_law_interactions(domains: set[str], query_norm: str, lang: str) -> list[str]:
    """Return concrete cross-law interactions/conflicts relevant to the combined domains."""
    interactions: list[str] = []

    if "startup_labels" in domains and ("sas" in query_norm or "company_creation" in domains):
        if lang in ("ar", "ary-dz"):
            interactions.append(
                "ترابط القوانين (20-254 مع 22-09): لا يمكن تأسيس شركة مساهمة بسيطة (SAS) مباشرة منذ اليوم الأول إلا بعد الحصول على علامة «مؤسسة ناشئة» عبر `startup.dz` (أو التأسيس أولاً كـ EURL/SARL ثم التحويل إلى SAS)."
            )
        elif lang == "fr":
            interactions.append(
                "Interaction (Décret 20-254 & Loi 22-09) : la forme SAS est réservée exclusivement aux sociétés titulaires du label Start-up (`startup.dz`). Créez d'abord une EURL/SARL puis transformez-la après obtention du label."
            )
        else:
            interactions.append(
                "Cross-law link (Decree 20-254 & Law 22-09): You cannot incorporate an SAS on day 1 without first holding the Startup label (`startup.dz`); founders typically start as EURL/SARL and convert after receiving the label."
            )

    if "ecommerce_digital" in domains and "data_protection" in domains:
        if lang in ("ar", "ary-dz"):
            interactions.append(
                "ترابط القوانين (18-05 مع 18-07 / 25-11): المادة 8 من قانون التجارة الإلكترونية (18-05) تفرض استضافة الموقع في الجزائر ونطاق `.com.dz` وإيداعه في CNRC (المادة 9)، وهذا يتقاطع مع متطلبات توطين المعطيات والترخيص المسبق للنقل للخارج لدى ANPDP (المادتان 44 و45)."
            )
        elif lang == "fr":
            interactions.append(
                "Interaction (Loi 18-05 & Loi 18-07/25-11) : l'e-commerce impose l'hébergement physique en Algérie + domaine `.com.dz` + dépôt CNRC (Art. 8–9, Loi 18-05), ce qui évite aussi le blocage ANPDP sur les transferts vers un cloud étranger (Art. 44–45, Loi 18-07)."
            )
        else:
            interactions.append(
                "Cross-law link (Law 18-05 & Law 18-07/25-11): E-commerce requires physical hosting in Algeria + `.com.dz` + CNRC domain filing (Art. 8–9, Law 18-05), which also keeps customer personal data onshore instead of triggering strict ANPDP foreign-cloud transfer authorization (Art. 44–45, Law 18-07)."
            )

    if "taxes_social_autoentrepreneur" in domains and (
        "auto" in query_norm or "22-23" in query_norm or "مقاول" in query_norm
    ) and ("startup_labels" in domains or "sas" in query_norm or "hire" in query_norm or "employees" in query_norm or "عمال" in query_norm):
        if lang in ("ar", "ary-dz"):
            interactions.append(
                "تعارض/حدود (القانون 22-23 مقابل 20-254 و 22-09): صفة المقاول الذاتي (سقف 5 ملايين دج، ضريبة IFU 0.5%) فردية ومعفاة من السجل التجاري، ولا تسمح بفتح رأس المال لمستثمرين أو اعتماد شكل SAS؛ للانتقال لشركة ناشئة يلزم التأسيس كشركة."
            )
        elif lang == "fr":
            interactions.append(
                "Limite (Loi 22-23 vs Décret 20-254 / Loi 22-09) : l'Auto-entrepreneur (plafond 5M DZD, IFU 0,5 %) est un statut individuel sans RC qui ne permet ni SAS ni levée de fonds en capital ; il faut créer une société pour viser le label Start-up."
            )
        else:
            interactions.append(
                "Boundary (Law 22-23 vs Decree 20-254 / Law 22-09): Auto-Entrepreneur (`anae.dz`, 5M DZD cap, 0.5% IFU) is strictly an individual status exempt from CNRC—it cannot adopt SAS or take equity investors before incorporating a company."
            )

    foreign_ownership_context = (
        "foreign ownership" in query_norm
        or "foreign investor" in query_norm
        or "foreigner" in query_norm
        or "detention etrangere" in query_norm
        or "investissement etranger" in query_norm
        or "actionnaire etranger" in query_norm
        or "societe etrangere" in query_norm
        or "ملكيه اجنبيه" in query_norm
        or "مستثمر اجنبي" in query_norm
        or "شركه اجنبيه" in query_norm
        or "51/49" in query_norm
        or "100%" in query_norm
        or "france" in query_norm
    )
    if "company_creation" in domains and foreign_ownership_context and "data_protection" in domains:
        if lang in ("ar", "ary-dz"):
            interactions.append(
                "ترابط القوانين (22-18 مع 18-07): رغم إمكانية الملكية الأجنبية بنسبة 100% في القطاعات غير الاستراتيجية (القانون 22-18)، تخضع الشركة الجزائرية أو الأجنبية التي تعالج معطيات في الجزائر بالكامل لالتزامات ANPDP (الموافقة، التصريح، وتوطين/ترخيص النقل)."
            )
        elif lang == "fr":
            interactions.append(
                "Interaction (Loi 22-18 & Loi 18-07/25-11) : même détenue à 100 % par des étrangers dans un secteur non stratégique, la société (ou entité utilisant des moyens en Algérie) reste soumise aux déclarations et autorisations ANPDP."
            )
        else:
            interactions.append(
                "Cross-law link (Law 22-18 & Law 18-07/25-11): Even with 100% foreign ownership in non-strategic sectors, the Algerian company (and foreign entities using automated means in Algeria) must comply fully with ANPDP declarations and transfer authorizations."
            )

    return interactions


def build_query_plan(query: str, lang: str) -> QueryPlan:
    """Decompose a simple or multi-part query into sub-queries, domains, and cross-law links."""
    raw_clauses = [c.strip(" ,.;?؟") for c in SPLIT_CLAUSE_RE.split(query) if c and c.strip(" ,.;?؟")]

    # Merge overly short fragments (<= 2 words) with the adjacent clause so context isn't lost.
    merged: list[str] = []
    for clause in raw_clauses:
        if merged and len(clause.split()) <= 2:
            merged[-1] = f"{merged[-1]} {clause}"
        else:
            merged.append(clause)

    if not merged:
        merged = [query.strip()]

    sub_queries: list[SubQuery] = []
    all_domains: list[str] = []
    for clause in merged:
        domains = detect_domains(clause)
        laws, articles = extract_legal_references(clause)
        sub_queries.append(
            SubQuery(
                text=clause,
                domains=domains,
                laws=tuple(sorted(laws)),
                articles=tuple(sorted(articles)),
            )
        )
        for d in domains:
            if d not in all_domains:
                all_domains.append(d)

    # Also detect domains across the full combined query in case keywords span clauses.
    for d in detect_domains(query):
        if d not in all_domains:
            all_domains.append(d)

    is_complex = len(sub_queries) >= 2 or len(all_domains) >= 2
    interactions = detect_cross_law_interactions(set(all_domains), normalize_arabic_and_latin(query), lang)

    return QueryPlan(
        original_query=query,
        is_complex=is_complex,
        sub_queries=tuple(sub_queries),
        all_domains=tuple(all_domains),
        interactions=tuple(interactions),
    )
