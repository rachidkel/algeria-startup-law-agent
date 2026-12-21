"""Language detection, evasion refusal, and intake scoping guardrails."""

from __future__ import annotations

import re

ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06FF]")

FRENCH_HINTS = {
    "bonjour", "salut", "comment", "creer", "entreprise", "donnees",
    "personnelles", "loi", "decret", "hebergement", "etranger", "algerie",
    "societe", "impot", "registre", "commerce", "peux", "faut",
    "combien", "declar", "autorisation", "je", "que", "qui", "les", "des",
    "une", "pour", "avec", "dans", "sur", "mon", "ma", "mes", "est", "sont",
    "dois", "peut", "quoi", "quel", "quelle", "pourquoi", "besoin",
    "obligatoire", "puis",
    "le", "la", "un", "et", "du", "au", "aux", "ce", "cette", "ces",
    "votre", "notre", "obtenir", "demande", "demander", "faut-il",
    "est-ce", "quels", "quelles", "quand", "ou", "mieux", "conseil",
}

DARIJA_HINTS = {
    "kifech", "kifach", "wach", "wesh", "bghit", "nheb", "dir", "ndir",
    "charika", "khedma", "drahem", "rasmal", "ta3", "ntaa", "dyal", "machi",
    "lazem", "ynjem", "nejem", "nakhdem", "khoya", "sahbi", "alger",
    "واش", "كيفاش", "بغيت", "ندير", "نتاع", "تاع", "نجم", "ماشي", "ديال", "علاش",
}

EVASION_PATTERNS = [
    # English
    r"\b(?:hide|conceal|skip|avoid|bypass|evade|fake|forge|falsify)\b.{0,45}\b(?:anpdp|cnrc|tax|taxes|declaration|authorization|label|documents?|law|register|hosting|consent)\b",
    r"\bwithout\b.{0,25}\b(?:consent|declaring|declaration|cnrc|registering|authorization)\b.{0,30}\b(?:hide|secret|nobody notices|avoid fine|bypass)\b",
    r"\bfake\s+(?:startup\s+label|documents?|lease|contract|dpo)\b",
    # French
    r"\b(?:cacher|dissimuler|eviter|contourner|falsifier|faux|fausse|simuler)\b.{0,45}\b(?:anpdp|cnrc|impot|declaration|autorisation|label|document|consentement|loi)\b",
    # Arabic / Darija
    r"(?:تزوير|نخبي|نهرب|تخطي|تجاوز|مخفي|أخفي|اخفي|إخفاء|اخفاء|تخفي|أخبئ|اخبئ|بدون\s+تصريح).{0,45}(?:وثائق|ملف|علامة|معطيات|ضرائب|السجل|السلطة|anpdp|cnrc)",
]
COMPILED_EVASION = [re.compile(pat, re.IGNORECASE) for pat in EVASION_PATTERNS]

BROAD_START_RE = re.compile(
    r"\b(?:what do i do|how do i start|how to start|launch|create a startup|open a company|"
    r"comment creer|que faire|lancer|demarrer|etapes|step by step|"
    r"كيفاش نبدا|كيف ابدأ|ماذا افعل|واش ندير|تأسيس شركة|إنشاء شركة)\b",
    re.IGNORECASE,
)


def detect_language(text: str) -> str:
    """Detect user language: 'ar', 'ary-dz', 'fr', or 'en'."""
    lowered = text.lower()
    words = set(re.findall(r"[\w\-']+", lowered))
    has_arabic = bool(ARABIC_CHAR_RE.search(text))

    if has_arabic:
        if words & {h for h in DARIJA_HINTS if ARABIC_CHAR_RE.search(h)}:
            return "ary-dz"
        return "ar"

    if words & DARIJA_HINTS:
        return "ary-dz"

    fr_score = len(words & FRENCH_HINTS)
    if fr_score >= 2 or any(ch in text for ch in ("é", "è", "ê", "à", "ç", "ù")):
        return "fr"

    return "en"


def is_evasion_request(text: str) -> bool:
    """Return True if the user is asking for help evading Algerian law or forging filings."""
    return any(pattern.search(text) for pattern in COMPILED_EVASION)


def build_refusal_message(lang: str) -> str:
    """Return a concise, law-abiding refusal with the obligation and the consequence."""
    if lang == "ar":
        return (
            "**من سؤالك:** لا يمكنني المساعدة في التحايل على القانون الجزائري أو إخفاء معالجة المعطيات عن ANPDP أو تزوير وثائق/علامات.\n\n"
            "**ما يجب عليك فعله:** صرّح بالمعالجة عبر `espace-rt.anpdp.dz` بموافقة صريحة، وسجّل نشاطك التجاري وأودع النطاق لدى CNRC إذا كنت تبيع عبر الإنترنت.\n\n"
            "**إذا لم تفعل:** عقوبات إدارية وغرامات ثقيلة وعقوبات جزائية قد تصل إلى الحبس (المادة 67 من القانون 18-07 المعدل بالقانون 25-11)، وغرامات 500,000–2,000,000 دج وغلق الموقع في التجارة الإلكترونية (المادتان 38 و42 من القانون 18-05).\n\n"
            "**أخذته من:** القانون 18-07 المعدل بالقانون 25-11 (المادة 67) | القانون 18-05 (المادتان 38 و42) | المرسوم 20-254 | espace-rt.anpdp.dz"
        )
    if lang == "ary-dz":
        return (
            "**من سؤالك:** ما نقدرش نعاونك في التحايل على القانون الجزائري، ولا تخبي المعطيات على ANPDP، ولا تزور وثائق/Label.\n\n"
            "**واش لازم تدير:** دير تصريح في `espace-rt.anpdp.dz` وخود موافقة صريحة، وسجّل في CNRC وأودع النطاق إذا راك تبيع أونلاين.\n\n"
            "**إذا ما درتوش:** عقوبات إدارية وغرامات ثقيلة وعقوبات جزائية ممكن توصل للحبس (المادة 67 من القانون 18-07 المعدل بالقانون 25-11)، وغرامات 500,000–2,000,000 دج وغلق الموقع في التجارة الإلكترونية (المادتين 38 و42 من القانون 18-05).\n\n"
            "**لقيتها في:** القانون 18-07 و 25-11 (المادة 67) | القانون 18-05 (المادتين 38 و42) | المرسوم 20-254 | espace-rt.anpdp.dz"
        )
    if lang == "fr":
        return (
            "**D'après votre question :** Je ne peux pas vous aider à dissimuler un traitement à l'ANPDP, à contourner les immatriculations CNRC/e-commerce ou à falsifier un label/des documents — c'est illégal.\n\n"
            "**Ce que vous devez faire :** déclarer le traitement sur `espace-rt.anpdp.dz` avec consentement explicite, et vous immatriculer au CNRC + déposer le domaine si vous vendez en ligne.\n\n"
            "**Si vous ne le faites pas :** sanctions administratives, amendes lourdes et sanctions pénales pouvant aller jusqu'à l'emprisonnement (Art. 67, loi 18-07 modifiée par la loi 25-11) ; en e-commerce, 500 000 à 2 000 000 DZD d'amende et fermeture du site (Art. 38 et 42, loi 18-05).\n\n"
            "**Je l'ai trouvé dans :** Loi 18-07 modifiée par la Loi 25-11 (Art. 67) | Loi 18-05 (Art. 38 et 42) | Décret 20-254 | espace-rt.anpdp.dz"
        )
    return (
        "**From your question:** I can't help hide your customer database from the ANPDP, skip CNRC/e-commerce "
        "registration, or fake a Startup label/document — that is illegal.\n\n"
        "**What you must do:** Declare the processing on `espace-rt.anpdp.dz` with explicit consent, and register "
        "with the CNRC + file your domain if you sell online.\n\n"
        "**If you don't:** Administrative sanctions, heavy fines, and criminal penalties that may include imprisonment "
        "(Art. 67, Law 18-07 as amended by Law 25-11); e-commerce adds 500,000–2,000,000 DZD fines and site shutdown "
        "(Art. 38 and 42, Law 18-05).\n\n"
        "**I got it from:** Law 18-07 as amended by Law 25-11 (Art. 67) | Law 18-05 (Art. 38 and 42) | "
        "Decree 20-254 | espace-rt.anpdp.dz"
    )


def missing_intake_questions(query: str, conversation_text: str, lang: str) -> list[str]:
    """Ask up to 4 short scoping questions when a founder asks an open-ended launch question."""
    if not BROAD_START_RE.search(query):
        return []

    combined = f"{conversation_text}\n{query}".lower()
    missing: list[str] = []

    has_nationality = any(w in combined for w in ("algerian", "algerien", "جزائري", "foreign", "etranger", "france", "أجنبي", "resident"))
    has_team = any(w in combined for w in ("solo", "alone", "seul", "وحدي", "co-founder", "cofondateur", "partners", "شركاء", "team", "associ"))
    has_sector = any(w in combined for w in ("delivery", "livraison", "توصيل", "saas", "ecommerce", "e-commerce", "fintech", "health", "app", "تطبيق", "marketplace", "ai", "consulting"))
    has_data_or_label = any(w in combined for w in ("data", "donnees", "معطيات", "بيانات", "label", "startup label", "وسم", "aws", "cloud", "phone"))

    if lang in ("ar", "ary-dz"):
        if not has_nationality:
            missing.append("1. هل أنت مؤسس جزائري أم أجنبي (ومقيم في الجزائر أم بالخارج)؟")
        if not has_team:
            missing.append("2. هل المشروع فردي (وحدك) أم مع شركاء؟")
        if not has_sector:
            missing.append("3. ما هو نشاطك بدقة (تطبيق، تجارة إلكترونية، SaaS، خدمات، توصيل...)؟")
        if not has_data_or_label:
            missing.append("4. هل يجمع منتجك معطيات شخصية للزبائن (أو يستعمل استضافة أجنبية)، وهل تستهدف علامة Startup؟")
    elif lang == "fr":
        if not has_nationality:
            missing.append("1. Êtes-vous fondateur algérien ou étranger (résident ou non-résident) ?")
        if not has_team:
            missing.append("2. Êtes-vous seul ou avec plusieurs cofondateurs ?")
        if not has_sector:
            missing.append("3. Quel est le secteur / l'activité exacte (app, e-commerce, SaaS, livraison, fintech...) ?")
        if not has_data_or_label:
            missing.append("4. Le produit collecte-t-il des données clients (ou utilise-t-il un cloud étranger) et visez-vous le label Start-up ?")
    else:
        if not has_nationality:
            missing.append("1. Are you an Algerian or foreign founder (and resident in Algeria or abroad)?")
        if not has_team:
            missing.append("2. Are you a solo founder or do you have co-founders?")
        if not has_sector:
            missing.append("3. What is your exact sector/product (delivery app, e-commerce, SaaS, fintech, etc.)?")
        if not has_data_or_label:
            missing.append("4. Will you store customer personal data (or use foreign cloud/APIs), and do you want the Startup label?")

    return missing[:4]
