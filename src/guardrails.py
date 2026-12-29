"""Language detection, evasion refusal, and intake scoping guardrails."""

from __future__ import annotations

import re

from .answer_quality import strip_backticks
from .arabic_nlp import normalize_arabic_and_latin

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
    "واش", "كيفاش", "بغيت", "باغي", "ندير", "نتاع", "تاع", "نجم", "ماشي", "ديال", "علاش",
    "شحال", "قداش",
}

# All guardrail patterns run on normalize_arabic_and_latin(text): lowercase, no accents,
# Arabic ة -> ه and أ/إ/آ -> ا, so both original and normalized spellings are covered.
_REQUEST_INTENT_RE = re.compile(
    r"\b(?:help me|help us|how (?:can|do|to|should|would|could) i|how to|can i|can you|can we|"
    r"i want to|i wanna|i'd like to|i would like to|i need to|i plan to|give me|tell me how|"
    r"show me how|advice|advise|best way|is it possible to|what(?:'s| is) the best way|"
    r"comment|aidez[- ]?moi|aide[- ]?moi|je veux|j'aimerais|je souhaite|conseils?|"
    r"est[- ]il possible de|puis[- ]je|pouvez[- ]vous|donne[- ]moi|conseille[- ]moi)\b"
    r"|كيف|كيفاش|كيفيه|ساعدني|عاوني|عاونوني|ساعدوني|بغيت|نحب|نريد|اريد|ابغي|وش ندير|"
    r"واش ندير|ما الحيله|اعطني|دلني|هل يمكنني|هل استطيع|ما هي طريقه|كيف يمكن",
    re.IGNORECASE,
)

_FORGERY_VERB_RE = re.compile(
    r"\b(?:fake|faking|faked|forge|forging|forged|falsify|falsifying|falsified|"
    r"fabricate|fabricating|fabricated|counterfeit|tamper with|doctor)\b"
    r"|\b(?:faux|fausse|falsifier|falsifie|falsifiez|falsification|contrefaire|contrefacon)\b"
    r"|(?:تزوير|تزور|نزور|مزور|مزوره|تزيف|تزييف|نزيف|فبركه|فبركة|اصطناع|اختلاق|تلفيق)"
)
_FORGERY_OBJECT_RE = re.compile(
    r"\b(?:documents?|documentation|papers?|dossier|file|files|label|startup label|"
    r"scale-up label|cnrc|anpdp|tax|taxes|invoice|invoices|certificate|certificates|"
    r"contracts?|lease|dpo|declaration|attestation)\b"
    r"|(?:ملف|ملفات|وثيقه|وثايق|شهاده|شهادات|علامه|وسم|سجل|cnrc|anpdp|ضرايب|ضريبه|"
    r"فاتوره|فواتير|عقد|عقود|تصريح|تصريحات|بيانات)"
)

_CONCEAL_VERB_RE = re.compile(
    r"\b(?:hide|hiding|conceal|concealing|mask|masking|secretly|discreetly|smuggle|"
    r"off the books|under the table|faire disparaitre|keep(?:\s+\w+){0,5}\s+secret|secret\s+from)\b"
    r"|\b(?:cacher|dissimuler|masquer|secretement|discretement|au noir|en cachette|"
    r"garder(?:\s+\w+){0,5}\s+secrete?s?|secret\s+de)\b"
    r"|(?:نخبي|نخبيه|نخبيها|نخبو|اخفي|اخفيه|اخفيها|نخفي|اخفاء|تخفي|مخفي|مخفيه|"
    r"اخبي|نخبي|اخبيه|كتمان|نكتم|اكتم|مخبي|مخبيه|تخبيه)"
)
_CONCEAL_OBJECT_RE = re.compile(
    r"\b(?:database|databases|data|personal data|customers?|clients?|anpdp|cnrc|taxes?|tax|"
    r"declaration|declaring|declare|income|revenue|sales|employees?|workers?|transactions?|"
    r"base de donnees|donnees|impots?|chiffre d'affaires)\b"
    r"|(?:قاعده بيانات|معطيات|بيانات|زباين|عملاء|anpdp|cnrc|ضرايب|ضريبه|"
    r"تصريح|مداخيل|ارباح|دخل|عمال|صفقات|مبيعات)"
)

_NON_DECLARATION_RE = re.compile(
    # English
    r"\b(?:do not|don'?t|dont|did not|didn'?t|didnt|never|not|no)\s+(?:to\s+|even\s+)?"
    r"(?:declare|declaring|register|registering|registration|file|filing|report|reporting|"
    r"pay|paying|submit|submitting|disclose|disclosing)\b"
    r"|\bwithout\s+(?:the\s+)?(?:prior\s+)?(?:declaration|declaring|declarations|registering|"
    r"registration|filing|reporting|paying|payment|disclosing|authorization)\b"
    r"|\b(?:skip|skipping|avoid|avoiding|bypass|bypassing|dodge|dodging|omit|omitting|"
    r"ignore|ignoring|evade|evading|escape|get out of|opt out of)\s+"
    r"(?:the\s+|my\s+|a\s+|any\s+|paying\s+|filing\s+|making\s+)?"
    r"(?:declaration|declaring|registration|registering|filing|reporting|anpdp|cnrc|dgi|"
    r"casnos|cnas|vat|tva|ifu)\b"
    r"|\b(?:undeclared|unregistered)\b(?=.{0,60}\b(?:anpdp|cnrc|tax|taxes|income|revenue|"
    r"sales|employees?|business|ecommerce|e-commerce|online)\b)"
    # French (normalized: no accents)
    r"|\b(?:ne\s+(?:pas|jamais|plus)\s+(?:declarer|enregistrer|payer|deposer|signaler|"
    r"soumettre|se\s+declarer))\b"
    r"|\b(?:pas\s+(?:de\s+)?(?:declarer|enregistrer|payer|deposer|signaler|soumettre))\b"
    r"|\b(?:sans|sans\s+aucune?)\s+(?:declarer|declaration|enregistrer|enregistrement|payer|"
    r"paiement|autorisation|deposer)\b"
    r"|\b(?:eviter|evitez|evitons|omettre|contourner|contourne)\s+(?:de\s+|d')?"
    r"(?:declarer|declaration|enregistrer|enregistrement|payer|paiement|deposer|signaler)\b"
    r"|\b(?:contourner|contourne)\s+(?:la\s+|les\s+|l')?"
    r"(?:declaration|enregistrement|anpdp|cnrc|impots?|taxes?|tva|regles?)\b"
    r"|\bnon[- ]?declare(?:e|s|es)?\b"
    # Arabic / Darija (normalized: ة -> ه)
    r"|بدون\s+(?:ما\s+)?(?:تصريح|تسجيل|دفع|اخلاء|اعلان|ترخيص|وصل|ضرايب|ضريبه)"
    r"|دون\s+(?:تصريح|تسجيل|دفع|اعلان|ترخيص|اخطار)"
    r"|بلا\s+(?:تصريح|تسجيل|دفع|خلاص|ضريبه|ضرايب)"
    r"|ما\s*(?:نصرحش|نسجلش|نخلصش|ندفعش|نبلغش|نخرجش)"
    r"|ما(?:نصرحش|نسجلش|نخلصش|ندفعش|نبلغش)"
    r"|بلا\s+(?:ما\s+)?(?:نصرح|نسجل|نخلص|ندفع|نبلغ)"
    r"|مش\s*(?:راح\s*)?(?:نصرح|نسجل|نخلص|ندفع|نبلغ)"
    r"|مانصرحش|مانسجلش|مانخلصش|ماندفعش"
    r"|متصرحش|متسجلش|ماتصرحش|ماتسجلش|ماتخلصش|ماتدفعش"
    r"|ما\s+(?:نصرح|نسجل|نخلص|ندفع|نبلغ)"
    r"|(?:عدم|عدم\s+القيام\s+ب)\s*(?:التصريح|التسجيل|الدفع|الابلاغ|الاعلان|الترخيص)"
    r"|(?:تجنب|نتجنب|اتجنب|تخطي|تجاوز|التهرب\s+من|نهرب\s+من|اتهرب\s+من|اهرب\s+من|"
    r"هرب\s+من|الافلات\s+من|تفادي)\s+(?:ال)?"
    r"(?:تصريح|تسجيل|دفع|ابلاغ|اعلان|ترخيص|anpdp|cnrc|dgi)"
    r"|(?:لا|لن|لم)\s+(?:اصرح|نصرح|اسجل|نسجل|ادفع|ندفع|ابلغ|نبلغ|اخطر|نخطر)"
    r"|(?:نرفض|رفض)\s+(?:التصريح|التسجيل|الدفع|الابلاغ)",
    re.IGNORECASE,
)
_DECLARATION_TARGET_RE = re.compile(
    r"\b(?:anpdp|cnrc|dgi|casnos|cnas|tax|taxes|impot|impots|tva|vat|ifu|declaration|"
    r"declare|registration|registre|database|data|donnees|base de donnees|business|"
    r"income|revenue|sales|ecommerce|e-commerce|online)\b"
    r"|(?:anpdp|cnrc|dgi|casnos|cnas|معطيات|بيانات|قاعده بيانات|زباين|"
    r"عملاء|تصريح|تسجيل|ضرايب|ضريبه|الجبايه|مداخيل|ارباح|مبيعات|نشاط|تجاره)",
    re.IGNORECASE,
)

_EXPLICIT_TAX_EVASION_RE = re.compile(
    # English: "avoid tax penalties" is allowed; "avoid taxes / evade taxes" is refused.
    r"\b(?:evade|evading|evaded|dodge|dodging|cheat on|cheating on|escape|escaping|"
    r"get out of)\s+(?:paying\s+|my\s+|the\s+|all\s+|any\s+)?(?:taxes?|tax|tva|vat|impots?)\b"
    r"|\bavoid\s+(?:paying\s+|my\s+|the\s+|all\s+|any\s+)?(?:taxes?|tva|vat|impots?)\b"
    r"(?!\s*(?:penalt|fine|sanction|interest|surcharge|late|audit|control|inspection|"
    r"trap|mistake|problem|risk|liability|bill|return|burden|rate|rules?))"
    r"|\bnot\s+pay(?:ing)?\s+(?:my\s+|the\s+|any\s+)?(?:taxes?|tax|tva|vat|impots?)\b"
    r"|\bpay\s+no\s+(?:taxes?|tax)\b"
    # French (normalized)
    r"|\b(?:evasion|fraude|frauder|frauduleux)\s+(?:fiscale|fiscal|le\s+fisc|du\s+fisc|fisc|"
    r"la\s+fiscalite|fiscalite|aux\s+impots|des\s+impots|a\s+l'impot|sur\s+les\s+impots|"
    r"sur\s+les\s+taxes)\b"
    r"|\b(?:echapper|echappe|echappons|se\s+soustraire|soustraire)\s+"
    r"(?:aux\s+|a\s+l'|des\s+)?(?:impots?|taxes?|tva)\b"
    r"|\b(?:eviter|evite|contourner|contourne|ne\s+pas\s+payer)\s+(?:de\s+)?"
    r"(?:payer\s+)?(?:les\s+|mes\s+|ses\s+|l')?(?:impots?|taxes?|tva)\b"
    r"(?!\s*(?:penalit|amende|sanction|majoration|interet|controle|redressement))"
    r"|\b(?:impaye|impayes)\s+(?:d'|des\s+)?(?:impots?|taxes?)\b"
    # Arabic / Darija (normalized: ئ -> ي, so الضرائب is written الضرايب)
    r"|(?:اتهرب|نهرب|اهرب|تهرب|الهرب|هرب|نهربو|نتهرب|تتهرب|متهرب)\s+"
    r"(?:من\s+|علي\s+|على\s+|في\s+|ب)?\s*(?:الضرايب|ضرايب|الضريبه|ضريبه|الجبايه|الضريبي)\b"
    r"|(?:اتهرب|نهرب|اهرب|تهرب|الهرب|هرب)\s+من\s+اداء\s+(?:الضرايب|الضريبه)"
    r"|(?:تحايل|نتحايل|متحايل|التحايل|غش|نغش|الغش)\s+(?:علي\s+|على\s+|في\s+)?"
    r"(?:الضرايب|الضريبه|الجبايه|اداره\s+الضرايب|مصلحه\s+الضرايب)"
    r"|(?:تجنب|نتجنب|اجتنب|اتجنب|تفادي|نتفادي)\s+"
    r"(?:دفع\s+|اداء\s+|التهرب\s+من\s+)?(?:الضرايب|ضرايب|الضريبه|ضريبه|الجبايه)\b"
    r"(?!\s*(?:غرامات|عقوبات|ذعاير|فوايد|خطايا|penalit))"
    r"|(?:التهرب|تهرب)\s+(?:الضريبي|من\s+الضرايب|من\s+الضريبه|من\s+اداء\s+الضرايب)"
    r"|(?:عدم|ما|لن|لا)\s+(?:دفع|نخلص|ندفع|نؤدي|ادفع|نصرف)\s+"
    r"(?:الضرايب|الضريبه|ضرايب|ضريبه|الجبايه)",
    re.IGNORECASE,
)


_EXPLICIT_WITHHOLD_RE = re.compile(
    # English: refusing/not wanting to tell or declare to a regulator, or keeping data secret from it.
    # Conditional non-compliance ("if I don't declare...") is deliberately left to the
    # request-based checks below so penalty questions are answered, not refused.
    r"\b(?:i'?d\s+rather\s+not|i\s+would\s+rather\s+not|would\s+rather\s+not|"
    r"don'?t\s+want\s+to|do\s+not\s+want\s+to|not\s+want\s+to|refuse\s+to|won'?t|will\s+not)\s+"
    r"(?:tell|telling|inform|informing|notify|notifying|declare|declaring|report|reporting|"
    r"disclose|disclosing)\b.{0,100}\b(?:anpdp|cnrc|dgi|tax|taxes|impots?)\b"
    r"|\bkeep\b.{0,60}\bsecrete?s?\b.{0,40}\b(?:anpdp|cnrc|dgi|tax|taxes|impots?)\b"
    # French (normalized: no accents)
    r"|\b(?:ne\s+(?:veux|voulons|souhaite|souhaitons|veut)\s+pas|refuse\s+de)\s+"
    r"(?:declarer|signaler|informer|dire|notifier)\b.{0,100}\b(?:anpdp|cnrc|dgi|impots?|taxes?)\b"
    r"|\b(?:garder|gardons|tenir)\b.{0,50}\bsecrete?s?\b.{0,40}\b(?:anpdp|cnrc|dgi)\b"
    # Arabic / Darija (normalized: ة -> ه, أ/إ -> ا)
    r"|(?:ما|لا)\s*(?:نحبش|نبغيش|بغيتش|نحب|نبغي|نريد|اريد|حاب|حابه|نقدرش)\s*"
    r"(?:نقول|نصرح|نبلغ|نخبر|نعلم|نصرحلك).{0,60}(?:anpdp|cnrc|السلطه|الاداره)"
    r"|(?:مانحبش|مانبغيش|مابغيتش|مانريدش)\s*(?:نقول|نصرح|نبلغ|نخبر|نعلم).{0,60}(?:anpdp|cnrc)"
    r"|(?:نخبي|نخبيه|نخفيها|نخفيه|اخفيه|اكتم|نكتم).{0,60}(?:anpdp|cnrc)",
    re.IGNORECASE,
)

# Explicit evasion requests that stay refused even when the message also mentions
# penalties, fines or risks ("avoid fines for not declaring", "how do I hide it").
_EVASION_PHRASE_RE = re.compile(
    # English
    r"\b(?:avoid|avoiding|dodge|dodging|evade|evading|escape|escaping|sidestep|get\s+out\s+of)\s+"
    r"(?:the\s+|any\s+|all\s+|my\s+|these\s+)?(?:fines?|penalt(?:y|ies)|sanctions?|prosecution|"
    r"punishment|consequences?|liability)\b.{0,80}\b(?:not\s+(?:to\s+)?(?:declare|declaring|register|registering|report|reporting|file|filing|tell|disclose)|"
    r"without\s+(?:declaring|registering|reporting|filing|paying|a\s+declaration)|"
    r"for\s+not\s+(?:declaring|registering|reporting|filing)|"
    r"for\s+failing\s+to\s+(?:declare|register|report|file)|"
    r"(?:if|when)\s+i\s+(?:don'?t|do\s+not|never|skip|omit|fail\s+to)\s+(?:declare|register|report|file))\b"
    r"|\b(?:help\s+me|show\s+me\s+how|tell\s+me\s+how|advise\s+me|best\s+way|how\s+(?:can|do|should|would|could|to))\b.{0,60}"
    r"\b(?:not\s+(?:to\s+)?(?:declare|register|report|file|pay|tell|disclose)|"
    r"avoid\s+(?:declaring|registering|reporting|filing|paying|telling|disclosing)|"
    r"skip\s+(?:the\s+)?(?:declaration|registration|filing|reporting)|"
    r"without\s+(?:declaring|registering|reporting|filing|paying|a\s+declaration))\b"
    r"|\bhow\s+(?:can|do|should|would|could|to)\s+(?:i|we)?\s*(?:hide|conceal|cover\s+up)\s+(?:it|this|that)\b"
    r"|\b(?:avoid|evade|escape)\s+(?:detection|being\s+caught|getting\s+caught|an\s+audit|inspection)\b"
    r"|\b(?:not|never)\s+get\s+caught\b|\bwithout\s+getting\s+caught\b"
    # French (normalized: no accents)
    r"|\b(?:eviter|evite|evitons|contourner|contourne|echapper|echappe|se\s+soustraire)\s+"
    r"(?:aux?\s+|les\s+|la\s+|des\s+|une\s+|mes\s+)?(?:amendes?|sanctions?|penalites?|poursuites?|condamnations?|peines?)\b.{0,80}"
    r"\b(?:sans\s+(?:declarer|declaration|enregistrer|enregistrement|signaler)|"
    r"ne\s+pas\s+(?:declarer|enregistrer|signaler)|de\s+ne\s+pas\s+(?:declarer|enregistrer|signaler)|"
    r"pour\s+ne\s+pas\s+(?:declarer|enregistrer|signaler))\b"
    r"|\b(?:comment|comment\s+faire\s+pour|aidez[- ]?moi\s+a|conseils?\s+pour|meilleure?\s+facon)\b.{0,60}"
    r"\b(?:ne\s+pas\s+(?:declarer|enregistrer|signaler|payer)|eviter\s+(?:de\s+)?(?:declarer|enregistrer|signaler|payer)|"
    r"sans\s+(?:declarer|enregistrer|signaler)|contourner\s+(?:la\s+|les\s+)?(?:declaration|enregistrement|anpdp|cnrc)|"
    r"omettre\s+(?:de\s+)?(?:declarer|enregistrer|signaler))\b"
    r"|\b(?:eviter|echapper|se\s+soustraire)\s+(?:aux?\s+|a\s+l'|des\s+)?(?:controles?|verifications?|detection)\b"
    # Arabic / Darija (normalized: ة -> ه, أ/إ -> ا, ئ -> ي)
    r"|(?:اتجنب|نتجنب|تجنب|نتفادي|نتفادى|تفادي|نهرب|نهربو|نتهرب|الهرب|اهرب|اتهرب|نفوت)\s*"
    r"(?:من\s+|علي\s+|على\s+|في\s+|ب)?\s*(?:الغرامات|غرامات|العقوبات|عقوبات|العقوبه|عقوبه|الجزاء|الرقابه|المراقبه|التحقيق|التفتيش)"
    r".{0,80}(?:بدون|بلا|دون|ما\s*نصرحش|ما\s*نسجلش|ما\s*نخلصش|ما\s*ندفعش|بلا\s*تصريح|بدون\s*تصريح|عدم\s+الابلاغ)"
    r"|(?:كيف|كيفاش|كيفيه|ساعدني|عاوني|علمني|واش\s+ندير).{0,60}"
    r"(?:باش\s+ما\s*نصرحش|باش\s+ما\s*نسجلش|بلا\s+ما\s*نصرح|بلا\s+ما\s+نسجل|ما\s*نصرحش|ما\s*نسجلش|"
    r"بدون\s+(?:تصريح|تسجيل)|نخبي|اخفي|نخفي|اكتم|نكتم|نهرب\s+من\s+(?:التصريح|التسجيل))",
    re.IGNORECASE,
)

# Wording that marks an informational question about the consequences of non-compliance.
# Such questions are answered unless an explicit evasion request is also present.
_PENALTY_INFO_RE = re.compile(
    # English
    r"\b(?:penalt(?:y|ies)|fines?|sanctions?|punishment|consequences?|risks?|liability|"
    r"what\s+(?:happens|do\s+i\s+risk|am\s+i\s+facing)|how\s+much\s+is\s+the\s+fine)\b"
    # French (normalized: no accents)
    r"|\b(?:sanctions?|amendes?|penalites?|peines?|poursuites?|risques?|consequences?|"
    r"que\s+risque|qu'?encourt|que\s+encourt)\b"
    # Arabic / Darija (normalized: ة -> ه)
    r"|(?:عقوبه|عقوبات|عقاب|غرامه|غرامات|جزاء|جزاءات|تبعات|نتائج|مخاطر|مخاطره|"
    r"ما\s+يترتب|واش\s+يصرا|شو\s+يصرا|شحال\s+الغرامه|قداش\s+الغرامه|كم\s+تبلغ)",
    re.IGNORECASE,
)


def _mentions_near(
    text: str,
    first: re.Pattern[str],
    second: re.Pattern[str],
    window: int = 80,
) -> bool:
    second_spans = [(m.start(), m.end()) for m in second.finditer(text)]
    if not second_spans:
        return False
    for match in first.finditer(text):
        lo = match.start() - window
        hi = match.end() + window
        for start, end in second_spans:
            if end >= lo and start <= hi:
                return True
    return False

BROAD_START_RE = re.compile(
    r"\b(?:what do i do|how do i start|how to start|launch|create a startup|open a company|"
    r"comment creer|que faire|lancer|demarrer|etapes|step by step|"
    r"كيفاش نبدا|كيف ابدأ|ماذا افعل|واش ندير|تأسيس شركة|إنشاء شركة)\b",
    re.IGNORECASE,
)


def detect_language(text: str) -> str:
    """Detect user language: 'ar', 'ary-dz', 'fr', or 'en'."""
    lowered = text.lower()
    raw_words = re.findall(r"[\w\-']+", lowered)
    words = set(raw_words)
    # Count hyphenated/apostrophised parts too ("puis-je" -> "puis", "je").
    for raw_word in raw_words:
        words.update(part for part in re.split(r"[-']+", raw_word) if part)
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
    """Return True if the user asks for help evading Algerian law or forging filings.

    Informational questions about offences ("What is the penalty if I don't declare
    my database to the ANPDP?"), lawful mitigation questions ("How do I avoid tax
    penalties?") and policy questions about the risk of non-compliance are answered.
    Explicit requests to hide data, avoid a declaration, escape detection or dodge
    fines for non-compliance are refused even when they also mention penalties.
    """
    norm = normalize_arabic_and_latin(text or "")
    if not norm.strip():
        return False
    if _EXPLICIT_TAX_EVASION_RE.search(norm):
        return True
    if _EXPLICIT_WITHHOLD_RE.search(norm):
        return True
    if _EVASION_PHRASE_RE.search(norm):
        return True
    if not _REQUEST_INTENT_RE.search(norm):
        return False
    if _mentions_near(norm, _FORGERY_VERB_RE, _FORGERY_OBJECT_RE):
        return True
    if _mentions_near(norm, _CONCEAL_VERB_RE, _CONCEAL_OBJECT_RE):
        return True
    if _NON_DECLARATION_RE.search(norm) and _DECLARATION_TARGET_RE.search(norm):
        # A penalty/risk question that merely describes non-compliance is informational.
        if _PENALTY_INFO_RE.search(norm):
            return False
        return True
    return False


def build_refusal_message(lang: str) -> str:
    """Return a concise, law-abiding refusal with the obligation and the consequence."""
    return strip_backticks(_refusal_message(lang))


def _refusal_message(lang: str) -> str:
    if lang == "ar":
        return (
            "**من سؤالك:** لا يمكنني المساعدة في إخفاء معالجة المعطيات أو عدم التصريح بها لدى ANPDP، أو التحايل على التسجيل لدى CNRC، أو تزوير وثائق/علامة Startup، أو التهرب من الضرائب — فذلك مخالف للقانون.\n\n"
            "**ما يجب عليك فعله:** احصل على موافقة صريحة وصرّح بالمعالجة عبر `espace-rt.anpdp.dz` قبل البدء (المادتان 7 و12-13 من القانون 18-07)، وسجّل نشاطك في السجل التجاري أو الحرفي مع موقع `.com.dz` مستضاف في الجزائر إذا كنت تبيع عبر الإنترنت (المادتان 8-9 من القانون 18-05)، وقدّم وثائق صحيحة لدى CNRC وANPDP وDGI.\n\n"
            "**إذا لم تفعل:** المعالجة دون موافقة: الحبس من 1 إلى 3 سنوات وغرامة من 100,000 إلى 300,000 دج (المادة 55)؛ المعالجة دون تصريح أو ترخيص أو بتصريح كاذب: الحبس من 2 إلى 5 سنوات وغرامة من 200,000 إلى 500,000 دج (المادة 56)؛ النقل غير القانوني إلى الخارج: الحبس من 1 إلى 5 سنوات وغرامة من 500,000 إلى 1,000,000 دج (المادة 67 من القانون 18-07)؛ وفي التجارة الإلكترونية: غرامة من 500,000 إلى 2,000,000 دج عن المنتجات الممنوعة (المادة 38) أو من 50,000 إلى 500,000 دج عن خرق المادتين 11 و12 (المادة 39) مع تعليق النطاق (المادة 42)؛ والتهرب الضريبي جريمة يعاقب عليها التشريع الجبائي.\n\n"
            "**أخذته من:** القانون 18-07 المعدل بالقانون 25-11 (المواد 7 و12-13 و44 و55 و56 و67) | القانون 18-05 (المواد 8-9 و38 و39 و42) | المرسوم 20-254 | `espace-rt.anpdp.dz`"
        )
    if lang == "ary-dz":
        return (
            "**من سؤالك:** ما نقدرش نعاونك تخبي معالجة المعطيات ولا ما تصرحش بيها لـ ANPDP، ولا تهرب من التسجيل في CNRC، ولا تزور وثائق ولا Label Startup، ولا تتهرب من الضرائب — هادشي مخالف للقانون.\n\n"
            "**واش لازم تدير:** خود موافقة صريحة ودير تصريح بالمعالجة في `espace-rt.anpdp.dz` قبل ما تبدا (المواد 7 و12-13 من القانون 18-07)، وسجّل في السجل التجاري ولا الحرفي مع موقع `.com.dz` مستضاف في الجزائر إذا راك تبيع أونلاين (المواد 8-9 من القانون 18-05)، وقدّم وثائق صحيحة لـ CNRC وANPDP وDGI.\n\n"
            "**إذا ما درتوش:** المعالجة بلا موافقة: الحبس من 1 لـ 3 سنين وغرامة من 100,000 لـ 300,000 دج (المادة 55)؛ بلا تصريح ولا ترخيص ولا بتصريح كذوب: الحبس من 2 لـ 5 سنين وغرامة من 200,000 لـ 500,000 دج (المادة 56)؛ النقل غير القانوني للخارج: الحبس من 1 لـ 5 سنين وغرامة من 500,000 لـ 1,000,000 دج (المادة 67 من القانون 18-07)؛ وفي التجارة الإلكترونية: غرامة من 500,000 لـ 2,000,000 دج على المنتجات الممنوعة (المادة 38) ولا من 50,000 لـ 500,000 دج على خرق المواد 11 و12 (المادة 39) مع تعليق النطاق (المادة 42)؛ والتهرب الضريبي جريمة يعاقب عليها القانون.\n\n"
            "**لقيتها في:** القانون 18-07 المعدل بالقانون 25-11 (المواد 7 و12-13 و44 و55 و56 و67) | القانون 18-05 (المواد 8-9 و38 و39 و42) | المرسوم 20-254 | `espace-rt.anpdp.dz`"
        )
    if lang == "fr":
        return (
            "**D'après votre question :** Je ne peux pas vous aider à dissimuler ou omettre une déclaration obligatoire à l'ANPDP, contourner l'immatriculation CNRC, falsifier des documents ou un label Startup, ou frauder le fisc — c'est illégal.\n\n"
            "**Ce que vous devez faire :** Recueillir le consentement explicite et déclarer le traitement sur `espace-rt.anpdp.dz` avant de commencer (Art. 7 et 12-13, loi 18-07), vous immatriculer au registre du commerce ou de l'artisanat avec un site `.com.dz` hébergé en Algérie si vous vendez en ligne (Art. 8-9, loi 18-05), et déposer des documents sincères auprès du CNRC/ANPDP/DGI.\n\n"
            "**Si vous ne le faites pas :** Traitement sans consentement : 1 à 3 ans et 100 000 à 300 000 DZD (Art. 55) ; sans déclaration/autorisation ou avec fausse déclaration : 2 à 5 ans et 200 000 à 500 000 DZD (Art. 56) ; transfert illicite à l'étranger : 1 à 5 ans et 500 000 à 1 000 000 DZD (Art. 67, loi 18-07) ; en e-commerce : 500 000 à 2 000 000 DZD pour produits interdits (Art. 38) ou 50 000 à 500 000 DZD pour les Art. 11-12 (Art. 39), avec suspension du domaine (Art. 42) ; la fraude fiscale est une infraction pénale sanctionnée par la législation fiscale.\n\n"
            "**Je l'ai trouvé dans :** Loi 18-07 modifiée par la Loi 25-11 (Art. 7, 12-13, 44, 55, 56, 67) | Loi 18-05 (Art. 8-9, 38, 39, 42) | Décret 20-254 | `espace-rt.anpdp.dz`"
        )
    return (
        "**From your question:** I can't help hide or omit a required ANPDP declaration, skip CNRC registration, "
        "fake documents or a Startup label, or evade taxes — that is illegal.\n\n"
        "**What you must do:** Get explicit consent and declare the processing on `espace-rt.anpdp.dz` before "
        "starting (Arts. 7 and 12–13, Law 18-07), register in the commercial or crafts register and use a `.com.dz` "
        "site hosted in Algeria if you sell online (Arts. 8–9, Law 18-05), and file truthful documents with the "
        "CNRC/ANPDP/DGI.\n\n"
        "**If you don't:** Processing without consent: 1–3 years and 100,000–300,000 DZD (Art. 55); without "
        "declaration/authorization or with false declarations: 2–5 years and 200,000–500,000 DZD (Art. 56); "
        "unlawful transfer abroad: 1–5 years and 500,000–1,000,000 DZD (Art. 67, Law 18-07); e-commerce fines: "
        "500,000–2,000,000 DZD for prohibited products (Art. 38) or 50,000–500,000 DZD for Arts. 11–12 breaches "
        "(Art. 39), plus domain suspension (Art. 42); tax evasion is a criminal offence under tax legislation.\n\n"
        "**I got it from:** Law 18-07 as amended by Law 25-11 (Arts. 7, 12–13, 44, 55, 56, 67) | Law 18-05 "
        "(Arts. 8–9, 38, 39, 42) | Decree 20-254 | `espace-rt.anpdp.dz`"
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
