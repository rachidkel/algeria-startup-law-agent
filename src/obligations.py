"""Plain-language duties and consequences per Algerian law for the short answer format.

Penalty wording is deliberately cautious: exact amounts/terms must be verified in the
official JORADP text. Where the curated knowledge base only reports "potential
imprisonment", we say exactly that and never invent a duration.
"""

from __future__ import annotations

from dataclasses import dataclass

from .article_store import LegalArticle
from .query_planner import QueryPlan

# Language keys used by the agent: en, fr, ar, ary-dz.
Lang = str


@dataclass(frozen=True)
class Duty:
    """One law's practical obligation + the consequence of ignoring it."""

    law_code: str
    must: dict[str, str]
    if_not: dict[str, str]

    def text(self, lang: Lang) -> tuple[str, str]:
        key = lang if lang in self.must else ("ar" if lang == "ary-dz" else "en")
        return self.must[key], self.if_not[key]


DUTIES: dict[str, Duty] = {
    "18-07": Duty(
        law_code="18-07",
        must={
            "en": (
                "Get explicit consent (Art. 7), declare the processing to the ANPDP on "
                "espace-rt.anpdp.dz, secure the data, and get prior ANPDP authorization "
                "before any transfer abroad or sensitive/high-risk processing."
            ),
            "fr": (
                "Recueillir le consentement explicite (Art. 7), déclarer le traitement à l'ANPDP "
                "sur espace-rt.anpdp.dz, sécuriser les données et obtenir une autorisation "
                "préalable avant tout transfert à l'étranger ou traitement sensible."
            ),
            "ar": (
                "احصل على موافقة صريحة (المادة 7)، صرّح بالمعالجة لدى ANPDP عبر "
                "espace-rt.anpdp.dz، أمّن المعطيات، واحصل على ترخيص مسبق قبل أي نقل "
                "للمعطيات إلى الخارج أو معالجة حساسة."
            ),
        },
        if_not={
            "en": (
                "Administrative sanctions, heavy fines, and criminal penalties that may include "
                "imprisonment under Art. 67 (exact term: verify Law 18-07 as amended by Law 25-11)."
            ),
            "fr": (
                "Sanctions administratives, amendes lourdes et sanctions pénales pouvant aller "
                "jusqu'à l'emprisonnement (Art. 67 ; vérifier le texte exact de la loi 18-07 "
                "modifiée par la loi 25-11)."
            ),
            "ar": (
                "عقوبات إدارية وغرامات ثقيلة وعقوبات جزائية قد تصل إلى الحبس بموجب المادة 67 "
                "(راجع النص المعدل بالقانون 25-11)."
            ),
        },
    ),
    "25-11": Duty(
        law_code="25-11",
        must={
            "en": (
                "Designate/notify a DPO where required, keep processing records, run DPIAs for "
                "high-risk processing, and report any breach to the ANPDP within 5 days (Art. 45 bis 8)."
            ),
            "fr": (
                "Désigner/déclarer un DPO si requis, tenir les registres de traitement, réaliser "
                "les AIPD pour les traitements à risque et notifier toute violation à l'ANPDP "
                "sous 5 jours (Art. 45 bis 8)."
            ),
            "ar": (
                "عيّن/صرّح بمندوب حماية المعطيات عند الاقتضاء، احتفظ بسجلات المعالجة، أجرِ "
                "تقييم الأثر للمعالجة عالية المخاطر، وأبلغ ANPDP بأي خرق خلال 5 أيام "
                "(المادة 45 مكرر 8)."
            ),
        },
        if_not={
            "en": (
                "ANPDP sanctions and criminal penalties for late/absent breach notification or "
                "missing DPO/records (verify the exact sanction in Law 25-11)."
            ),
            "fr": (
                "Sanctions ANPDP et sanctions pénales en cas de notification tardive/absente "
                "d'une violation ou d'absence de DPO/registres (vérifier la loi 25-11)."
            ),
            "ar": (
                "عقوبات ANPDP وعقوبات جزائية عند التأخر أو الامتناع عن تبليغ الخرق أو غياب "
                "المندوب/السجلات (راجع القانون 25-11)."
            ),
        },
    ),
    "18-05": Duty(
        law_code="18-05",
        must={
            "en": (
                "Register with the CNRC, host the site physically in Algeria, use a .com.dz/.dz "
                "domain, and file the domain with the CNRC before selling online (Art. 8-9)."
            ),
            "fr": (
                "S'immatriculer au CNRC, héberger le site physiquement en Algérie, utiliser un "
                "domaine .com.dz/.dz et déposer le domaine au CNRC avant toute vente en ligne "
                "(Art. 8-9)."
            ),
            "ar": (
                "سجّل في CNRC، استضف الموقع فعلياً داخل الجزائر، استعمل نطاق .com.dz/.dz، "
                "وأودع النطاق لدى CNRC قبل البيع عبر الإنترنت (المادتان 8-9)."
            ),
        },
        if_not={
            "en": (
                "Fines of 500,000–2,000,000 DZD, court-ordered site shutdown, removal from the "
                "commercial register, and domain suspension (Art. 38 and 42)."
            ),
            "fr": (
                "Amendes de 500 000 à 2 000 000 DZD, fermeture du site ordonnée par le juge, "
                "radiation du registre de commerce et suspension du domaine (Art. 38 et 42)."
            ),
            "ar": (
                "غرامات من 500,000 إلى 2,000,000 دج، غلق الموقع قضائياً، الشطب من السجل "
                "التجاري، وتعليق النطاق (المادتان 38 و42)."
            ),
        },
    ),
    "20-254": Duty(
        law_code="20-254",
        must={
            "en": (
                "Apply online on startup.dz with the full dossier (CNRC extract, NIF, NIS, "
                "bylaws, business plan, CNAS/CASNOS proof) and meet the Art. 11 criteria."
            ),
            "fr": (
                "Déposer en ligne sur startup.dz le dossier complet (extrait CNRC, NIF, NIS, "
                "statuts, business plan, preuves CNAS/CASNOS) et remplir les critères de l'Art. 11."
            ),
            "ar": (
                "قدّم طلباً إلكترونياً على startup.dz بملف كامل (مستخرج CNRC، NIF، NIS، "
                "القانون الأساسي، خطة العمل، إثبات CNAS/CASNOS) واستوفِ شروط المادة 11."
            ),
        },
        if_not={
            "en": (
                "Label refused or withdrawn, loss of tax/customs benefits and SAS eligibility; "
                "fake documents can trigger fraud prosecution (verify the exact sanction)."
            ),
            "fr": (
                "Label refusé ou retiré, perte des avantages fiscaux/douaniers et de l'éligibilité "
                "SAS ; les faux documents peuvent entraîner des poursuites pour fraude."
            ),
            "ar": (
                "رفض أو سحب العلامة، فقدان الإعفاءات الجبائية/الجمركية وأهلية SAS؛ "
                "الوثائق المزورة قد تؤدي إلى متابعة جزائية بتهمة الغش."
            ),
        },
    ),
    "25-311": Duty(
        law_code="25-311",
        must={
            "en": (
                "Meet the Scale-up criteria (≥20% turnover growth over 3 years, ≥3% R&D) and "
                "submit the proof via startup.dz; keep the Startup label rules too."
            ),
            "fr": (
                "Remplir les critères Scale-up (≥20 % de croissance sur 3 ans, ≥3 % de R&D) et "
                "fournir les preuves via startup.dz ; respecter aussi les règles du label Start-up."
            ),
            "ar": (
                "استوفِ شروط Scale-up (نمو رقم الأعمال ≥20% خلال 3 سنوات، استثمار R&D ≥3%) "
                "وقدّم الإثبات عبر startup.dz مع احترام قواعد علامة Startup."
            ),
        },
        if_not={
            "en": (
                "Scale-up label refused/withdrawn and loss of the related advantages; "
                "false growth or R&D proof can trigger fraud prosecution."
            ),
            "fr": (
                "Label Scale-up refusé/retiré et perte des avantages liés ; toute preuve fausse "
                "de croissance ou de R&D peut entraîner des poursuites pour fraude."
            ),
            "ar": (
                "رفض/سحب علامة Scale-up وفقدان المزايا المرتبطة بها؛ الإثباتات الكاذبة "
                "للنمو أو R&D قد تؤدي إلى متابعة جزائية."
            ),
        },
    ),
    "22-09": Duty(
        law_code="22-09",
        must={
            "en": (
                "Hold the Startup label first, then adopt SAS/SPAS/SPASU with notarized bylaws "
                "and a freely set share capital."
            ),
            "fr": (
                "Obtenir d'abord le label Start-up, puis adopter la SAS/SPAS/SPASU avec des "
                "statuts notariés et un capital librement fixé."
            ),
            "ar": (
                "احصل أولاً على علامة Startup ثم اعتمد SAS/SPAS/SPASU بقانون أساسي موثق "
                "ورأس مال يحدد بحرية."
            ),
        },
        if_not={
            "en": (
                "The SAS form is refused/void without the Startup label; confirm the exact "
                "consequence with the CNRC and your notary."
            ),
            "fr": (
                "La forme SAS est refusée/nulle sans le label Start-up ; confirmer la conséquence "
                "exacte auprès du CNRC et du notaire."
            ),
            "ar": (
                "شكل SAS مرفوض/باطل دون علامة Startup؛ تحقق من الأثر الدقيق لدى CNRC والموثق."
            ),
        },
    ),
    "22-18": Duty(
        law_code="22-18",
        must={
            "en": (
                "Register the investment with AAPI, respect strategic-sector limits (51% Algerian "
                "ownership), and keep proof of capital import for transfer rights."
            ),
            "fr": (
                "Enregistrer l'investissement auprès de l'AAPI, respecter les limites des secteurs "
                "stratégiques (51 % algérien) et conserver la preuve d'importation du capital."
            ),
            "ar": (
                "سجّل الاستثمار لدى AAPI، احترم حدود القطاعات الاستراتيجية (51% جزائري)، "
                "واحتفظ بإثبات إدخال رأس المال لضمان حقوق التحويل."
            ),
        },
        if_not={
            "en": (
                "Loss of investment incentives and blocked capital/profit transfer; non-compliant "
                "ownership in strategic sectors is refused or must be regularized."
            ),
            "fr": (
                "Perte des avantages à l'investissement et blocage du transfert du capital/profits ; "
                "une détention non conforme dans un secteur stratégique est refusée ou à régulariser."
            ),
            "ar": (
                "فقدان مزايا الاستثمار وحجب تحويل رأس المال/الأرباح؛ الملكية غير المطابقة "
                "في القطاعات الاستراتيجية تُرفض أو يجب تسويتها."
            ),
        },
    ),
    "22-23": Duty(
        law_code="22-23",
        must={
            "en": (
                "Register free on anae.dz, stay under 5,000,000 DZD/year, pay the 0.5% IFU, and "
                "switch to a company if you exceed the cap for 3 consecutive years."
            ),
            "fr": (
                "S'inscrire gratuitement sur anae.dz, rester sous 5 000 000 DZD/an, payer l'IFU "
                "de 0,5 % et passer en société si le plafond est dépassé 3 années de suite."
            ),
            "ar": (
                "سجّل مجاناً على anae.dz، ابقَ تحت 5,000,000 دج سنوياً، ادفع IFU بنسبة 0.5%، "
                "وانتقل إلى شركة إذا تجاوزت السقف 3 سنوات متتالية."
            ),
        },
        if_not={
            "en": (
                "Loss of auto-entrepreneur status/card plus DGI tax penalties and late-payment "
                "surcharges; serious fraud can be prosecuted."
            ),
            "fr": (
                "Perte du statut/carte d'auto-entrepreneur, pénalités fiscales DGI et majorations "
                "de retard ; la fraude grave peut être poursuivie."
            ),
            "ar": (
                "فقدان صفة/بطاقة المقاول الذاتي مع عقوبات جبائية من DGI وغرامات التأخير؛ "
                "الغش الجسيم قد يُتابع جزائياً."
            ),
        },
    ),
    "15-20": Duty(
        law_code="15-20",
        must={
            "en": (
                "Notarize the bylaws, deposit the freely set capital in a bank, register with the "
                "CNRC, then obtain the NIF and CASNOS/CNAS registration."
            ),
            "fr": (
                "Notarier les statuts, déposer le capital librement fixé en banque, s'immatriculer "
                "au CNRC, puis obtenir le NIF et l'affiliation CASNOS/CNAS."
            ),
            "ar": (
                "وثّق القانون الأساسي، أودع رأس المال المحدد بحرية في البنك، سجّل في CNRC، "
                "ثم احصل على NIF والتسجيل في CASNOS/CNAS."
            ),
        },
        if_not={
            "en": (
                "The company cannot legally operate without RC/NIF; CNRC/DGI sanctions apply and "
                "the manager may face personal liability."
            ),
            "fr": (
                "La société ne peut pas exercer légalement sans RC/NIF ; sanctions CNRC/DGI et "
                "responsabilité personnelle possible du gérant."
            ),
            "ar": (
                "لا يمكن للشركة العمل قانوناً دون RC/NIF؛ عقوبات CNRC/DGI مع احتمال "
                "مسؤولية شخصية للمسير."
            ),
        },
    ),
}

# Priority order when several laws apply: data + e-commerce are the most common startup risks.
_PRIORITY = ("18-07", "18-05", "20-254", "22-09", "22-18", "22-23", "15-20", "25-311", "25-11")


def select_duties(
    plan: QueryPlan,
    matched_articles: list[LegalArticle],
    limit: int = 1,
) -> list[Duty]:
    """Pick the most relevant duties for a question (max `limit` laws).

    Domain/keyword routing is preferred over raw FTS article hits, because the FTS
    layer often returns loosely related laws that would add noise to the short answer.
    """
    query = (plan.original_query or "").lower()
    domains = set(plan.all_domains)
    codes: list[str] = []

    def add(code: str) -> None:
        if code in DUTIES and code not in codes:
            codes.append(code)

    if "data_protection" in domains or any(
        k in query for k in ("anpdp", "aws", "cloud", "database", "personal data", "donnees", "معطيات", "بيانات", "dpo", "breach")
    ):
        add("18-07")
    if "ecommerce_digital" in domains or any(
        k in query for k in ("ecommerce", "e-commerce", "18-05", ".dz", "online sale", "local hosting", "hosting", "تجاره", "موقع")
    ):
        add("18-05")
    if "startup_labels" in domains or any(k in query for k in ("label", "scale-up", "startup.dz", "وسم", "ستارتاب", "علامه")):
        add("20-254")
    if any(k in query for k in ("sas", "22-09", "spas")):
        add("22-09")
    if any(k in query for k in ("foreign", "etranger", "اجنبي", "100%", "51/49", "aapi")):
        add("22-18")
    if any(k in query for k in ("auto-entrepreneur", "auto entrepreneur", "22-23", "freelance", "anae", "مقاول ذاتي")):
        add("22-23")
    if "company_creation" in domains or any(
        k in query for k in ("sarl", "eurl", "spa", "societe", "company", "incorporate", "cnrc", "شركه", "تاسيس")
    ):
        add("15-20")
    if any(k in query for k in ("25-11", "dpo", "data breach", "45 bis")):
        add("25-11")

    if not codes:
        for art in matched_articles:
            add(art.law_code)

    codes.sort(key=lambda c: _PRIORITY.index(c) if c in _PRIORITY else len(_PRIORITY))
    return [DUTIES[c] for c in codes[:limit]]


def duties_for_laws(law_codes: list[str], lang: Lang) -> tuple[str, str]:
    """Combine selected duties into one 'must do' and one 'if you don't' sentence."""
    musts: list[str] = []
    consequences: list[str] = []
    for code in law_codes:
        duty = DUTIES.get(code)
        if not duty:
            continue
        must, if_not = duty.text(lang)
        if must not in musts:
            musts.append(must)
        if if_not not in consequences:
            consequences.append(if_not)
    return " ".join(musts[:2]), " ".join(consequences[:2])
