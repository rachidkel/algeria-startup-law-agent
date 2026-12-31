"""Deterministic fact extraction and strict-JSON action parsing for Check my startup.

The model only *chooses* an action. This module validates the action and
normalizes free-text answers into the fixed option keys used by the checklist
builder. Nothing here calls a model or touches session storage.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .arabic_nlp import normalize_arabic_and_latin

MAX_STEPS = 8
MAX_MODEL_CALLS = 12
MAX_DESCRIPTION_CHARS = 4000

FACT_ORDER: tuple[str, ...] = (
    "business_activity",
    "sells_online",
    "collects_personal_data",
    "data_hosting",
    "sends_marketing",
    "company_form",
)
FACTS = FACT_ORDER

OPTION_KEYS: dict[str, tuple[str, ...]] = {
    "business_activity": ("ecommerce", "saas", "crypto", "services", "other"),
    "sells_online": ("yes", "no", "not_sure"),
    "collects_personal_data": ("contact", "account", "payment", "sensitive", "mixed", "none", "not_sure"),
    "data_hosting": ("algeria_self", "algeria_provider", "abroad_cloud", "not_sure"),
    "sends_marketing": ("yes", "no", "not_sure"),
    "company_form": ("not_created", "auto_entrepreneur", "eurl_sarl", "sas", "other_existing", "not_sure"),
}

# Topics the checklist can build from the curated duty records.
CHECKLIST_TOPICS: tuple[str, ...] = (
    "crypto",
    "ecommerce",
    "company_creation",
    "auto_entrepreneur",
    "sas",
    "startup_label",
    "data_sensitive",
    "data_consent",
    "data_declare",
    "data_protect",
    "data_dpo",
    "data_transfer",
    "hosting_contract",
    "data_marketing",
)

# Topics Gemini may look up. These are fixed routing ids; "unknown" and
# "generic" are deliberately excluded.
LOOKUP_TOPICS: tuple[str, ...] = (
    "sas",
    "foreign_owner",
    "startup_label",
    "label_deadline",
    "scaleup",
    "ecommerce",
    "auto_entrepreneur",
    "data_sensitive",
    "data_db",
    "data_consent",
    "data_declare",
    "data_protect",
    "data_dpo",
    "hosting_contract",
    "data_transfer",
    "data_retention",
    "data_marketing",
    "data_deletion",
    "data_access",
    "data_call_recording",
    "data_penalty_declare",
    "data_penalty_consent",
    "data_penalty_marketing",
    "data_penalty_transfer",
    "data_penalty_dpo",
    "crypto",
    "breach",
    "company_creation",
)

ACTIONS: tuple[str, ...] = ("ask_question", "lookup_topic", "build_checklist", "out_of_scope")


def norm(text: str) -> str:
    # Normalize curly apostrophes first so "don't" and "don’t" behave the same.
    text = (text or "").replace("\u2019", "'").replace("\u2018", "'")
    return normalize_arabic_and_latin(text)


def has_term(norm_text: str, term: str) -> bool:
    t = norm(term)
    if not t:
        return False
    if re.search(r"[a-z0-9]", t):
        pattern = r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])"
        return re.search(pattern, norm_text) is not None
    return t in norm_text


def has_any(norm_text: str, terms: tuple[str, ...]) -> bool:
    return any(has_term(norm_text, t) for t in terms)


# ---------------------------------------------------------------------------
# Key word sets (English, French, Arabic and Darija)
# ---------------------------------------------------------------------------

_CRYPTO = (
    "crypto", "cryptocurrency", "cryptocurrencies", "crypto wallet", "crypto exchange",
    "bitcoin", "btc", "ethereum", "blockchain", "virtual asset", "virtual assets",
    "stablecoin", "nft", "defi", "web3", "crypto mining", "mining rig",
    "عملة رقمية", "عملات رقمية", "عملة مشفرة", "عملات مشفرة", "بيتكوين", "كريبتو",
    "أصول افتراضية", "الاصول الافتراضية", "تعدين", "محفظة رقمية", "منصة تبادل",
)
_ECOMMERCE = (
    "e-commerce", "ecommerce", "online shop", "online store", "webshop", "web shop",
    "online selling", "online sales", "sell online", "sells online", "selling online",
    "sell products online", "sell clothes online", "online marketplace",
    "vente en ligne", "vendre en ligne", "vends en ligne", "boutique en ligne",
    "magasin en ligne", "site marchand", "commerce en ligne", "commerce électronique",
    "متجر إلكتروني", "متجر الكتروني", "تجارة إلكترونية", "تجارة الكترونية",
    "بيع عبر الإنترنت", "بيع عبر الانترنت", "نبيع أونلاين", "نبيع اونلاين",
    "متجر أونلاين", "متجر اونلاين", "موقع بيع", "تسوق إلكتروني",
)
_SAAS = (
    "saas", "software as a service", "mobile app", "mobile application", "web app",
    "web application", "application mobile", "appli", "logiciel", "software",
    "platform", "plateforme", "application web", "application", "applications",
    "app", "apps",
    "تطبيق", "تطبيق هاتف", "منصة", "منصة رقمية", "برمجيات", "برنامج", "تطبيق ويب",
    "تطبيق موبايل", "ابليكاسيون",
)
_SERVICES = (
    "consulting", "consultancy", "freelance", "freelancer", "services", "service company",
    "agency", "agence", "conseil", "consultant", "prestataire", "coaching", "formation",
    "training", "design studio", "marketing agency",
    "خدمات", "استشارات", "استشارة", "عمل حر", "مستقل", "وكالة", "تدريب", "تكوين",
)
_OTHER_BUSINESS = (
    "business", "startup", "start-up", "company", "shop", "store", "bakery", "restaurant",
    "cafe", "boutique", "magasin", "entreprise", "société", "societe", "projet", "commerce",
    "boulangerie", "pâtisserie", "patisserie",
    "مشروع", "شركة", "محل", "متجر", "مؤسسة", "نشاط", "ستارتاب", "بيزنس", "مخبزة", "مخبز",
    "مطعم",
)

_ONLINE_NO = (
    "don't sell online", "do not sell online", "not selling online", "no online sales",
    "only in person", "physical shop only", "brick and mortar", "offline only",
    "ne vends pas en ligne", "pas de vente en ligne", "vente uniquement en magasin",
    "boutique physique", "uniquement en présentiel", "pas en ligne",
    "ما نبيعش أونلاين", "ما نبيعش اونلاين", "لا أبيع عبر الإنترنت", "لا نبيع عبر الإنترنت",
    "محل تقليدي فقط", "بيع حضوري فقط", "ماشي أونلاين",
)
_ONLINE_YES = _ECOMMERCE + (
    "sell on the internet", "order online", "online orders", "website orders",
    "commandes en ligne", "vendre sur internet", "sell online", "online",
    "أونلاين", "اونلاين", "عبر الإنترنت", "عبر الانترنت",
)

# Clear "I sell ... and deliver" statements count as online selling. Bare
# "deliver" alone is not enough: both a selling verb and a delivery signal are
# required, and explicit "no delivery" statements cancel the inference.
_SELL_VERBS = (
    "sell", "sells", "selling", "sold", "resell", "resells", "reselling",
    "sale", "sales",
    "vend", "vends", "vendons", "vendre", "vente", "ventes", "revend", "revends",
    "revendre", "revendent",
    # Arabic: avoid bare "بيع" (it is a substring of "طبيعي" / natural).
    "نبيع", "تبيع", "يبيع", "أبيع", "البيع", "بيع ", "نبيعو", "تبيعو", "يبيعو",
    "كنبيع", "كنبيعو", "رانا نبيعو",
)
_DELIVERY_TERMS = (
    "deliver", "delivers", "delivering", "delivery", "deliveries",
    "home delivery", "door to door", "ship", "ships", "shipping", "shipped",
    "livraison", "livraisons", "livrer", "livre", "livres", "livrons", "livree",
    "livrés", "à domicile", "a domicile",
    "توصيل", "التوصيل", "نوصل", "يوصل", "نوصلو", "توصيلو", "بالتوصيل",
    "للمنزل", "للدار", "حتي للدار",
)
_NO_DELIVERY = (
    "no delivery", "don't deliver", "do not deliver", "don't do delivery",
    "without delivery", "no shipping", "don't ship", "do not ship",
    "pickup only", "pick up only", "in-store pickup", "no home delivery",
    "pas de livraison", "sans livraison", "ne livre pas", "ne livrons pas",
    "ne livrer pas", "retrait en magasin", "retrait sur place",
    "ما نوصلوش", "ما نوصلو", "ما نوصليوش", "بلا توصيل", "بدون توصيل",
    "ما نديروش توصيل", "ما نديروش التوصيل", "بلا ليفريزون", "ماشي توصيل",
    "غير في المحل", "غير في الحانوت",
)

_GENERIC_DATA = (
    "personal data", "customer data", "clients data", "user data", "database",
    "customer database", "données personnelles", "données clients", "données des clients",
    "base de données clients", "base de donnees clients", "fichier clients",
    "بيانات شخصية", "معطيات شخصية", "بيانات الزبائن", "معطيات الزبائن", "قاعدة بيانات الزبائن",
    "قاعدة بيانات العملاء", "قاعدة بيانات", "بيانات العملاء",
)
_DATA_NONE = (
    "no personal data", "don't collect personal data", "do not collect personal data",
    "don't collect any personal data", "do not collect any personal data",
    "don't collect any data", "do not collect any data",
    "don't collect data", "do not collect data", "no customer data", "collect no data",
    "no data collected", "no data is collected", "no personal data collected",
    "we collect no data", "i don't collect any data", "we don't collect any data",
    "without collecting data", "no user data",
    "aucune donnée personnelle", "aucune donnee personnelle",
    "ne collecte pas de données", "ne collectons pas de données",
    "ne collecte aucune donnée", "ne collectons aucune donnée",
    "ne collecte aucune donnee", "ne collectons aucune donnee",
    "je ne collecte aucune donnée", "aucune donnée collectée",
    "aucune donnee collectee", "pas de collecte de données",
    "pas de collecte de donnees", "pas de données personnelles",
    "pas de donnees personnelles", "aucune donnée", "aucune donnee",
    "لا نجمع معطيات", "لا نجمع بيانات", "لا نجمع أي بيانات",
    "لا نجمع أي معطيات", "لا نجمع أي معطيات شخصية",
    "ما نجمعوش معطيات", "ما نجمعوش بيانات", "ما نجمعوش حتى معطيات",
    "ما نجمعوش حتى بيانات", "ما نجمعو حتى معطيات", "ما نجمعو حتى بيانات",
    "ما نجمعو حتي معطيات", "ما نجمعو حتي بيانات", "ما نجمع معطيات",
    "ما نجمع بيانات", "ما ناخذوش معطيات", "ما نجمعو والو",
    "بلا معطيات شخصية", "بدون جمع بيانات",
)
_DATA_SENSITIVE = (
    "health data", "health information", "health records", "health record",
    "health app", "health application", "healthcare data", "medical data",
    "medical information", "medical records", "medical record", "medical history",
    "medical app", "medical application", "patient data", "patient records",
    "patient record",
    "health condition", "health conditions", "medical condition",
    "medical conditions", "blood type", "blood types", "blood group",
    "blood groups", "blood pressure", "blood test", "blood tests",
    "heart rate", "heart rates", "heartbeat", "heartbeats", "pulse rate",
    "illness", "illnesses", "disease", "diseases", "symptom", "symptoms",
    "sensitive data", "sensitive personal data", "special category data",
    "biometric", "biometrics", "fingerprint", "fingerprints",
    "facial recognition", "face recognition",
    "genetic data", "genetic", "dna", "religion", "religious beliefs",
    "political opinion", "political opinions", "political beliefs",
    "political affiliation", "racial origin", "ethnic origin", "ethnicity",
    "trade union", "trade-union", "union membership",
    "données de santé", "donnees de sante", "données médicales",
    "donnees medicales", "dossier médical", "dossier medical",
    "application de santé", "application de sante", "application médicale",
    "application medicale", "app de santé", "app de sante", "app médicale",
    "app medicale", "dossiers médicaux", "dossiers medicaux",
    "groupe sanguin", "groupes sanguins", "type de sang", "rythme cardiaque",
    "fréquence cardiaque", "frequence cardiaque", "battements cardiaques",
    "pouls", "maladie", "maladies", "malade", "malades",
    "dossier des malades", "dossiers des malades", "état de santé",
    "etat de sante", "problème de santé", "probleme de sante",
    "problèmes de santé", "problemes de sante",
    "données sensibles", "donnees sensibles",
    "biométrie", "biometrie", "biométrique", "biometrique",
    "empreinte digitale", "empreintes digitales", "reconnaissance faciale",
    "données génétiques", "donnees genetiques", "génétique", "genetique",
    "adn", "religieux", "religieuse", "convictions religieuses",
    "opinions politiques", "opinion politique", "origine ethnique",
    "origine raciale", "ethnique", "racial", "appartenance syndicale",
    "syndical", "syndicale", "syndicat",
    "بيانات صحية", "معطيات صحية", "معلومات صحية", "تطبيق صحي", "تطبيق طبي",
    "تطبيقات طبية", "بيانات طبية", "معطيات طبية", "معلومات طبية", "ملف طبي",
    "ملفات طبية", "سجل طبي", "سجلات طبية", "بيانات المرضى", "معطيات المرضى",
    "ملفات المرضى", "سجلات المرضى", "دوسيات المرضى", "دوسي المرضى",
    "فصيلة الدم", "فصيلة دم", "فصيلة دموية", "فصائل الدم", "زمرة الدم",
    "زمرة دموية", "نوع الدم",
    "نبضات القلب", "نبض القلب", "معدل ضربات القلب", "ضربات القلب",
    "دقات القلب", "معدل النبض", "قياس النبض", "نبض",
    "مرض", "أمراض", "مريض", "مريضة",
    "حالات صحية", "حالة صحية", "مشاكل صحية", "مشكلة صحية",
    "أمراض مزمنة", "مرض مزمن",
    "بيانات حساسة", "معطيات حساسة",
    "بيانات شخصية حساسة",
    "بيانات بيومترية", "معطيات بيومترية", "بيومتري", "بيومترية", "بصمات",
    "بصمة", "بصمة الإصبع", "بصمة اليد", "التعرف على الوجه", "تمييز الوجه",
    "بيانات جينية", "معطيات جينية", "جينية", "الحمض النووي",
    "الديانة", "الديانات", "معتقدات دينية", "بيانات دينية", "انتماء ديني",
    "دينية",
    "آراء سياسية", "الآراء السياسية", "الرأي السياسي", "انتماء سياسي",
    "بيانات سياسية", "معطيات سياسية",
    "الأصل العرقي", "الأصل الإثني", "الأصول العرقية", "الأصول الإثنية",
    "العرقية", "الإثنية", "الانتماء العرقي", "الانتماء الإثني",
    "الانتماء النقابي", "العضوية النقابية", "النقابي", "النقابية",
)
_DATA_PAYMENT = (
    "payment details", "payment data", "payment information", "payments", "online payment",
    "online payments", "accept payments", "pay online", "paid online", "credit card",
    "card number", "bank details", "banking details", "bank account", "cib", "edahabia",
    "données de paiement", "donnees de paiement", "carte bancaire", "coordonnées bancaires",
    "paiement en ligne", "paiement", "paiements", "données bancaires",
    "بيانات الدفع", "معلومات الدفع", "بطاقة بنكية", "بطاقة", "الدفع الإلكتروني", "الدفع",
)
_DATA_ACCOUNT = (
    "customer account", "customer accounts", "user account", "user accounts", "accounts",
    "account data", "order history", "customer records", "customer profiles", "profiles",
    "compte client", "comptes clients", "compte utilisateur", "historique des commandes",
    "commandes", "inscription", "inscriptions", "inscrire",
    "حساب", "حسابات", "تسجيل", "سجل الطلبات", "طلبات الزبائن", "حساب زبون",
)
_DATA_CONTACT = (
    "phone number", "phone numbers", "email address", "email addresses", "emails",
    "telephone", "phone", "addresses", "address", "contact details", "customer names",
    "client list", "customer list", "customers phone", "customers email",
    "numéro de téléphone", "numéros de téléphone", "numero de telephone", "téléphone",
    "telephone", "adresse", "adresses", "e-mail", "email", "courriel", "coordonnées",
    "coordonnees", "رقم الهاتف", "أرقام الهواتف", "هاتف", "الهاتف", "هواتف",
    "أرقام هواتف", "أرقام هواتف الزبائن", "بريد إلكتروني", "البريد الإلكتروني",
    "بريد الزبائن", "عنوان", "العنوان", "عناوين الزبائن", "معلومات الاتصال", "أرقام الزبائن",
)

_HOSTING_ABROAD_EXPLICIT = (
    "aws", "amazon web services", "google cloud", "gcp", "firebase", "azure",
    "microsoft azure", "supabase", "heroku", "vercel", "netlify", "digitalocean", "ovh",
    "cloudflare", "foreign cloud", "cloud server", "hosted abroad", "hosting abroad",
    "foreign host", "hosted outside algeria", "cloud étranger", "cloud etranger",
    "serveur étranger", "hébergeur étranger", "hebergeur etranger", "hébergé à l'étranger",
    "heberge a l'etranger", "سيرفر خارجي", "خادم خارجي", "استضافة أجنبية",
    "استضافة خارجية", "نستضيف في الخارج", "مستضاف في الخارج", "سيرفر برا", "كلاود",
)
_HOSTING_ABROAD_PLACE = (
    "abroad", "foreign", "outside algeria", "not in algeria", "à l'étranger", "a l'etranger",
    "etranger", "الخارج", "في الخارج", "برا",
)
_HOSTING_HOST_CONTEXT = (
    "host", "hosted", "hosting", "server", "serveur", "hébergé", "heberge", "hébergement",
    "hebergement", "hébergeur", "hebergeur", "cloud", "stocker", "stockons", "stockées",
    "stockee", "store data", "stored on", "stores data", "storing data", "stockage",
    "data center", "datacenter", "تخزين", "نخزن", "نخزنو", "مخزنة", "مخزنين", "استضافة",
    "مستضاف", "نستضيف", "سيرفر", "خادم", "سحابة", "كلاود",
)
_HOSTING_SELF = (
    "own server", "my own server", "my server", "self-hosted", "self hosted",
    "serveur personnel", "mon propre serveur", "serveur maison", "auto-hébergé",
    "auto heberge", "سيرفر خاص", "خادمي الخاص", "خادم خاص", "استضافة ذاتية", "سيرفر تاعي",
)
_HOSTING_LOCAL_EXPLICIT = (
    "hosted in algeria", "hosting in algeria", "algerian host", "local host", "local hosting",
    "hébergé en algérie", "heberge en algerie", "hébergement en algérie", "hébergement local",
    "hebergement local", "hébergeur local", "hebergeur local", "استضافة محلية",
    "مستضاف محليا", "مستضاف في الجزائر", "استضافة في الجزائر", "سيرفر محلي", "خادم محلي",
    "في الجزاير",
)
_HOSTING_LOCAL_PLACE = ("in algeria", "en algérie", "en algerie", "في الجزائر", "في الجزاير", "في بلادنا")

_MARKETING_NO = (
    "no marketing", "don't send marketing", "do not send marketing", "don't send sms",
    "no newsletter", "no promotional", "no advertising", "no prospecting",
    "pas de marketing", "n'envoie pas de marketing", "pas de newsletter", "pas de publicité",
    "pas de prospection", "aucune publicité",
    "ما نبعثوش إشهار", "ما نرسلوش رسائل تسويقية", "بلا إشهار", "لا نرسل رسائل تسويقية",
    "بدون تسويق", "ما نديروش إشهار",
)
_MARKETING_YES = (
    "marketing messages", "send marketing", "sends marketing", "sending marketing",
    "marketing sms", "sms marketing", "newsletter", "newsletters", "promotional emails",
    "promotional messages", "send promotions", "sends promotions", "advertising campaigns",
    "send sms", "sends sms", "messages marketing", "envoyer des messages marketing",
    "envoie des messages marketing", "envoyons des messages marketing", "publicité",
    "campagnes publicitaires", "prospection commerciale", "sms promotionnels",
    "رسائل تسويقية", "رسائل دعائية", "نرسل رسائل تسويقية", "نرسل إشهار", "بعث إشهار",
    "إشهار", "اشهار", "نشرة إخبارية", "عروض ترويجية", "رسائل إعلانية", "تسويق",
)

_NOT_CREATED = (
    "not registered", "not yet registered", "not created yet", "not yet created",
    "haven't registered", "have not registered", "not incorporated", "idea stage",
    "just an idea", "only an idea", "idea only", "not registered yet",
    "pas encore immatriculée", "pas encore immatriculee", "pas encore immatriculé",
    "pas encore immatricule", "pas encore créée", "pas encore creee", "pas immatriculée",
    "pas immatriculee", "pas encore de société", "idée seule",
    "غير مسجلة", "غير مسجل", "لم أسجل", "لم اسجل", "ما زلت فكرة", "فكرة فقط",
    "ما زال ما تسجلتش", "مازال ما تسجلتش", "ما زلنا فكرة", "مازال فكرة",
)
_PLAN_SIGNAL = (
    "want to create", "want to launch", "want to start", "plan to create", "plan to launch",
    "plan to start", "planning to create", "planning to launch", "hope to create",
    "start a", "starting a", "create a", "creating a", "set up a", "launch a", "launching a",
    "je veux créer", "je veux creer", "je veux lancer", "je veux ouvrir", "créer une",
    "creer une", "lancer une", "ouvrir une", "monter une", "pas encore",
    "أريد تأسيس", "أريد إنشاء", "أريد اطلاق", "أريد إطلاق", "نريد تأسيس", "نريد إطلاق",
    "نحب نأسس", "نحب نفتح", "نبدأ", "نأسس", "فكرة", "مشروع", "ما زلت",
)
_EXISTING_SIGNAL = (
    "i run a company", "i own a company", "my company is", "my startup is",
    "already registered", "registered as", "existing company",
    "j'ai une société", "j ai une societe", "je gère une", "je gere une",
    "société existante", "societe existante", "déjà immatriculée", "deja immatriculee",
    "عندي شركة", "عندي مؤسسة", "شركة قائمة", "نشاطي مسجل",
)
_FORM_AUTO = ("auto-entrepreneur", "auto entrepreneur", "autoentrepreneur", "auto-entrepreneur status", "مقاول ذاتي", "مقاولة ذاتية")
_FORM_SAS = ("sas", "spas", "spasu")
_FORM_EURL_SARL = ("eurl", "sarl", "eurl/sarl")
_FORM_OTHER = ("spa company", "spa startup", "snc", "scs", "société par actions", "societe par actions")
_LABEL_INTENT = (
    "startup label", "label startup", "startup.dz", "labellisée", "labellisee",
    "labelled startup", "startup label", "وسم startup", "وسم ستارتاب", "علامة ستارتاب", "وسم",
)
_UNSURE = (
    "not sure", "unsure", "don't know", "do not know", "dunno", "no idea", "maybe",
    "probably", "i think", "i believe", "i guess", "i think so",
    "pas sûr", "pas sur", "pas certain", "pas certaine", "je ne sais pas",
    "je pense", "je crois", "probablement", "sans doute", "peut-être",
    "peut etre", "aucune idée", "aucune idee",
    "ما نعرفش", "مانعرفش", "لا أعرف", "لا اعرف", "لا أدري", "مش متأكد",
    "ماشي متأكد", "ما ني متأكد", "يمكن", "ربما", "نظن", "أعتقد", "أظن",
    "ممكن", "ماشي متأكدة", "ما نعرف",
)
_YES_WORDS = ("yes", "y", "oui", "o", "نعم", "إيه", "ايه", "اه", "أيوه", "ايوه", "بلى", "si", "correct", "exact")
_NO_WORDS = ("no", "n", "non", "nope", "لا", "ما", "ماشي", "لامن", "aucun", "aucune", "never", "jamais", "not really", "pas vraiment")


def _is_sell_delivery(norm_text: str) -> bool:
    """True when the text clearly says the user sells and delivers orders."""
    if has_any(norm_text, _NO_DELIVERY):
        return False
    return has_any(norm_text, _SELL_VERBS) and has_any(norm_text, _DELIVERY_TERMS)


def _detect_activity(norm_text: str) -> str | None:
    if has_any(norm_text, _CRYPTO):
        return "crypto"
    if has_any(norm_text, _ECOMMERCE) or _is_sell_delivery(norm_text):
        return "ecommerce"
    if has_any(norm_text, _SAAS):
        return "saas"
    if has_any(norm_text, _SERVICES):
        return "services"
    if has_any(norm_text, _OTHER_BUSINESS):
        return "other"
    return None


def _detect_sells_online(norm_text: str, activity: str | None) -> str | None:
    if has_any(norm_text, _ONLINE_NO):
        return "no"
    if activity == "ecommerce" or _is_sell_delivery(norm_text) or has_any(norm_text, _ONLINE_YES):
        return "yes"
    return None


# Negated data phrases ("no accounts", "without user accounts", "sans compte",
# "بدون حسابات", "nothing about health") must not count as data collection.
# They are stripped before positive kind detection; if a negation was found and
# nothing positive remains, the answer is "none".
_NEGATION_MARKERS = (
    "nothing related to", "nothing regarding", "nothing about", "nothing on",
    "none of", "no", "without", "never", "not", "zero",
    "pas de", "sans", "aucun", "aucune", "jamais",
    "rien sur", "rien concernant", "rien à propos de", "ne",
    "ما كاينش", "ما كاين حتى", "ما كاين", "ما عندناش", "ما عندنا",
    "ما نجمعوش", "ما نجمعو", "ما نستعملوش", "ما ناخذوش",
    "بدون", "بلا", "دون", "من غير", "بغير", "لا", "لم", "لن", "ماشي",
)
_NEGATION_FILLERS = (
    "any", "a", "an", "the", "some", "of", "to", "that", "it", "we", "i",
    "they", "you", "do", "does", "did", "don't", "doesn't", "dont", "doesnt",
    "have", "has", "having", "create", "creates", "creating", "require",
    "requires", "requiring", "collect", "collects", "collecting", "collected",
    "store", "stores", "storing", "process", "processes", "processing",
    "use", "uses", "using", "keep", "keeps", "keeping", "sell", "sells",
    "selling", "track", "tracks", "tracking", "about", "regarding", "on",
    "related", "user", "users", "customer", "customers", "client", "clients",
    "personal",
    "de", "des", "du", "la", "le", "les", "un", "une", "au", "aux",
    "collecte", "collectons", "collectent", "pas", "aucune", "aucun",
    "jamais", "stocke", "stockons", "utilise", "utilisons", "sur",
    "concernant", "a", "propos", "ne",
    "جمع", "نجمع", "نجمعو", "نستعمل", "نستعملو", "عندنا", "عندناش",
    "كاين", "كاينه", "حتى", "اي", "من", "على", "عن", "حول", "ولا", "و",
    "ما", "حاجه", "شي",
)
# Extra bare/negative-friendly targets that are too broad for positive
# detection but safe to strip when explicitly negated.
_NEGATION_EXTRA_TARGETS = (
    "health", "medical", "medicine", "condition", "conditions",
    "sante", "maladie", "maladies", "malade", "malades", "pouls",
    "groupe sanguin", "rythme cardiaque", "frequence cardiaque",
    "donnee de sante", "donnees de sante", "donnee medicale",
    "account", "accounts", "user account", "user accounts",
    "customer account", "customer accounts", "sign up", "signup",
    "registration", "registrations",
    "compte", "comptes", "compte utilisateur", "comptes utilisateurs",
    "inscription", "inscriptions",
    "phone", "phones", "phone number", "phone numbers", "email", "emails",
    "email address", "email addresses", "contact details", "address",
    "addresses", "payment", "payments", "credit card", "credit cards",
    "bank details", "paiement", "paiements", "carte bancaire", "telephone",
    "adresse", "adresses", "courriel", "courriels",
    "personal data", "user data", "customer data", "donnees personnelles",
    "donnees clients",
    "صحة", "صحي", "صحيه", "طبي", "طبيه", "مرض", "امراض", "مرضى", "مرضي",
    "حساب", "حسابات", "تسجيل", "هاتف", "هواتف", "بريد", "عنوان", "عناوين",
    "دفع", "مدفوعات", "بطاقة", "بيانات شخصيه", "معطيات شخصيه",
)


def _build_negated_data_re() -> re.Pattern[str]:
    targets = {
        norm(t)
        for t in (
            _DATA_SENSITIVE + _DATA_PAYMENT + _DATA_ACCOUNT + _DATA_CONTACT
            + _GENERIC_DATA + _NEGATION_EXTRA_TARGETS
        )
        if t and norm(t)
    }
    parts: list[str] = []
    for term in sorted(targets, key=len, reverse=True):
        if re.search(r"[\u0600-\u06FF]", term):
            # Allow the Arabic definite article before the target.
            parts.append(r"(?:ال)?" + re.escape(term))
        else:
            left = r"(?<![a-z0-9])" if term[0].isalnum() else ""
            right = r"(?![a-z0-9])" if term[-1].isalnum() else ""
            parts.append(left + re.escape(term) + right)
    target_pat = "(?:" + "|".join(parts) + ")"
    marker_pat = "(?:" + "|".join(
        re.escape(m) for m in sorted({norm(m) for m in _NEGATION_MARKERS}, key=len, reverse=True)
    ) + ")"
    filler_pat = "(?:" + "|".join(
        re.escape(f) for f in sorted({norm(f) for f in _NEGATION_FILLERS if f}, key=len, reverse=True)
    ) + ")"
    boundary_left = r"(?<![a-z0-9\u0600-\u06ff])"
    boundary_right = r"(?![a-z0-9\u0600-\u06ff])"
    coord = r"(?:\s*(?:,|/|\bor\b|\bou\b|\bnor\b|\bni\b|أو|ولا)\s*"
    coord += r"(?:(?:" + filler_pat + r")\s+){0,2}" + target_pat + r")*"
    return re.compile(
        boundary_left + marker_pat + boundary_right
        + r"(?:\s+" + filler_pat + r"){0,6}"
        + r"\s+" + target_pat + coord
    )


_NEGATED_DATA_RE = _build_negated_data_re()


def strip_negated_data(norm_text: str) -> str:
    """Remove negated data phrases from normalized text before detection."""
    if not norm_text:
        return norm_text
    return _NEGATED_DATA_RE.sub(" ", norm_text)


def _detect_data_kind(norm_text: str) -> str | None:
    if has_any(norm_text, _DATA_NONE):
        return "none"
    positive_text = strip_negated_data(norm_text)
    # Sensitive data dominates: it needs its own Art. 18/57 checklist item even
    # when the user also mentions phone numbers, accounts or payments.
    if has_any(positive_text, _DATA_SENSITIVE):
        return "sensitive"
    kinds: list[str] = []
    if has_any(positive_text, _DATA_PAYMENT):
        kinds.append("payment")
    if has_any(positive_text, _DATA_ACCOUNT):
        kinds.append("account")
    if has_any(positive_text, _DATA_CONTACT):
        kinds.append("contact")
    if len(kinds) >= 2:
        return "mixed"
    if kinds:
        return kinds[0]
    if has_any(positive_text, _GENERIC_DATA):
        return "not_sure"
    if positive_text != norm_text:
        return "none"
    return None


def _detect_hosting(norm_text: str) -> str | None:
    if has_any(norm_text, _HOSTING_ABROAD_EXPLICIT):
        return "abroad_cloud"
    hosting_context = has_any(norm_text, _HOSTING_HOST_CONTEXT)
    if hosting_context and has_any(norm_text, _HOSTING_ABROAD_PLACE):
        return "abroad_cloud"
    if has_any(norm_text, _HOSTING_SELF) and hosting_context:
        return "algeria_self"
    if has_any(norm_text, _HOSTING_LOCAL_EXPLICIT):
        return "algeria_provider"
    if hosting_context and has_any(norm_text, _HOSTING_LOCAL_PLACE):
        return "algeria_provider"
    return None


def _detect_marketing(norm_text: str) -> str | None:
    if has_any(norm_text, _MARKETING_NO):
        return "no"
    if has_any(norm_text, _MARKETING_YES):
        return "yes"
    return None


def _detect_company_form(norm_text: str) -> str | None:
    if has_any(norm_text, _NOT_CREATED):
        return "not_created"
    planned = has_any(norm_text, _PLAN_SIGNAL)
    existing = has_any(norm_text, _EXISTING_SIGNAL)
    if has_any(norm_text, _FORM_AUTO):
        return "auto_entrepreneur"
    if has_any(norm_text, _FORM_SAS):
        return "sas"
    if has_any(norm_text, _FORM_EURL_SARL):
        return "not_created" if (planned and not existing) else "eurl_sarl"
    if has_any(norm_text, _FORM_OTHER):
        return "not_created" if (planned and not existing) else "other_existing"
    if planned and not existing:
        return "not_created"
    if existing:
        return "other_existing"
    return None


def _is_unsure(norm_text: str) -> bool:
    return has_any(norm_text, _UNSURE)


def _is_yes(norm_text: str) -> bool:
    stripped = norm_text.strip(" .,!?;:")
    if stripped in _YES_WORDS:
        return True
    return has_any(norm_text, ("yes", "oui", "نعم", "إيه", "ايه", "أيوه", "بلى", "of course", "bien sûr", "bien sur"))


def _is_no(norm_text: str) -> bool:
    stripped = norm_text.strip(" .,!?;:")
    if stripped in _NO_WORDS:
        return True
    return has_any(norm_text, ("no", "non", "nope", "لا", "ماشي", "aucun", "aucune", "never", "jamais", "not really", "pas vraiment"))


def _normalize_yes_no(norm_text: str) -> str | None:
    if _is_unsure(norm_text):
        return "not_sure"
    # "not really" / "no, ..." and explicit negations must win over "yes".
    if _is_no(norm_text):
        return "no"
    if _is_yes(norm_text):
        return "yes"
    return None


def normalize_answer(fact_id: str, raw: str) -> str | None:
    """Map a button key or free-text answer to one of the fixed option keys."""
    if fact_id not in OPTION_KEYS:
        return None
    raw = (raw or "").strip()
    if not raw:
        return None
    if raw in OPTION_KEYS[fact_id]:
        return raw
    t = norm(raw)
    # A free-text answer that sounds unsure is never treated as a firm answer;
    # the check flow asks the user to confirm it instead of recording "no".
    if fact_id != "business_activity" and _is_unsure(t):
        return "not_sure"

    if fact_id == "business_activity":
        activity = _detect_activity(t)
        return activity or "other"

    if fact_id == "sells_online":
        yn = _normalize_yes_no(t)
        if yn:
            return yn
        online = _detect_sells_online(t, None)
        if online:
            return online
        return "not_sure"

    if fact_id == "collects_personal_data":
        kind = _detect_data_kind(t)
        if kind:
            return kind
        if _is_unsure(t):
            return "not_sure"
        if _is_no(t):
            return "none"
        if _is_yes(t):
            # "Yes" without saying which kind: conservative, not "no".
            return "not_sure"
        return "not_sure"

    if fact_id == "data_hosting":
        hosting = _detect_hosting(t)
        if hosting:
            return hosting
        if _is_unsure(t):
            return "not_sure"
        # Extra answer-only synonyms.
        if has_any(t, ("cloud", "google", "microsoft", "online service", "saas host", "outside algeria", "not in algeria", "abroad", "foreign", "étranger", "etranger", "الخارج", "سحابة")):
            return "abroad_cloud"
        if has_any(t, ("algeria", "algérie", "algerie", "local", "dz", "الجزائر", "الجزاير")):
            return "algeria_provider"
        return "not_sure"

    if fact_id == "sends_marketing":
        yn = _normalize_yes_no(t)
        if yn:
            return yn
        marketing = _detect_marketing(t)
        return marketing or "not_sure"

    if fact_id == "company_form":
        form = _detect_company_form(t)
        if form:
            return form
        if _is_unsure(t):
            return "not_sure"
        if _is_no(t):
            return "not_created"
        return "not_sure"

    return None


_CLAUSE_SPLIT_RE = re.compile(
    r"[.;,!?:\n\r]+"
    r"|\b(?:and|but|however|also|et|mais|cependant|puis)\b"
    r"|لكن|ولكن|بصح|ولاكن"
)


def _clear_text(norm_text: str) -> str:
    """Drop clauses that sound unsure; keep clear clauses for fact extraction."""
    clauses = [c.strip() for c in _CLAUSE_SPLIT_RE.split(norm_text) if c and c.strip()]
    clear = [c for c in clauses if not _is_unsure(c)]
    return " . ".join(clear)


def extract_facts(description: str) -> dict[str, Any]:
    """Extract only clear facts from the first description; leave the rest unknown.

    Clauses marked as guesses ("probably", "I think", "peut-être", "نظن"...) are
    ignored, so uncertain statements are asked about later instead of being
    silently recorded as facts.
    """
    t = norm(description)
    facts: dict[str, str | None] = {fid: None for fid in FACT_ORDER}
    if not t.strip():
        return {"facts": facts, "label_intent": False}
    t = _clear_text(t)
    if not t.strip():
        return {"facts": facts, "label_intent": False}

    label_intent = has_any(t, _LABEL_INTENT)
    activity = _detect_activity(t)
    if activity:
        facts["business_activity"] = activity

    if activity == "crypto":
        # The crypto ban is the whole checklist; do not guess the other facts.
        return {"facts": facts, "label_intent": label_intent or activity == "crypto"}

    sells = _detect_sells_online(t, activity)
    if sells:
        facts["sells_online"] = sells

    data = _detect_data_kind(t)
    if data:
        facts["collects_personal_data"] = data

    hosting = _detect_hosting(t)
    if hosting:
        facts["data_hosting"] = hosting

    marketing = _detect_marketing(t)
    if marketing:
        facts["sends_marketing"] = marketing

    form = _detect_company_form(t)
    if form:
        facts["company_form"] = form
    if form == "sas":
        label_intent = True

    return {"facts": facts, "label_intent": label_intent}


# ---------------------------------------------------------------------------
# Strict JSON action parsing / validation
# ---------------------------------------------------------------------------


class ActionError(ValueError):
    """The model reply was not a valid fixed-list action."""


def parse_action(raw: Any) -> dict[str, str]:
    """Validate one strict-JSON action chosen by the model.

    Allowed shapes (and nothing else):
      {"action": "ask_question", "fact_id": "<fixed fact>"}
      {"action": "lookup_topic", "topic_id": "<fixed topic>"}
      {"action": "build_checklist"}
      {"action": "out_of_scope", "reason": "<optional text>"}
    """
    if not isinstance(raw, str):
        raise ActionError("empty reply")
    text = raw.strip()
    if not text:
        raise ActionError("empty reply")
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text).strip()
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        raise ActionError("reply is not valid JSON") from exc
    if not isinstance(data, dict):
        raise ActionError("reply is not a JSON object")
    action = data.get("action")
    if not isinstance(action, str) or action not in ACTIONS:
        raise ActionError("unknown action")
    if action == "ask_question":
        fact_id = data.get("fact_id")
        if not isinstance(fact_id, str) or fact_id not in FACTS:
            raise ActionError("invalid fact_id")
        return {"action": action, "fact_id": fact_id}
    if action == "lookup_topic":
        topic_id = data.get("topic_id")
        if not isinstance(topic_id, str) or topic_id not in LOOKUP_TOPICS:
            raise ActionError("invalid topic_id")
        return {"action": action, "topic_id": topic_id}
    if action == "out_of_scope":
        reason = data.get("reason", "")
        return {"action": action, "reason": reason.strip()[:300] if isinstance(reason, str) else ""}
    return {"action": action}
