"""Plain-language duties and consequences per Algerian law for the short answer format.

Penalty amounts and terms below follow the official JORADP wording of Law 18-07
(Arts. 55, 56, 65, 66, 67) and Law 18-05 (Arts. 38–42), which were compared with
the official texts. Law 25-11 contains no separate penalty provisions of its own.
Art. 43 is kept scoped to its actual addressees: service providers on public
electronic communications networks open to the public.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from .arabic_nlp import normalize_arabic_and_latin
from .article_store import LegalArticle
from .query_planner import QueryPlan, is_breach_query
from .startup_extract import strip_negated_data

# Language keys used by the agent: en, fr, ar, ary-dz.
Lang = str


@dataclass(frozen=True)
class Duty:
    """One law's practical obligation + the consequence of ignoring it."""

    law_code: str
    must: dict[str, str]
    if_not: dict[str, str]
    direct: dict[str, str] = field(default_factory=dict)
    refs: dict[str, str] = field(default_factory=dict)
    topic: str = ""
    articles: tuple[tuple[str, str], ...] = ()
    portals: tuple[str, ...] = ()
    # Optional checklist-only overrides. The ``must``/``if_not``/``refs``/
    # ``articles`` fields stay untouched for Q&A answers and evaluations; the
    # "Check my startup" checklist can use shorter, de-duplicated wording.
    check_must: dict[str, str] = field(default_factory=dict)
    check_if_not: dict[str, str] = field(default_factory=dict)
    check_refs: dict[str, str] = field(default_factory=dict)
    check_articles: tuple[tuple[str, str], ...] = ()

    @staticmethod
    def _key(mapping: dict[str, str], lang: Lang) -> str:
        if lang in mapping:
            return lang
        return "ar" if lang == "ary-dz" and "ar" in mapping else "en"

    def text(self, lang: Lang) -> tuple[str, str]:
        key = self._key(self.must, lang)
        return self.must[key], self.if_not[self._key(self.if_not, lang)]

    def direct_text(self, lang: Lang) -> str:
        if not self.direct:
            return ""
        return self.direct[self._key(self.direct, lang)]

    def refs_text(self, lang: Lang) -> str:
        if not self.refs:
            return ""
        return self.refs[self._key(self.refs, lang)]

    def checklist_text(self, lang: Lang) -> tuple[str, str]:
        must = self.check_must or self.must
        if_not = self.check_if_not or self.if_not
        return must[self._key(must, lang)], if_not[self._key(if_not, lang)]

    def checklist_refs_text(self, lang: Lang) -> str:
        refs = self.check_refs or self.refs
        if not refs:
            return ""
        return refs[self._key(refs, lang)]

    def checklist_articles(self) -> tuple[tuple[str, str], ...]:
        return self.check_articles or self.articles


DUTIES: dict[str, Duty] = {
    "18-07": Duty(
        law_code="18-07",
        must={
            "en": (
                "The controller must designate a data protection officer (DPO) and send their contact "
                "details to the ANPDP (Art. 41 bis), keep a processing register (Art. 41 bis 2) and "
                "an automated operations log (Art. 41 bis 3), get explicit consent (Art. 7), declare "
                "the processing to the ANPDP on espace-rt.anpdp.dz before starting (Arts. 12–13), "
                "apply appropriate security measures (Art. 38), and get prior ANPDP authorization "
                "before any transfer abroad (Arts. 44–45); the Art. 43 breach notice applies to "
                "service providers on public electronic communications networks open to the public "
                "(Law 25-11 did not widen it)."
            ),
            "fr": (
                "Le responsable du traitement doit désigner un délégué à la protection des données "
                "(DPO) et communiquer ses coordonnées à l'ANPDP (Art. 41 bis), tenir un registre des "
                "activités de traitement (Art. 41 bis 2) et un carnet automatisé des opérations de "
                "traitement (Art. 41 bis 3), recueillir le consentement explicite (Art. 7), déclarer "
                "le traitement à l'ANPDP sur espace-rt.anpdp.dz avant de commencer (Art. 12-13), "
                "appliquer des mesures de sécurité appropriées (Art. 38) et obtenir l'autorisation "
                "préalable de l'ANPDP avant tout transfert à l'étranger (Art. 44-45) ; la "
                "notification de violation de l'Art. 43 vise les fournisseurs de services sur les "
                "réseaux de communications électroniques ouverts au public (la loi 25-11 ne l'a pas "
                "élargie)."
            ),
            "ar": (
                "يجب على المسؤول عن المعالجة تعيين مندوب لحماية المعطيات وإبلاغ ANPDP بمعلومات "
                "الاتصال به (المادة 41 مكرر)، ومسك سجل أنشطة المعالجة (المادة 41 مكرر 2) وسجل آلي "
                "لعمليات المعالجة (المادة 41 مكرر 3)، والحصول على موافقة صريحة (المادة 7)، "
                "والتصريح بالمعالجة لدى ANPDP عبر espace-rt.anpdp.dz قبل البدء (المادتان 12-13)، "
                "واتخاذ تدابير أمنية ملائمة (المادة 38)، والحصول على ترخيص مسبق من ANPDP قبل أي "
                "نقل إلى الخارج (المادتان 44-45)؛ أما الإخطار بالخرق وفق المادة 43 فيخص مقدمي "
                "الخدمات على شبكات الاتصالات الإلكترونية المفتوحة للجمهور (ولم يوسّع القانون "
                "25-11 نطاقه)."
            ),
        },
        if_not={
            "en": (
                "Fines of 200,000–500,000 DZD for security or retention breaches (Art. 65); "
                "1–3 years and 100,000–300,000 DZD for a service provider that fails to notify a "
                "breach under Art. 43 (Art. 66); "
                "1–3 years and 100,000–300,000 DZD for processing without consent (Art. 55); "
                "2–5 years and 200,000–500,000 DZD without declaration/authorization (Art. 56); "
                "1–5 years and 500,000–1,000,000 DZD for unlawful transfer abroad (Art. 67). "
                "Law 25-11 states no specific penalty for failing to designate a DPO or keep the "
                "processing register or automated operations log."
            ),
            "fr": (
                "Amende de 200 000 à 500 000 DZD pour manquement aux obligations de sécurité ou "
                "de conservation (Art. 65) ; 1 à 3 ans et 100 000 à 300 000 DZD pour le fournisseur "
                "de services qui omet de notifier une violation au titre de l'Art. 43 (Art. 66) ; "
                "1 à 3 ans et 100 000 à 300 000 DZD pour traitement sans consentement (Art. 55) ; "
                "2 à 5 ans et 200 000 à 500 000 DZD sans déclaration ou autorisation (Art. 56) ; "
                "1 à 5 ans et 500 000 à 1 000 000 DZD pour transfert illicite à l'étranger (Art. 67). "
                "La loi 25-11 ne prévoit aucune peine spécifique en cas de défaut de désignation "
                "d'un DPO ou de tenue du registre de traitement ou du carnet automatisé des opérations."
            ),
            "ar": (
                "غرامة من 200,000 إلى 500,000 دج عن الإخلال بواجبات الأمن أو الحفظ (المادة 65)؛ "
                "الحبس من 1 إلى 3 سنوات وغرامة من 100,000 إلى 300,000 دج عن عدم إخطار مقدم الخدمات "
                "بالخرق وفق المادة 43 (المادة 66)؛ الحبس من 1 إلى 3 سنوات وغرامة من 100,000 إلى "
                "300,000 دج عن المعالجة دون موافقة (المادة 55)؛ الحبس من 2 إلى 5 سنوات وغرامة من "
                "200,000 إلى 500,000 دج دون تصريح أو ترخيص (المادة 56)؛ والحبس من 1 إلى 5 سنوات "
                "وغرامة من 500,000 إلى 1,000,000 دج عن النقل غير القانوني إلى الخارج (المادة 67). "
                "ولا ينص القانون 25-11 على عقوبة محددة عند عدم تعيين مندوب حماية المعطيات أو عدم "
                "مسك سجل المعالجة أو السجل الآلي لعمليات المعالجة."
            ),
        },
    ),
    "25-11": Duty(
        law_code="25-11",
        must={
            "en": (
                "The controller must designate a data protection officer (DPO) and send their contact "
                "details to the ANPDP (Art. 41 bis), keep a processing register (Art. 41 bis 2) and "
                "an automated operations log (Art. 41 bis 3); the 5-day breach deadline (Art. 45 bis 8) "
                "and DPIA apply only to Title V bis law-enforcement processing, while Art. 43 "
                "(immediate breach notice, addressed to service providers on public electronic "
                "communications networks open to the public; not widened by Law 25-11) remains "
                "unchanged."
            ),
            "fr": (
                "Le responsable du traitement doit désigner un délégué à la protection des données "
                "(DPO) et communiquer ses coordonnées à l'ANPDP (Art. 41 bis), tenir un registre des "
                "activités de traitement (Art. 41 bis 2) et un carnet automatisé des opérations de "
                "traitement (Art. 41 bis 3) ; le délai de notification de 5 jours (Art. 45 bis 8) et "
                "l'AIPD ne s'appliquent qu'aux traitements du Titre V bis réservés aux autorités "
                "répressives, tandis que l'Art. 43 (notification immédiate, adressée aux "
                "fournisseurs de services sur les réseaux de communications électroniques ouverts au "
                "public, non élargi par la loi 25-11) reste inchangé."
            ),
            "ar": (
                "يجب على المسؤول عن المعالجة تعيين مندوب لحماية المعطيات وإبلاغ ANPDP بمعلومات "
                "الاتصال به (المادة 41 مكرر)، ومسك سجل أنشطة المعالجة (المادة 41 مكرر 2) وسجل آلي "
                "لعمليات المعالجة (المادة 41 مكرر 3)؛ أما أجل الإخطار بالخرق خلال 5 أيام (المادة "
                "45 مكرر 8) وتقييم الأثر فيقتصران على معالجة العنوان الخامس مكرر الخاصة بالجهات "
                "المكلفة بإنفاذ القانون، بينما تبقى المادة 43 (الإخطار الفوري، الموجه لمقدمي "
                "الخدمات على شبكات الاتصالات الإلكترونية المفتوحة للجمهور، والذي لم يوسّعه "
                "القانون 25-11) دون تغيير."
            ),
        },
        if_not={
            "en": (
                "Law 25-11 creates no separate penalty of its own and states no specific penalty for "
                "failing to designate a DPO or keep the processing register or automated operations "
                "log; existing Law 18-07 penalties remain (e.g., failure to notify a breach under "
                "Art. 43: Art. 66 — 1–3 years and 100,000–300,000 DZD or either of those penalties)."
            ),
            "fr": (
                "La loi 25-11 ne prévoit pas de peine propre et ne prévoit aucune peine spécifique "
                "en cas de défaut de désignation d'un DPO ou de tenue du registre de traitement ou "
                "du carnet automatisé des opérations ; les peines existantes de la loi 18-07 "
                "demeurent (ex. défaut de notification d'une violation au titre de l'Art. 43 : "
                "Art. 66 — 1 à 3 ans et 100 000 à 300 000 DZD ou l'une de ces peines)."
            ),
            "ar": (
                "القانون 25-11 لا ينص على عقوبة جزائية مستقلة ولا على عقوبة محددة عند عدم تعيين "
                "مندوب حماية المعطيات أو عدم مسك سجل المعالجة أو السجل الآلي لعمليات المعالجة؛ "
                "وتبقى عقوبات القانون 18-07 قائمة (مثل عدم الإخطار بالخرق وفق المادة 43: المادة "
                "66 — الحبس من 1 إلى 3 سنوات وغرامة من 100,000 إلى 300,000 دج أو إحدى هاتين "
                "العقوبتين)."
            ),
        },
    ),
    "18-05": Duty(
        law_code="18-05",
        must={
            "en": (
                "Register in the commercial or crafts register (CNRC), host the website/page in "
                "Algeria with a .com.dz domain, include tools to authenticate your identity, "
                "deposit the domain with the CNRC (Arts. 8–9), and publish the mandatory offer "
                "disclosures and e-contract steps (Arts. 10–12)."
            ),
            "fr": (
                "S'immatriculer au registre du commerce ou de l'artisanat (CNRC), héberger le "
                "site/la page en Algérie avec un domaine .com.dz, afficher des outils permettant "
                "de vérifier votre identité, déposer le domaine auprès du CNRC (Art. 8-9) et "
                "publier les mentions obligatoires de l'offre et les étapes du contrat "
                "électronique (Art. 10-12)."
            ),
            "ar": (
                "سجّل في السجل التجاري أو سجل الحرف (CNRC)، استضف الموقع أو الصفحة فعلياً في "
                "الجزائر بنطاق .com.dz، ضع أدوات تسمح بالتحقق من هويتك، أودع النطاق لدى CNRC "
                "(المادتان 8-9)، وانشر البيانات الإجبارية للعرض ومراحل العقد الإلكتروني "
                "(المواد 10-12)."
            ),
        },
        if_not={
            "en": (
                "Unregistered e-commerce leads to systematic suspension of the domain name by "
                "the domain authority on the Ministry of Commerce's decision until regularised "
                "(Art. 42); violating Art. 5 on prohibited sensitive products carries a "
                "500,000–2,000,000 DZD fine, possible court-ordered site shutdown and "
                "commercial-register deregistration (Art. 38); violating Arts. 11–12 carries a "
                "50,000–500,000 DZD fine and possible suspension of e-payment access for up to "
                "6 months (Art. 39)."
            ),
            "fr": (
                "Le commerce électronique non immatriculé entraîne la suspension systématique du "
                "nom de domaine par l'autorité des domaines, sur décision du ministère du Commerce, "
                "jusqu'à régularisation (Art. 42) ; la violation de l'Art. 5 (produits sensibles "
                "interdits) est punie de 500 000 à 2 000 000 DZD, avec fermeture possible du site "
                "et radiation du registre du commerce (Art. 38) ; la violation des Art. 11-12 est "
                "punie de 50 000 à 500 000 DZD, avec suspension possible de l'accès au paiement "
                "électronique pour 6 mois au plus (Art. 39)."
            ),
            "ar": (
                "المتجر الإلكتروني غير المسجل يؤدي إلى تعليق تسجيل النطاق بشكل منهجي بقرار من "
                "وزارة التجارة إلى غاية تسوية الوضعية (المادة 42)؛ ومخالفة المادة 5 بشأن المواد "
                "الحساسة الممنوعة تُعاقب بغرامة من 500,000 إلى 2,000,000 دج مع احتمال الغلق "
                "القضائي للموقع والشطب من السجل التجاري (المادة 38)؛ ومخالفة المادتين 11 و12 "
                "تُعاقب بغرامة من 50,000 إلى 500,000 دج مع احتمال تعليق الولوج إلى الدفع "
                "الإلكتروني لمدة لا تتجاوز 6 أشهر (المادة 39)."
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
                "Register free on anae.dz (not CNRC), get the 5-year Auto-Entrepreneur card, stay "
                "under 5,000,000 DZD/year, pay the 0.5% IFU, and switch to a company if you exceed "
                "the cap for 3 consecutive years."
            ),
            "fr": (
                "S'inscrire gratuitement sur anae.dz (pas au CNRC), obtenir la carte "
                "d'Auto-Entrepreneur valable 5 ans, rester sous 5 000 000 DZD/an, payer l'IFU "
                "de 0,5 % et passer en société si le plafond est dépassé 3 années de suite."
            ),
            "ar": (
                "سجّل مجاناً على anae.dz (وليس لدى CNRC)، واحصل على بطاقة المقاول الذاتي لمدة 5 "
                "سنوات، وابقَ تحت 5,000,000 دج سنوياً، وادفع IFU بنسبة 0.5%، وانتقل إلى شركة إذا "
                "تجاوزت السقف 3 سنوات متتالية."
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

# Tailored "If you don't" consequences for Law 18-07, picked from the user's question.
_IF_NOT_18_07: dict[str, dict[str, str]] = {
    "transfer": {
        "en": (
            "Imprisonment of 1–5 years and a fine of 500,000–1,000,000 DZD for transferring "
            "personal data abroad without ANPDP authorization and a sufficient level of "
            "protection (Art. 67, violating Art. 44)."
        ),
        "fr": (
            "Emprisonnement de 1 à 5 ans et amende de 500 000 à 1 000 000 DZD en cas de "
            "transfert de données personnelles à l'étranger sans l'autorisation de l'ANPDP et "
            "un niveau de protection suffisant (Art. 67, en violation de l'Art. 44)."
        ),
        "ar": (
            "الحبس من سنة (1) إلى خمس (5) سنوات وغرامة من 500,000 إلى 1,000,000 دج عن نقل "
            "المعطيات الشخصية إلى الخارج دون ترخيص من ANPDP ومستوى حماية كافٍ (المادة 67، "
            "خرقاً للمادة 44)."
        ),
    },
    "consent": {
        "en": (
            "Imprisonment of 1–3 years and a fine of 100,000–300,000 DZD for processing personal "
            "data without explicit consent (Art. 55, violating Art. 7); the same penalties apply "
            "to processing despite objection for commercial prospecting or legitimate grounds."
        ),
        "fr": (
            "Emprisonnement de 1 à 3 ans et amende de 100 000 à 300 000 DZD en cas de traitement "
            "de données personnelles sans consentement explicite (Art. 55, en violation de "
            "l'Art. 7) ; mêmes peines en cas de traitement malgré opposition pour prospection "
            "commerciale ou motifs légitimes."
        ),
        "ar": (
            "الحبس من سنة (1) إلى ثلاث (3) سنوات وغرامة من 100,000 إلى 300,000 دج عن معالجة "
            "المعطيات الشخصية دون موافقة صريحة (المادة 55، خرقاً للمادة 7)، ونفس العقوبة عند "
            "المعالجة رغم الاعتراض لأغراض الاستهداف التجاري أو لأسباب مشروعة."
        ),
    },
    "declaration": {
        "en": (
            "Imprisonment of 2–5 years and a fine of 200,000–500,000 DZD for processing personal "
            "data without the prior declaration or authorization required by Art. 12 (Art. 56); "
            "the same penalties apply to false declarations or continuing after withdrawal of "
            "the receipt/authorization."
        ),
        "fr": (
            "Emprisonnement de 2 à 5 ans et amende de 200 000 à 500 000 DZD en cas de traitement "
            "de données personnelles sans la déclaration préalable ou l'autorisation exigée par "
            "l'Art. 12 (Art. 56) ; mêmes peines en cas de déclaration fausse ou de poursuite du "
            "traitement après retrait du récépissé ou de l'autorisation."
        ),
        "ar": (
            "الحبس من سنتين (2) إلى خمس (5) سنوات وغرامة من 200,000 إلى 500,000 دج عن معالجة "
            "المعطيات الشخصية دون التصريح المسبق أو الترخيص المنصوص عليه في المادة 12 "
            "(المادة 56)، ونفس العقوبة عند التصريح الكاذب أو مواصلة المعالجة بعد سحب الوصل "
            "أو الترخيص."
        ),
    },
    "breach": {
        "en": (
            "A service provider covered by Art. 43 that fails to notify the ANPDP or the data "
            "subject faces imprisonment of 1–3 years and a fine of 100,000–300,000 DZD, or one of "
            "those two penalties only (Art. 66); security failures under Art. 38 carry a fine of "
            "200,000–500,000 DZD (Art. 65)."
        ),
        "fr": (
            "Le fournisseur de services visé par l'Art. 43 qui n'informe pas l'ANPDP ou la personne "
            "concernée encourt 1 à 3 ans d'emprisonnement et une amende de 100 000 à 300 000 DZD, ou "
            "l'une de ces deux peines seulement (Art. 66) ; les manquements à la sécurité (Art. 38) "
            "sont passibles d'une amende de 200 000 à 500 000 DZD (Art. 65)."
        ),
        "ar": (
            "مقدم الخدمات المشمول بالمادة 43 الذي لا يُخطر ANPDP أو الشخص المعني يعاقب بالحبس من "
            "1 إلى 3 سنوات وغرامة من 100,000 إلى 300,000 دج أو بإحدى هاتين العقوبتين (المادة 66)؛ "
            "والإخلال بواجب الأمن (المادة 38) يعاقب بغرامة من 200,000 إلى 500,000 دج (المادة 65)."
        ),
    },
}

# Breach-specific "What you must do" text for Law 18-07. Art. 43 is kept scoped to
# the service providers it actually addresses; Law 25-11 did not widen it (verified
# against the official JORADP text of Law 25-11: its Arts. 2–7 do not amend Art. 43).
_MUST_18_07_BREACH: dict[str, str] = {
    "en": (
        "If you are a service provider on public electronic communications networks open to the "
        "public (Art. 43), notify the ANPDP without delay and inform the data subject when the "
        "breach may affect their private life (unless the ANPDP finds appropriate protection "
        "measures were taken), and keep an up-to-date breach inventory. If you are not such a "
        "provider, Art. 43 may not apply to you: secure the data (Art. 38), record what happened, "
        "and ask a lawyer whether to notify the ANPDP or affected customers. Every controller must "
        "also designate a DPO and send their contact details to the ANPDP (Art. 41 bis), keep a "
        "processing register (Art. 41 bis 2) and an automated operations log (Art. 41 bis 3); "
        "Law 25-11 states no specific penalty for missing these."
    ),
    "fr": (
        "Si vous êtes un fournisseur de services sur les réseaux de communications électroniques "
        "ouverts au public (Art. 43), notifiez l'ANPDP sans délai et informez la personne "
        "concernée lorsque la violation peut porter atteinte à sa vie privée (sauf mesures de "
        "protection appropriées constatées par l'ANPDP), et tenez à jour un inventaire des "
        "violations. Si vous n'êtes pas un tel fournisseur, l'Art. 43 peut ne pas s'appliquer à "
        "vous : sécurisez les données (Art. 38), consignez ce qui s'est passé et demandez à un "
        "avocat s'il faut notifier l'ANPDP ou les clients concernés. Tout responsable du traitement "
        "doit aussi désigner un DPO et communiquer ses coordonnées à l'ANPDP (Art. 41 bis), tenir "
        "un registre des activités de traitement (Art. 41 bis 2) et un carnet automatisé des "
        "opérations de traitement (Art. 41 bis 3) ; la loi 25-11 ne prévoit aucune peine "
        "spécifique pour ces manquements."
    ),
    "ar": (
        "إن كنت مقدم خدمات على شبكات الاتصالات الإلكترونية المفتوحة للجمهور (المادة 43)، "
        "فأخطر ANPDP فوراً وأعلم الشخص المعني عندما قد يمس الخرق حياته الخاصة (ما لم تثبت السلطة "
        "اتخاذ تدابير حماية ملائمة)، وامسك جرداً محيَّناً بالخرق. وإن لم تكن كذلك، فقد لا تنطبق "
        "عليك المادة 43: أمّن المعطيات (المادة 38)، وسجّل ما حدث، واستشر محامياً حول ما إذا كان "
        "يجب إخطار ANPDP أو الزبائن المعنيين. وعلى كل مسؤول عن المعالجة أيضاً تعيين مندوب لحماية "
        "المعطيات وإبلاغ ANPDP بمعلومات الاتصال به (المادة 41 مكرر)، ومسك سجل أنشطة المعالجة "
        "(المادة 41 مكرر 2) وسجل آلي لعمليات المعالجة (المادة 41 مكرر 3)؛ ولا ينص القانون 25-11 "
        "على عقوبة محددة عند الإخلال بهذه الالتزامات."
    ),
}

def _tri(en: str, fr: str, ar: str) -> dict[str, str]:
    """Build a three-language mapping; Arabic also serves Algerian Darija."""
    return {"en": en, "fr": fr, "ar": ar}


_DATA_DECLARE_MUST = _tri(
    "Declare the processing to the ANPDP on espace-rt.anpdp.dz before starting and keep the receipt "
    "(Arts. 12–13), designate a data protection officer (DPO) and send their contact details to the "
    "ANPDP (Art. 41 bis), keep a processing register (Art. 41 bis 2) and an automated operations log "
    "(Art. 41 bis 3), get explicit consent (Art. 7), and apply appropriate security measures (Art. 38).",
    "Déclarez le traitement à l'ANPDP sur espace-rt.anpdp.dz avant de commencer et conservez le "
    "récépissé (Art. 12-13), désignez un délégué à la protection des données (DPO) et communiquez ses "
    "coordonnées à l'ANPDP (Art. 41 bis), tenez un registre des activités de traitement "
    "(Art. 41 bis 2) et un carnet automatisé des opérations de traitement (Art. 41 bis 3), recueillez "
    "le consentement explicite (Art. 7) et appliquez des mesures de sécurité appropriées (Art. 38).",
    "يجب التصريح بالمعالجة لدى ANPDP عبر espace-rt.anpdp.dz قبل البدء والحفاظ على الوصل "
    "(المادتان 12-13)، وتعيين مندوب لحماية المعطيات وإبلاغ ANPDP بمعلومات الاتصال به "
    "(المادة 41 مكرر)، ومسك سجل أنشطة المعالجة (المادة 41 مكرر 2) وسجل آلي لعمليات المعالجة "
    "(المادة 41 مكرر 3)، والحصول على موافقة صريحة (المادة 7)، واتخاذ تدابير أمنية ملائمة "
    "(المادة 38).",
)

_DATA_PENALTY_IF = _tri(
    "Imprisonment of 2–5 years and a fine of 200,000–500,000 DZD for processing without prior "
    "declaration or authorization (Art. 56); 1–3 years and 100,000–300,000 DZD for processing "
    "without consent (Art. 55); a 200,000–500,000 DZD fine for security or retention breaches "
    "(Art. 65). Law 25-11 states no specific penalty for failing to designate a DPO or keep the "
    "processing register or automated operations log.",
    "Emprisonnement de 2 à 5 ans et amende de 200 000 à 500 000 DZD pour traitement sans déclaration "
    "ou autorisation préalable (Art. 56) ; 1 à 3 ans et 100 000 à 300 000 DZD pour traitement sans "
    "consentement (Art. 55) ; amende de 200 000 à 500 000 DZD pour manquement aux obligations de "
    "sécurité ou de conservation (Art. 65). La loi 25-11 ne prévoit aucune peine spécifique en cas de "
    "défaut de désignation d'un DPO ou de tenue du registre de traitement ou du carnet automatisé des "
    "opérations.",
    "الحبس من 2 إلى 5 سنوات وغرامة من 200,000 إلى 500,000 دج عن المعالجة دون تصريح مسبق أو ترخيص "
    "(المادة 56)؛ الحبس من 1 إلى 3 سنوات وغرامة من 100,000 إلى 300,000 دج عن المعالجة دون موافقة "
    "(المادة 55)؛ غرامة من 200,000 إلى 500,000 دج عن الإخلال بواجبات الأمن أو الحفظ (المادة 65). "
    "ولا ينص القانون 25-11 على عقوبة محددة عند عدم تعيين مندوب حماية المعطيات أو عدم مسك سجل "
    "المعالجة أو السجل الآلي لعمليات المعالجة.",
)

_DATA_REFS = _tri(
    "Law 18-07 (Arts. 7, 12–13, 38, 55, 56, 65); Law 25-11 (Arts. 41 bis, 41 bis 2, 41 bis 3)",
    "Loi 18-07 (Art. 7, 12-13, 38, 55, 56, 65) ; loi 25-11 (Art. 41 bis, 41 bis 2, 41 bis 3)",
    "القانون 18-07 (المواد 7، 12-13، 38، 55، 56، 65)؛ القانون 25-11 (المواد 41 مكرر، 41 مكرر 2، "
    "41 مكرر 3)",
)

_DATA_ARTICLES: tuple[tuple[str, str], ...] = (
    ("18-07", "7"),
    ("18-07", "12-13"),
    ("18-07", "38"),
    ("18-07", "55"),
    ("18-07", "56"),
    ("18-07", "65"),
    ("25-11", "41 bis"),
    ("25-11", "41 bis 2"),
    ("25-11", "41 bis 3"),
)
_DPO_ARTICLES: tuple[tuple[str, str], ...] = (
    ("25-11", "41 bis"),
    ("25-11", "41 bis 2"),
    ("25-11", "41 bis 3"),
)
_DPO_REFS = _tri(
    "Law 25-11 (Arts. 41 bis, 41 bis 2, 41 bis 3)",
    "Loi 25-11 (Art. 41 bis, 41 bis 2, 41 bis 3)",
    "القانون 25-11 (المواد 41 مكرر، 41 مكرر 2، 41 مكرر 3)",
)

# Checklist-only wording for the data duties: shorter, de-duplicated and tied to
# the specific article each checklist item is about. Q&A keeps the richer
# _DATA_* texts above so existing answers and evaluations do not change.
_CHECK_DATA_CONSENT_MUST = _tri(
    "Get explicit consent before processing personal data, let people withdraw it at any time, "
    "keep proof of consent, or document the Art. 7 exception you rely on (Art. 7).",
    "Recueillez le consentement explicite avant de traiter les données personnelles, permettez "
    "son retrait à tout moment, conservez la preuve du consentement ou documentez l'exception "
    "de l'Art. 7 sur laquelle vous vous appuyez (Art. 7).",
    "احصل على موافقة صريحة قبل معالجة المعطيات الشخصية، ومكّن الشخص من سحبها في أي وقت، واحفظ "
    "إثبات الموافقة أو وثّق الاستثناء من المادة 7 الذي تعتمد عليه (المادة 7).",
)
_CHECK_DATA_CONSENT_IF = _tri(
    "Imprisonment of 1–3 years and a fine of 100,000–300,000 DZD for processing without explicit "
    "consent (Art. 55, violating Art. 7).",
    "Emprisonnement de 1 à 3 ans et amende de 100 000 à 300 000 DZD pour traitement sans "
    "consentement explicite (Art. 55, en violation de l'Art. 7).",
    "الحبس من 1 إلى 3 سنوات وغرامة من 100,000 إلى 300,000 دج عن المعالجة دون موافقة صريحة "
    "(المادة 55، خرقاً للمادة 7).",
)
_CHECK_DATA_CONSENT_REFS = _tri(
    "Law 18-07 (Arts. 7, 55)",
    "Loi 18-07 (Art. 7, 55)",
    "القانون 18-07 (المادتان 7، 55)",
)

_CHECK_DATA_DECLARE_MUST = _tri(
    "Declare the processing to the ANPDP on espace-rt.anpdp.dz and keep the receipt, and request "
    "prior authorization where it is required (sensitive data or transfers abroad) (Arts. 12–13).",
    "Déclarez le traitement à l'ANPDP sur espace-rt.anpdp.dz et conservez le récépissé, et "
    "demandez l'autorisation préalable lorsqu'elle est exigée (données sensibles ou transferts à "
    "l'étranger) (Art. 12-13).",
    "صرّح بالمعالجة لدى ANPDP عبر espace-rt.anpdp.dz واحفظ الوصل، واطلب الترخيص المسبق حيثما كان "
    "مطلوباً (المعطيات الحساسة أو النقل إلى الخارج) (المادتان 12-13).",
)
_CHECK_DATA_DECLARE_IF = _tri(
    "Imprisonment of 2–5 years and a fine of 200,000–500,000 DZD for processing without prior "
    "declaration or authorization (Art. 56, violating Art. 12).",
    "Emprisonnement de 2 à 5 ans et amende de 200 000 à 500 000 DZD pour traitement sans "
    "déclaration ou autorisation préalable (Art. 56, en violation de l'Art. 12).",
    "الحبس من 2 إلى 5 سنوات وغرامة من 200,000 إلى 500,000 دج عن المعالجة دون تصريح مسبق أو ترخيص "
    "(المادة 56، خرقاً للمادة 12).",
)
_CHECK_DATA_DECLARE_REFS = _tri(
    "Law 18-07 (Arts. 12–13, 56)",
    "Loi 18-07 (Art. 12-13, 56)",
    "القانون 18-07 (المواد 12-13، 56)",
)

_CHECK_DATA_PROTECT_MUST = _tri(
    "Apply appropriate technical and organisational security measures and keep evidence of "
    "incidents and the response taken (Art. 38).",
    "Appliquez des mesures de sécurité techniques et organisationnelles appropriées et conservez "
    "les preuves des incidents et de la réponse apportée (Art. 38).",
    "اتخذ تدابير أمنية تقنية وتنظيمية ملائمة واحفظ الأدلة على الحوادث والاستجابة لها (المادة 38).",
)
_CHECK_DATA_PROTECT_IF = _tri(
    "A fine of 200,000–500,000 DZD for failing to comply with the Art. 38 security obligation "
    "(Art. 65).",
    "Amende de 200 000 à 500 000 DZD en cas de manquement à l'obligation de sécurité de l'Art. 38 "
    "(Art. 65).",
    "غرامة من 200,000 إلى 500,000 دج عن الإخلال بواجب الأمن المنصوص عليه في المادة 38 (المادة 65).",
)
_CHECK_DATA_PROTECT_REFS = _tri(
    "Law 18-07 (Arts. 38, 65)",
    "Loi 18-07 (Art. 38, 65)",
    "القانون 18-07 (المادتان 38، 65)",
)

_CHECK_DATA_TRANSFER_MUST = _tri(
    "Get the ANPDP's prior authorization before any transfer abroad where required, ensure a "
    "sufficient level of protection, and document the transfer and authorization (Arts. 44–45).",
    "Obtenez l'autorisation préalable de l'ANPDP avant tout transfert à l'étranger lorsqu'elle est "
    "exigée, assurez un niveau de protection suffisant et documentez le transfert et "
    "l'autorisation (Art. 44-45).",
    "احصل على ترخيص مسبق من ANPDP قبل أي نقل إلى الخارج حيثما كان مطلوباً، واضمن مستوى حماية "
    "كافياً، ووثّق النقل والترخيص (المادتان 44-45).",
)
_CHECK_DATA_TRANSFER_IF = _tri(
    "Imprisonment of 1–5 years and a fine of 500,000–1,000,000 DZD for transferring personal data "
    "abroad without ANPDP authorization and a sufficient level of protection (Art. 67, violating "
    "Art. 44).",
    "Emprisonnement de 1 à 5 ans et amende de 500 000 à 1 000 000 DZD pour transfert de données "
    "personnelles à l'étranger sans autorisation de l'ANPDP et niveau de protection suffisant "
    "(Art. 67, en violation de l'Art. 44).",
    "الحبس من 1 إلى 5 سنوات وغرامة من 500,000 إلى 1,000,000 دج عن نقل المعطيات الشخصية إلى الخارج "
    "دون ترخيص من ANPDP ومستوى حماية كافٍ (المادة 67، خرقاً للمادة 44).",
)
_CHECK_DATA_TRANSFER_REFS = _tri(
    "Law 18-07 (Arts. 44–45, 67)",
    "Loi 18-07 (Art. 44-45, 67)",
    "القانون 18-07 (المواد 44-45، 67)",
)

_CHECK_DATA_MARKETING_MUST = _tri(
    "Get the customer's prior opt-in for marketing, respect their right to object at any time, "
    "and keep proof of opt-in (Art. 36).",
    "Recueillez l'opt-in préalable du client pour la prospection, respectez son droit d'opposition "
    "à tout moment et conservez la preuve de l'opt-in (Art. 36).",
    "احصل على الموافقة المسبقة للزبون لأغراض التسويق، واحترم حقه في الاعتراض في أي وقت، واحفظ "
    "إثبات الموافقة (المادة 36).",
)
_CHECK_DATA_MARKETING_IF = _tri(
    "Imprisonment of 1–3 years and a fine of 100,000–300,000 DZD for processing without explicit "
    "consent or despite objection to commercial prospecting (Art. 55, violating Arts. 7 and 36).",
    "Emprisonnement de 1 à 3 ans et amende de 100 000 à 300 000 DZD pour traitement sans "
    "consentement explicite ou malgré opposition à la prospection commerciale (Art. 55, en "
    "violation des Art. 7 et 36).",
    "الحبس من 1 إلى 3 سنوات وغرامة من 100,000 إلى 300,000 دج عن المعالجة دون موافقة صريحة أو رغم "
    "الاعتراض على الاستهداف التجاري (المادة 55، خرقاً للمادتين 7 و36).",
)
_CHECK_DATA_MARKETING_REFS = _tri(
    "Law 18-07 (Arts. 7, 36, 55)",
    "Loi 18-07 (Art. 7, 36, 55)",
    "القانون 18-07 (المواد 7، 36، 55)",
)

# Sensitive-data prohibition (Art. 18) and its penalty (Art. 57), checked against
# the official JORADP French text of Law 18-07.
_SENSITIVE_DIRECT = _tri(
    "Processing sensitive data is prohibited unless an exception in Art. 18 of Law 18-07 "
    "applies; see a lawyer before collecting it.",
    "Le traitement des données sensibles est interdit, sauf si une exception de l'Art. 18 de la "
    "loi 18-07 s'applique ; consultez un avocat avant de les collecter.",
    "معالجة المعطيات الحساسة محظورة، إلا إذا انطبق استثناء من المادة 18 من القانون 18-07؛ "
    "استشر محامياً قبل جمعها.",
)
_SENSITIVE_MUST = _tri(
    "Do not process sensitive data (health, biometric, genetic, religious, political, trade-union "
    "or racial/ethnic data) unless an exception in Art. 18 of Law 18-07 applies, see a lawyer "
    "before collecting it, and respect the safeguards required by that article (including express "
    "consent where it is the basis).",
    "Ne traitez pas de données sensibles (santé, biométriques, génétiques, religieuses, "
    "politiques, syndicales ou raciales/ethniques) sauf si une exception de l'Art. 18 de la loi "
    "18-07 s'applique, consultez un avocat avant de les collecter et respectez les garanties "
    "exigées par cet article (y compris le consentement exprès lorsqu'il en est le fondement).",
    "لا تعالج المعطيات الحساسة (الصحية أو البيومترية أو الجينية أو الدينية أو السياسية أو النقابية "
    "أو العرقية/الإثنية) إلا إذا انطبق استثناء من المادة 18 من القانون 18-07، واستشر محامياً قبل "
    "جمعها، واحترم الضمانات التي يفرضها ذلك المقال (بما فيها الموافقة الصريحة متى كانت هي الأساس).",
)
_SENSITIVE_IF = _tri(
    "Imprisonment of 2–5 years and a fine of 200,000–500,000 DZD for processing sensitive data "
    "without express consent and outside the cases provided by law (Art. 57).",
    "Emprisonnement de 2 à 5 ans et amende de 200 000 à 500 000 DZD en cas de traitement de "
    "données sensibles sans consentement exprès et hors des cas prévus par la loi (Art. 57).",
    "الحبس من 2 إلى 5 سنوات وغرامة من 200,000 إلى 500,000 دج عن معالجة المعطيات الحساسة دون "
    "موافقة صريحة وخارج الحالات التي ينص عليها القانون (المادة 57).",
)
_SENSITIVE_REFS = _tri(
    "Law 18-07 (Arts. 18, 57)",
    "Loi 18-07 (Art. 18, 57)",
    "القانون 18-07 (المادتان 18، 57)",
)
_SENSITIVE_CHECK_MUST = _tri(
    "Processing sensitive data is prohibited unless an exception in Art. 18 of Law 18-07 applies "
    "(for example express consent or a legal provision); see a lawyer before collecting it and "
    "respect the safeguards required by that article.",
    "Le traitement des données sensibles est interdit, sauf si une exception de l'Art. 18 de la "
    "loi 18-07 s'applique (par exemple le consentement exprès ou une disposition légale) ; "
    "consultez un avocat avant de les collecter et respectez les garanties exigées par cet "
    "article.",
    "معالجة المعطيات الحساسة محظورة، إلا إذا انطبق استثناء من المادة 18 من القانون 18-07 (مثل "
    "الموافقة الصريحة أو نص قانوني)؛ استشر محامياً قبل جمعها واحترم الضمانات التي يفرضها ذلك "
    "المقال.",
)
_DATA_GOV_MUST = _tri(
    "Designate a data protection officer (DPO) and send their contact details to the ANPDP "
    "(Art. 41 bis), keep a processing register (Art. 41 bis 2) and an automated operations log "
    "(Art. 41 bis 3).",
    "Désignez un délégué à la protection des données (DPO) et communiquez ses coordonnées à "
    "l'ANPDP (Art. 41 bis), tenez un registre des activités de traitement (Art. 41 bis 2) et un "
    "carnet automatisé des opérations de traitement (Art. 41 bis 3).",
    "عيّن مندوباً لحماية المعطيات وأبلغ ANPDP بمعلومات الاتصال به (المادة 41 مكرر)، وامسك سجل "
    "أنشطة المعالجة (المادة 41 مكرر 2) وسجلاً آلياً لعمليات المعالجة (المادة 41 مكرر 3).",
)

_CRYPTO_BASE = _tri(
    "Law 25-10 (24 July 2025) bans issuing, buying, selling, using, holding, trading or promoting "
    "virtual assets, running virtual-asset exchange platforms and crypto mining by inserting "
    "Art. 6 bis into Law 05-01",
    "La loi 25-10 (24 juillet 2025) interdit l'émission, l'achat, la vente, l'utilisation, la "
    "détention, la négociation ou la promotion d'actifs virtuels, l'exploitation de plateformes "
    "d'échange d'actifs virtuels et le minage de cryptomonnaies en insérant l'Art. 6 bis dans la "
    "loi 05-01",
    "يحظر القانون 25-10 (24 يوليو 2025) إصدار الأصول الافتراضية أو شراءها أو بيعها أو استعمالها "
    "أو حيازتها أو تداولها أو الترويج لها، وإنشاء منصات تداول الأصول الافتراضية أو تشغيلها أو "
    "استغلالها، وتعدين العملات المشفرة، بإدراج المادة 6 مكرر في القانون 05-01",
)
_CRYPTO_TAILS = {
    "exchange": _tri(
        ", so you cannot open a crypto exchange startup.",
        " ; vous ne pouvez donc pas ouvrir une startup d'échange de cryptomonnaies.",
        "؛ لذلك لا يمكنك فتح مؤسسة ناشئة لتبادل العملات المشفرة.",
    ),
    "payments": _tri(
        ", so your app cannot accept payments in Bitcoin or other virtual assets.",
        " ; votre application ne peut donc pas accepter de paiements en Bitcoin ou en d'autres "
        "actifs virtuels.",
        "؛ لذلك لا يمكن لتطبيقك قبول المدفوعات بالبيتكوين أو بالأصول الافتراضية الأخرى.",
    ),
    "holding": _tri(
        ", so you cannot hold or keep virtual assets.",
        " ; vous ne pouvez donc pas détenir ni conserver d'actifs virtuels.",
        "؛ لذلك لا يمكنك حيازة الأصول الافتراضية أو الاحتفاظ بها.",
    ),
    "trading": _tri(
        ", so you cannot buy, sell or trade virtual assets.",
        " ; vous ne pouvez donc ni acheter, ni vendre, ni négocier d'actifs virtuels.",
        "؛ لذلك لا يمكنك شراء الأصول الافتراضية أو بيعها أو تداولها.",
    ),
    "mining": _tri(
        ", so you cannot mine crypto.",
        " ; vous ne pouvez donc pas miner de cryptomonnaies.",
        "؛ لذلك لا يمكنك تعدين العملات المشفرة.",
    ),
    "generic": _tri(".", ".", "."),
}

TOPIC_DUTIES: dict[str, Duty] = {
    "breach": Duty(
        law_code="18-07",
        topic="breach",
        must=_MUST_18_07_BREACH,
        if_not=_IF_NOT_18_07["breach"],
        articles=(
            ("18-07", "43"),
            ("18-07", "66"),
            ("18-07", "38"),
            ("25-11", "45 bis 8"),
            ("18-07", "65"),
            ("25-11", "41 bis"),
            ("25-11", "41 bis 2"),
            ("25-11", "41 bis 3"),
        ),
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_sensitive": Duty(
        law_code="18-07",
        topic="data_sensitive",
        direct=_SENSITIVE_DIRECT,
        must=_SENSITIVE_MUST,
        if_not=_SENSITIVE_IF,
        refs=_SENSITIVE_REFS,
        articles=(("18-07", "18"), ("18-07", "57")),
        check_must=_SENSITIVE_CHECK_MUST,
        portals=("https://anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_db": Duty(
        law_code="18-07",
        topic="data_db",
        direct=_tri(
            "You must declare the customer database to the ANPDP before processing, designate a data "
            "protection officer (DPO) and send their contact details to the ANPDP, keep a processing "
            "register and an automated operations log, get explicit consent, and apply appropriate "
            "security measures.",
            "Vous devez déclarer la base de données clients à l'ANPDP avant de commencer, désigner un "
            "délégué à la protection des données (DPO) et communiquer ses coordonnées à l'ANPDP, tenir "
            "un registre des activités de traitement et un carnet automatisé des opérations de "
            "traitement, recueillir le consentement explicite et appliquer des mesures de sécurité "
            "appropriées.",
            "يجب عليك التصريح بقاعدة بيانات الزبائن لدى ANPDP قبل البدء، وتعيين مندوب لحماية المعطيات "
            "وإبلاغ ANPDP بمعلومات الاتصال به، ومسك سجل أنشطة المعالجة وسجل آلي لعمليات المعالجة، "
            "والحصول على موافقة صريحة، واتخاذ تدابير أمنية ملائمة.",
        ),
        must=_DATA_DECLARE_MUST,
        if_not=_DATA_PENALTY_IF,
        refs=_DATA_REFS,
        articles=_DATA_ARTICLES,
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_consent": Duty(
        law_code="18-07",
        topic="data_consent",
        direct=_tri(
            "Processing personal data requires the data subject's explicit consent unless a legal "
            "exception in Art. 7 of Law 18-07 applies (legal obligation, safeguarding the person's "
            "life, performing a contract or pre-contractual measures, vital interests, a "
            "public-interest or public-authority mission, or a legitimate interest respecting "
            "fundamental rights and freedoms); consent may be withdrawn at any time.",
            "Le traitement de données personnelles exige le consentement explicite de la personne "
            "concernée, sauf si une exception légale de l'Art. 7 de la loi 18-07 s'applique "
            "(obligation légale, sauvegarde de la vie de la personne, exécution d'un contrat ou "
            "mesures précontractuelles, intérêts vitaux, mission d'intérêt public ou d'autorité "
            "publique, ou intérêt légitime respectant les droits et libertés fondamentaux) ; le "
            "consentement peut être retiré à tout moment.",
            "تتطلب معالجة المعطيات الشخصية موافقة صريحة من الشخص المعني، إلا إذا انطبق استثناء "
            "قانوني من المادة 7 من القانون 18-07 (التزام قانوني، حماية حياة الشخص، تنفيذ عقد أو "
            "تدابير ما قبل التعاقد، مصالح حيوية، مهمة مصلحة عامة أو سلطة عامة، أو مصلحة مشروعة "
            "تحترم الحقوق والحريات الأساسية)؛ ويمكن سحب الموافقة في أي وقت.",
        ),
        must=_DATA_DECLARE_MUST,
        if_not=_DATA_PENALTY_IF,
        refs=_DATA_REFS,
        articles=_DATA_ARTICLES,
        check_must=_CHECK_DATA_CONSENT_MUST,
        check_if_not=_CHECK_DATA_CONSENT_IF,
        check_refs=_CHECK_DATA_CONSENT_REFS,
        check_articles=(("18-07", "7"), ("18-07", "55")),
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_declare": Duty(
        law_code="18-07",
        topic="data_declare",
        direct=_tri(
            "You must declare the customer database to the ANPDP on espace-rt.anpdp.dz before "
            "starting processing, and keep the receipt (Arts. 12–13 of Law 18-07).",
            "Vous devez déclarer la base de données clients à l'ANPDP sur espace-rt.anpdp.dz avant "
            "de commencer le traitement et conserver le récépissé (Art. 12-13 de la loi 18-07).",
            "يجب التصريح بقاعدة بيانات الزبائن لدى ANPDP عبر espace-rt.anpdp.dz قبل البدء "
            "بالمعالجة والحفاظ على الوصل (المادتان 12-13 من القانون 18-07).",
        ),
        must=_DATA_DECLARE_MUST,
        if_not=_DATA_PENALTY_IF,
        refs=_DATA_REFS,
        articles=_DATA_ARTICLES,
        check_must=_CHECK_DATA_DECLARE_MUST,
        check_if_not=_CHECK_DATA_DECLARE_IF,
        check_refs=_CHECK_DATA_DECLARE_REFS,
        check_articles=(("18-07", "12-13"), ("18-07", "56")),
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_protect": Duty(
        law_code="18-07",
        topic="data_protect",
        direct=_tri(
            "Protect personal data with appropriate security measures (Art. 38) and put the mandatory "
            "governance in place: a DPO registered with the ANPDP, a processing register, and an "
            "automated operations log.",
            "Protégez les données personnelles par des mesures de sécurité appropriées (Art. 38) et "
            "mettez en place la gouvernance obligatoire : un DPO communiqué à l'ANPDP, un registre des "
            "activités de traitement et un carnet automatisé des opérations de traitement.",
            "احمِ المعطيات الشخصية باتخاذ تدابير أمنية ملائمة (المادة 38) وطبّق الحكامة الإجبارية: "
            "تعيين مندوب لحماية المعطيات وإبلاغ ANPDP بمعلومات الاتصال به، ومسك سجل أنشطة المعالجة "
            "وسجل آلي لعمليات المعالجة.",
        ),
        must=_DATA_DECLARE_MUST,
        if_not=_DATA_PENALTY_IF,
        refs=_DATA_REFS,
        articles=_DATA_ARTICLES,
        check_must=_CHECK_DATA_PROTECT_MUST,
        check_if_not=_CHECK_DATA_PROTECT_IF,
        check_refs=_CHECK_DATA_PROTECT_REFS,
        check_articles=(("18-07", "38"), ("18-07", "65")),
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_dpo": Duty(
        law_code="25-11",
        topic="data_dpo",
        direct=_tri(
            "As a controller, you must designate a data protection officer (DPO) and send their "
            "contact details to the ANPDP (Art. 41 bis of Law 25-11); a single DPO may serve several "
            "controllers depending on their structure and size.",
            "En tant que responsable du traitement, vous devez désigner un délégué à la protection "
            "des données (DPO) et communiquer ses coordonnées à l'ANPDP (Art. 41 bis de la loi 25-11) ; "
            "un seul DPO peut être désigné pour plusieurs responsables selon leur structure et leur "
            "taille.",
            "يجب على المسؤول عن المعالجة تعيين مندوب لحماية المعطيات وإبلاغ ANPDP بمعلومات "
            "الاتصال به (المادة 41 مكرر من القانون 25-11)؛ ويمكن تعيين مندوب واحد لدى عدة مسؤولين عن "
            "المعالجة حسب هيكلهم وحجمهم.",
        ),
        must=_tri(
            "Designate a data protection officer (DPO) and send their contact details to the ANPDP "
            "(Art. 41 bis); keep a processing register (Art. 41 bis 2) and an automated operations log "
            "(Art. 41 bis 3).",
            "Désignez un délégué à la protection des données (DPO) et communiquez ses coordonnées à "
            "l'ANPDP (Art. 41 bis) ; tenez un registre des activités de traitement (Art. 41 bis 2) et "
            "un carnet automatisé des opérations de traitement (Art. 41 bis 3).",
            "عيّن مندوباً لحماية المعطيات وأبلغ ANPDP بمعلومات الاتصال به (المادة 41 مكرر)، وامسك سجل "
            "أنشطة المعالجة (المادة 41 مكرر 2) وسجلاً آلياً لعمليات المعالجة (المادة 41 مكرر 3).",
        ),
        if_not=_tri(
            "Law 25-11 states no specific penalty for failing to designate a DPO or keep the processing "
            "register or automated operations log; other penalties apply only to their own offences.",
            "La loi 25-11 ne prévoit aucune peine spécifique en cas de défaut de désignation d'un DPO ou "
            "de tenue du registre de traitement ou du carnet automatisé des opérations ; les autres "
            "peines ne visent que leurs propres infractions.",
            "لا ينص القانون 25-11 على عقوبة محددة عند عدم تعيين مندوب لحماية المعطيات أو عدم مسك سجل "
            "المعالجة أو السجل الآلي لعمليات المعالجة؛ أما العقوبات الأخرى فتقصر على مخالفاتها الخاصة.",
        ),
        refs=_DPO_REFS,
        articles=_DPO_ARTICLES,
        portals=("https://anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "hosting_contract": Duty(
        law_code="18-07",
        topic="hosting_contract",
        direct=_tri(
            "When a hosting company processes personal data on your behalf, you must choose a "
            "processor offering sufficient guarantees on technical and organisational security "
            "measures and ensure those measures are respected, and the processing must be governed "
            "by a written contract or legal act binding the processor to you, under which it acts "
            "only on your instructions and complies with Art. 38 (Art. 39 of Law 18-07).",
            "Lorsqu'une société d'hébergement traite des données personnelles pour votre compte, "
            "vous devez choisir un sous-traitant offrant des garanties suffisantes en matière de "
            "mesures de sécurité techniques et organisationnelles et veiller au respect de ces "
            "mesures, et le traitement doit être encadré par un contrat écrit ou un acte juridique "
            "vous liant au sous-traitant, prévoyant qu'il n'agit que sur vos instructions et "
            "respecte l'Art. 38 (Art. 39 de la loi 18-07).",
            "عندما تعالج شركة استضافة معطيات شخصية لحسابك، يجب عليك اختيار متعاقد من الباطن يقدم "
            "ضمانات كافية بشأن التدابير الأمنية التقنية والتنظيمية والسهر على احترامها، ويجب أن تتم "
            "المعالجة بعقد كتابي أو عمل قانوني يربط المتعاقد من الباطن بك، وينص خاصة على أنه لا "
            "يتصرف إلا بتعليماتك ويلتزم بالمادة 38 (المادة 39 من القانون 18-07).",
        ),
        must=_tri(
            "Choose a hosting company or processor that offers sufficient guarantees on technical and "
            "organisational security, ensure it respects those measures, and sign a written contract "
            "or legal act binding it to act only on your instructions and comply with Art. 38 "
            "(Art. 39); also apply appropriate security measures yourself (Art. 38).",
            "Choisissez une société d'hébergement ou un sous-traitant offrant des garanties "
            "suffisantes en matière de sécurité technique et organisationnelle, veillez au respect de "
            "ces mesures et signez un contrat écrit ou un acte juridique le liant à n'agir que sur "
            "vos instructions et à respecter l'Art. 38 (Art. 39) ; appliquez aussi vous-même des "
            "mesures de sécurité appropriées (Art. 38).",
            "اختر شركة استضافة أو متعاقداً من الباطن يقدم ضمانات كافية بشأن الأمن التقني والتنظيمي، "
            "واسهر على احترام هذه التدابير، ووقّع عقداً كتابياً أو عملاً قانونياً يلزمه بالتصرف فقط "
            "بتعليماتك وباحترام المادة 38 (المادة 39)؛ وطبّق أنت أيضاً تدابير أمنية ملائمة (المادة 38).",
        ),
        if_not=_tri(
            "A fine of 200,000–500,000 DZD applies for failing to comply with the Art. 38 and Art. 39 "
            "obligations, including using a hosting provider or processor without the required "
            "contract or security guarantees (Art. 65).",
            "Une amende de 200 000 à 500 000 DZD s'applique en cas de manquement aux obligations des "
            "Art. 38 et 39, y compris le recours à un hébergeur ou sous-traitant sans le contrat ou "
            "les garanties de sécurité exigés (Art. 65).",
            "غرامة من 200,000 إلى 500,000 دج عن الإخلال بالالتزامات المنصوص عليها في المادتين 38 "
            "و39، بما في ذلك استخدام شركة استضافة أو متعاقد من الباطن دون العقد أو ضمانات الأمن "
            "المطلوبة (المادة 65).",
        ),
        refs=_tri(
            "Law 18-07 (Arts. 38, 39, 65)",
            "Loi 18-07 (Art. 38, 39, 65)",
            "القانون 18-07 (المواد 38، 39، 65)",
        ),
        articles=(("18-07", "39"), ("18-07", "38"), ("18-07", "65")),
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_transfer": Duty(
        law_code="18-07",
        topic="data_transfer",
        direct=_tri(
            "It depends on compliance: you may store customer data on AWS or Firebase, or use Google "
            "Analytics or another foreign service, only if the ANPDP authorizes the cross-border "
            "transfer and the destination ensures a sufficient level of protection (Arts. 44–45 of "
            "Law 18-07).",
            "Cela dépend des conditions : vous pouvez stocker des données clients sur AWS ou Firebase, "
            "ou utiliser Google Analytics ou un autre service étranger, uniquement si l'ANPDP autorise "
            "le transfert à l'étranger et si la destination assure un niveau de protection suffisant "
            "(Art. 44-45 de la loi 18-07).",
            "يتوقف ذلك على الشروط: يمكنك تخزين معطيات الزبائن على AWS أو Firebase، أو استعمال Google "
            "Analytics أو أي خدمة أجنبية أخرى، فقط إذا رخّصت ANPDP بالنقل إلى الخارج وتوفر الجهة "
            "المقصودة مستوى حماية كافياً (المادتان 44-45 من القانون 18-07).",
        ),
        must=_tri(
            "Get the ANPDP's prior authorization before any transfer abroad and ensure a sufficient "
            "level of protection (Arts. 44–45), declare the processing to the ANPDP on "
            "espace-rt.anpdp.dz (Arts. 12–13), get explicit consent (Art. 7), and apply appropriate "
            "security measures (Art. 38).",
            "Obtenez l'autorisation préalable de l'ANPDP avant tout transfert à l'étranger et assurez "
            "un niveau de protection suffisant (Art. 44-45), déclarez le traitement à l'ANPDP sur "
            "espace-rt.anpdp.dz (Art. 12-13), recueillez le consentement explicite (Art. 7) et "
            "appliquez des mesures de sécurité appropriées (Art. 38).",
            "احصل على ترخيص مسبق من ANPDP قبل أي نقل إلى الخارج واضمن مستوى حماية كافياً (المادتان "
            "44-45)، وصرّح بالمعالجة لدى ANPDP عبر espace-rt.anpdp.dz (المادتان 12-13)، واحصل على "
            "موافقة صريحة (المادة 7)، واتخذ تدابير أمنية ملائمة (المادة 38).",
        ),
        if_not=_tri(
            "Imprisonment of 1–5 years and a fine of 500,000–1,000,000 DZD for transferring personal data "
            "abroad without ANPDP authorization and a sufficient level of protection (Art. 67, violating "
            "Art. 44); 2–5 years and 200,000–500,000 DZD for processing without prior declaration "
            "(Art. 56).",
            "Emprisonnement de 1 à 5 ans et amende de 500 000 à 1 000 000 DZD pour transfert de données "
            "personnelles à l'étranger sans autorisation de l'ANPDP et niveau de protection suffisant "
            "(Art. 67, en violation de l'Art. 44) ; 2 à 5 ans et 200 000 à 500 000 DZD pour traitement "
            "sans déclaration préalable (Art. 56).",
            "الحبس من 1 إلى 5 سنوات وغرامة من 500,000 إلى 1,000,000 دج عن نقل المعطيات الشخصية إلى "
            "الخارج دون ترخيص من ANPDP ومستوى حماية كافٍ (المادة 67، خرقاً للمادة 44)؛ والحبس من 2 "
            "إلى 5 سنوات وغرامة من 200,000 إلى 500,000 دج عن المعالجة دون تصريح مسبق (المادة 56).",
        ),
        refs=_tri(
            "Law 18-07 (Arts. 7, 12–13, 38, 44–45, 56, 67)",
            "Loi 18-07 (Art. 7, 12-13, 38, 44-45, 56, 67)",
            "القانون 18-07 (المواد 7، 12-13، 38، 44-45، 56، 67)",
        ),
        articles=(
            ("18-07", "44"),
            ("18-07", "67"),
            ("18-07", "12-13"),
            ("18-07", "7"),
            ("18-07", "38"),
            ("18-07", "45"),
            ("18-07", "56"),
        ),
        check_must=_CHECK_DATA_TRANSFER_MUST,
        check_if_not=_CHECK_DATA_TRANSFER_IF,
        check_refs=_CHECK_DATA_TRANSFER_REFS,
        check_articles=(("18-07", "44"), ("18-07", "45"), ("18-07", "67")),
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_retention": Duty(
        law_code="18-07",
        topic="data_retention",
        direct=_tri(
            "No specific retention duration is fixed by Law 18-07 or Law 25-11: keep personal data "
            "only as long as needed for the stated purpose, apply appropriate security (Art. 38), "
            "and keep the processing register (Art. 41 bis 2) and automated operations log "
            "(Art. 41 bis 3) available to the ANPDP on request; the security or retention fine is "
            "200,000–500,000 DZD (Art. 65).",
            "Aucune durée de conservation précise n'est fixée par la loi 18-07 ni par la loi 25-11 : "
            "conservez les données personnelles seulement le temps nécessaire à la finalité "
            "déclarée, appliquez des mesures de sécurité appropriées (Art. 38) et tenez le registre "
            "des activités de traitement (Art. 41 bis 2) et le carnet automatisé des opérations de "
            "traitement (Art. 41 bis 3) à disposition de l'ANPDP sur demande ; l'amende pour "
            "manquement à la sécurité ou à la conservation est de 200 000 à 500 000 DZD (Art. 65).",
            "لا يحدد القانون 18-07 ولا القانون 25-11 مدة حفظ محددة للمعطيات الشخصية: احفظ المعطيات "
            "فقط للمدة اللازمة للغرض المصرح به، واتخذ تدابير أمنية ملائمة (المادة 38)، وامسك سجل "
            "أنشطة المعالجة (المادة 41 مكرر 2) وسجل آلي لعمليات المعالجة (المادة 41 مكرر 3) "
            "واتحهما إلى ANPDP عند الطلب؛ وغرامة الإخلال بالأمن أو الحفظ من 200,000 إلى 500,000 "
            "دج (المادة 65).",
        ),
        must=_tri(
            "Keep personal data only as long as needed for the declared purpose, apply appropriate "
            "security measures (Art. 38), keep the processing register (Art. 41 bis 2) and an "
            "automated operations log (Art. 41 bis 3) available to the ANPDP on request, and comply "
            "with the retention limits enforced by the ANPDP (Art. 65).",
            "Conservez les données personnelles seulement le temps nécessaire à la finalité "
            "déclarée, appliquez des mesures de sécurité appropriées (Art. 38), tenez le registre "
            "des activités de traitement (Art. 41 bis 2) et le carnet automatisé des opérations de "
            "traitement (Art. 41 bis 3) à disposition de l'ANPDP sur demande, et respectez les "
            "limites de conservation contrôlées par l'ANPDP (Art. 65).",
            "احفظ المعطيات الشخصية فقط للمدة اللازمة للغرض المصرح به، واتخذ تدابير أمنية ملائمة "
            "(المادة 38)، وامسك سجل أنشطة المعالجة (المادة 41 مكرر 2) وسجل آلي لعمليات المعالجة "
            "(المادة 41 مكرر 3) واتحهما إلى ANPDP عند الطلب، والتزم بحدود الحفظ التي تراقبها ANPDP "
            "(المادة 65).",
        ),
        if_not=_tri(
            "A fine of 200,000–500,000 DZD applies for security or retention breaches (Art. 65); "
            "the processing register and automated operations log must still be kept and made "
            "available to the ANPDP on request (Arts. 41 bis 2 and 41 bis 3).",
            "Une amende de 200 000 à 500 000 DZD s'applique aux manquements à la sécurité ou à la "
            "conservation (Art. 65) ; le registre des activités de traitement et le carnet "
            "automatisé des opérations de traitement doivent rester tenus et disponibles pour "
            "l'ANPDP sur demande (Art. 41 bis 2 et 41 bis 3).",
            "غرامة من 200,000 إلى 500,000 دج عن الإخلال بواجبات الأمن أو الحفظ (المادة 65)؛ ويجب "
            "الاستمرار في مسك سجل أنشطة المعالجة والسجل الآلي لعمليات المعالجة وإتاحتهما إلى "
            "ANPDP عند الطلب (المادتان 41 مكرر 2 و41 مكرر 3).",
        ),
        refs=_tri(
            "Law 18-07 (Arts. 38, 65); Law 25-11 (Arts. 41 bis 2, 41 bis 3)",
            "Loi 18-07 (Art. 38, 65) ; loi 25-11 (Art. 41 bis 2, 41 bis 3)",
            "القانون 18-07 (المواد 38، 65)؛ القانون 25-11 (المواد 41 مكرر 2، 41 مكرر 3)",
        ),
        articles=(
            ("18-07", "38"),
            ("18-07", "65"),
            ("25-11", "41 bis 2"),
            ("25-11", "41 bis 3"),
        ),
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_marketing": Duty(
        law_code="18-07",
        topic="data_marketing",
        direct=_tri(
            "You may send marketing SMS only with the customer's prior consent (opt-in) for "
            "commercial prospecting, and you must respect their right to object at any time "
            "(Art. 36 of Law 18-07).",
            "Vous pouvez envoyer des SMS marketing uniquement avec le consentement préalable du "
            "client (opt-in) pour la prospection commerciale, et vous devez respecter son droit "
            "d'opposition à tout moment (Art. 36 de la loi 18-07).",
            "يمكنك إرسال رسائل تسويقية فقط بموافقة مسبقة من الزبون لأغراض الاستهداف التجاري، ويجب "
            "احترام حقه في الاعتراض في أي وقت (المادة 36 من القانون 18-07).",
        ),
        must=_tri(
            "Get the customer's prior consent (opt-in) for marketing and let them object at any "
            "time (Art. 36), declare the processing to the ANPDP on espace-rt.anpdp.dz before "
            "starting (Arts. 12–13), get explicit consent (Art. 7), apply appropriate security "
            "measures (Art. 38), designate a data protection officer (DPO) and send their contact "
            "details to the ANPDP (Art. 41 bis), and keep a processing register (Art. 41 bis 2) "
            "and an automated operations log (Art. 41 bis 3).",
            "Recueillez le consentement préalable du client (opt-in) pour la prospection et "
            "respectez son droit d'opposition à tout moment (Art. 36), déclarez le traitement à "
            "l'ANPDP sur espace-rt.anpdp.dz avant de commencer (Art. 12-13), recueillez le "
            "consentement explicite (Art. 7), appliquez des mesures de sécurité appropriées "
            "(Art. 38), désignez un délégué à la protection des données (DPO) et communiquez ses "
            "coordonnées à l'ANPDP (Art. 41 bis), et tenez un registre des activités de traitement "
            "(Art. 41 bis 2) et un carnet automatisé des opérations de traitement (Art. 41 bis 3).",
            "احصل على الموافقة المسبقة للزبون لأغراض التسويق واحترم حقه في الاعتراض في أي وقت "
            "(المادة 36)، وصرّح بالمعالجة لدى ANPDP عبر espace-rt.anpdp.dz قبل البدء (المادتان "
            "12-13)، واحصل على موافقة صريحة (المادة 7)، واتخذ تدابير أمنية ملائمة (المادة 38)، "
            "وعيّن مندوباً لحماية المعطيات وأبلغ ANPDP بمعلومات الاتصال به (المادة 41 مكرر)، "
            "وامسك سجل أنشطة المعالجة (المادة 41 مكرر 2) وسجلاً آلياً لعمليات المعالجة (المادة "
            "41 مكرر 3).",
        ),
        if_not=_DATA_PENALTY_IF,
        refs=_tri(
            "Law 18-07 (Arts. 7, 12–13, 36, 38, 55, 56, 65); Law 25-11 (Arts. 41 bis, 41 bis 2, "
            "41 bis 3)",
            "Loi 18-07 (Art. 7, 12-13, 36, 38, 55, 56, 65) ; loi 25-11 (Art. 41 bis, 41 bis 2, "
            "41 bis 3)",
            "القانون 18-07 (المواد 7، 12-13، 36، 38، 55، 56، 65)؛ القانون 25-11 (المواد 41 مكرر، "
            "41 مكرر 2، 41 مكرر 3)",
        ),
        articles=(
            ("18-07", "7"),
            ("18-07", "12-13"),
            ("18-07", "36"),
            ("18-07", "38"),
            ("18-07", "55"),
            ("18-07", "56"),
            ("18-07", "65"),
            ("25-11", "41 bis"),
            ("25-11", "41 bis 2"),
            ("25-11", "41 bis 3"),
        ),
        check_must=_CHECK_DATA_MARKETING_MUST,
        check_if_not=_CHECK_DATA_MARKETING_IF,
        check_refs=_CHECK_DATA_MARKETING_REFS,
        check_articles=(("18-07", "7"), ("18-07", "36"), ("18-07", "55")),
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_penalty_declare": Duty(
        law_code="18-07",
        topic="data_penalty_declare",
        direct=_tri(
            "Processing personal data without the prior declaration or authorization required by Art. 12 "
            "is punishable by imprisonment of 2–5 years and a fine of 200,000–500,000 DZD (Art. 56 of "
            "Law 18-07).",
            "Le traitement de données personnelles sans la déclaration préalable ou l'autorisation "
            "exigée par l'Art. 12 est puni de 2 à 5 ans d'emprisonnement et d'une amende de 200 000 à "
            "500 000 DZD (Art. 56 de la loi 18-07).",
            "معالجة المعطيات الشخصية دون التصريح المسبق أو الترخيص المنصوص عليه في المادة 12 تُعاقب "
            "بالحبس من 2 إلى 5 سنوات وغرامة من 200,000 إلى 500,000 دج (المادة 56 من القانون 18-07).",
        ),
        must=_tri(
            "Declare the processing to the ANPDP on espace-rt.anpdp.dz before starting and keep the "
            "receipt (Arts. 12–13); never make a false declaration.",
            "Déclarez le traitement à l'ANPDP sur espace-rt.anpdp.dz avant de commencer et conservez le "
            "récépissé (Art. 12-13) ; ne faites jamais de fausse déclaration.",
            "صرّح بالمعالجة لدى ANPDP عبر espace-rt.anpdp.dz قبل البدء واحتفظ بالوصل (المادتان 12-13)، "
            "ولا تقدّم تصريحاً كاذباً.",
        ),
        if_not=_tri(
            "Imprisonment of 2–5 years and a fine of 200,000–500,000 DZD (Art. 56); the same penalties "
            "apply to false declarations or continuing after withdrawal of the receipt or authorization.",
            "Emprisonnement de 2 à 5 ans et amende de 200 000 à 500 000 DZD (Art. 56) ; mêmes peines en "
            "cas de déclaration fausse ou de poursuite du traitement après retrait du récépissé ou de "
            "l'autorisation.",
            "الحبس من 2 إلى 5 سنوات وغرامة من 200,000 إلى 500,000 دج (المادة 56)، ونفس العقوبة عند "
            "التصريح الكاذب أو مواصلة المعالجة بعد سحب الوصل أو الترخيص.",
        ),
        refs=_tri(
            "Law 18-07 (Arts. 12–13, 56)",
            "Loi 18-07 (Art. 12-13, 56)",
            "القانون 18-07 (المادتان 12-13 و56)",
        ),
        articles=(("18-07", "56"), ("18-07", "12-13")),
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_penalty_consent": Duty(
        law_code="18-07",
        topic="data_penalty_consent",
        direct=_tri(
            "Processing personal data without explicit consent is punishable by imprisonment of 1–3 "
            "years and a fine of 100,000–300,000 DZD (Art. 55 of Law 18-07).",
            "Le traitement de données personnelles sans consentement explicite est puni de 1 à 3 ans "
            "d'emprisonnement et d'une amende de 100 000 à 300 000 DZD (Art. 55 de la loi 18-07).",
            "معالجة المعطيات الشخصية دون موافقة صريحة تُعاقب بالحبس من 1 إلى 3 سنوات وغرامة من 100,000 "
            "إلى 300,000 دج (المادة 55 من القانون 18-07).",
        ),
        must=_tri(
            "Get explicit consent before processing (Art. 7) and declare the processing to the ANPDP "
            "before starting (Arts. 12–13).",
            "Recueillez le consentement explicite avant le traitement (Art. 7) et déclarez le traitement "
            "à l'ANPDP avant de commencer (Art. 12-13).",
            "احصل على موافقة صريحة قبل المعالجة (المادة 7) وصرّح بالمعالجة لدى ANPDP قبل البدء "
            "(المادتان 12-13).",
        ),
        if_not=_IF_NOT_18_07["consent"],
        refs=_tri(
            "Law 18-07 (Arts. 7, 12–13, 55)",
            "Loi 18-07 (Art. 7, 12-13, 55)",
            "القانون 18-07 (المواد 7، 12-13، 55)",
        ),
        articles=(("18-07", "55"), ("18-07", "7"), ("18-07", "12-13")),
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_penalty_marketing": Duty(
        law_code="18-07",
        topic="data_penalty_marketing",
        direct=_tri(
            "Sending marketing SMS without the customer's prior consent, or despite their "
            "objection, is punishable by imprisonment of 1–3 years and a fine of 100,000–300,000 "
            "DZD (Art. 55 of Law 18-07, violating Arts. 7 and 36).",
            "Envoyer des SMS marketing sans le consentement préalable du client, ou malgré son "
            "opposition, est puni de 1 à 3 ans d'emprisonnement et d'une amende de 100 000 à "
            "300 000 DZD (Art. 55 de la loi 18-07, en violation des Art. 7 et 36).",
            "إرسال رسائل تسويقية دون موافقة مسبقة من الزبون أو رغم اعتراضه يعاقب بالحبس من 1 إلى 3 "
            "سنوات وغرامة من 100,000 إلى 300,000 دج (المادة 55 من القانون 18-07، خرقاً للمادتين 7 "
            "و36).",
        ),
        must=_tri(
            "Get the customer's prior consent and respect their right to object to marketing "
            "(Art. 36), declare the processing to the ANPDP (Arts. 12–13), and apply appropriate "
            "security measures (Art. 38).",
            "Recueillez le consentement préalable du client et respectez son droit d'opposition à "
            "la prospection (Art. 36), déclarez le traitement à l'ANPDP (Art. 12-13) et appliquez "
            "des mesures de sécurité appropriées (Art. 38).",
            "احصل على الموافقة المسبقة للزبون واحترم حقه في الاعتراض على التسويق (المادة 36)، "
            "وصرّح بالمعالجة لدى ANPDP (المادتان 12-13)، واتخذ تدابير أمنية ملائمة (المادة 38).",
        ),
        if_not=_IF_NOT_18_07["consent"],
        refs=_tri(
            "Law 18-07 (Arts. 7, 12–13, 36, 38, 55)",
            "Loi 18-07 (Art. 7, 12-13, 36, 38, 55)",
            "القانون 18-07 (المواد 7، 12-13، 36، 38، 55)",
        ),
        articles=(
            ("18-07", "55"),
            ("18-07", "7"),
            ("18-07", "12-13"),
            ("18-07", "36"),
            ("18-07", "38"),
        ),
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_penalty_transfer": Duty(
        law_code="18-07",
        topic="data_penalty_transfer",
        direct=_tri(
            "Transferring personal data abroad without ANPDP authorization and a sufficient level of "
            "protection is punishable by imprisonment of 1–5 years and a fine of 500,000–1,000,000 DZD "
            "(Art. 67 of Law 18-07, violating Art. 44).",
            "Le transfert de données personnelles à l'étranger sans autorisation de l'ANPDP et sans "
            "niveau de protection suffisant est puni de 1 à 5 ans d'emprisonnement et d'une amende de "
            "500 000 à 1 000 000 DZD (Art. 67 de la loi 18-07, en violation de l'Art. 44).",
            "نقل المعطيات الشخصية إلى الخارج دون ترخيص من ANPDP ومستوى حماية كافٍ يُعاقب بالحبس من 1 "
            "إلى 5 سنوات وغرامة من 500,000 إلى 1,000,000 دج (المادة 67 من القانون 18-07، خرقاً "
            "للمادة 44).",
        ),
        must=_tri(
            "Get the ANPDP's prior authorization before any transfer abroad and ensure a sufficient "
            "level of protection (Arts. 44–45).",
            "Obtenez l'autorisation préalable de l'ANPDP avant tout transfert à l'étranger et assurez "
            "un niveau de protection suffisant (Art. 44-45).",
            "احصل على ترخيص مسبق من ANPDP قبل أي نقل إلى الخارج واضمن مستوى حماية كافياً (المادتان "
            "44-45).",
        ),
        if_not=_IF_NOT_18_07["transfer"],
        refs=_tri(
            "Law 18-07 (Arts. 44–45, 67)",
            "Loi 18-07 (Art. 44-45, 67)",
            "القانون 18-07 (المواد 44-45، 67)",
        ),
        articles=(("18-07", "67"), ("18-07", "44"), ("18-07", "45")),
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_penalty_dpo": Duty(
        law_code="25-11",
        topic="data_penalty_dpo",
        direct=_tri(
            "Law 25-11 states no specific penalty for failing to designate a DPO or keep the processing "
            "register or automated operations log (Arts. 41 bis, 41 bis 2, 41 bis 3).",
            "La loi 25-11 ne prévoit aucune peine spécifique en cas de défaut de désignation d'un DPO ou "
            "de tenue du registre de traitement ou du carnet automatisé des opérations (Art. 41 bis, "
            "41 bis 2, 41 bis 3).",
            "لا ينص القانون 25-11 على عقوبة محددة عند عدم تعيين مندوب لحماية المعطيات أو عدم مسك سجل "
            "المعالجة أو السجل الآلي لعمليات المعالجة (المواد 41 مكرر، 41 مكرر 2، 41 مكرر 3).",
        ),
        must=_DATA_GOV_MUST,
        if_not=_tri(
            "Law 25-11 states no specific penalty for missing these duties; the obligations remain "
            "mandatory and the register and log must be available to the ANPDP on request.",
            "La loi 25-11 ne prévoit aucune peine spécifique pour ces manquements ; les obligations "
            "restent obligatoires et le registre et le carnet doivent être disponibles pour l'ANPDP sur "
            "demande.",
            "لا ينص القانون 25-11 على عقوبة محددة عند الإخلال بهذه الالتزامات؛ وتبقى الالتزامات "
            "إجبارية ويجب إتاحة سجل المعالجة والسجل الآلي لـ ANPDP عند الطلب.",
        ),
        refs=_DPO_REFS,
        articles=_DPO_ARTICLES,
        portals=("https://anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "ecommerce": Duty(
        law_code="18-05",
        topic="ecommerce",
        direct=_tri(
            "Selling online in Algeria requires registration in the commercial or crafts register "
            "(CNRC) and a website or page hosted in Algeria with a .com.dz domain (Arts. 8–9 of Law "
            "18-05).",
            "Vendre en ligne en Algérie exige une immatriculation au registre du commerce ou de "
            "l'artisanat (CNRC) et un site ou une page hébergé en Algérie avec un domaine .com.dz "
            "(Art. 8-9 de la loi 18-05).",
            "البيع عبر الإنترنت في الجزائر يتطلب التسجيل في السجل التجاري أو الحرفي (CNRC) وموقعاً "
            "أو صفحة مستضافة في الجزائر بنطاق .com.dz (المادتان 8-9 من القانون 18-05).",
        ),
        must=DUTIES["18-05"].must,
        if_not=_tri(
            "Unregistered e-commerce leads to systematic suspension of the domain name by the domain "
            "authority on the Ministry of Commerce's decision until regularised (Art. 42); violating "
            "the rules on prohibited sensitive products carries a 500,000–2,000,000 DZD fine, possible "
            "court-ordered site shutdown and commercial-register deregistration (Art. 38); violating "
            "Arts. 11–12 carries a 50,000–500,000 DZD fine and possible suspension of e-payment access "
            "for up to 6 months (Art. 39).",
            "Le commerce électronique non immatriculé entraîne la suspension systématique du nom de "
            "domaine par l'autorité des domaines, sur décision du ministère du Commerce, jusqu'à "
            "régularisation (Art. 42) ; la violation des règles sur les produits sensibles interdits "
            "est punie de 500 000 à 2 000 000 DZD, avec fermeture possible du site et radiation du "
            "registre du commerce (Art. 38) ; la violation des Art. 11-12 est punie de 50 000 à "
            "500 000 DZD, avec suspension possible de l'accès au paiement électronique pour 6 mois au "
            "plus (Art. 39).",
            "المتجر الإلكتروني غير المسجل يؤدي إلى تعليق تسجيل النطاق بشكل منهجي بقرار من وزارة "
            "التجارة إلى غاية تسوية الوضعية (المادة 42)؛ ومخالفة قواعد المواد الحساسة الممنوعة تُعاقب "
            "بغرامة من 500,000 إلى 2,000,000 دج مع احتمال الغلق القضائي للموقع والشطب من السجل "
            "التجاري (المادة 38)؛ ومخالفة المادتين 11 و12 تُعاقب بغرامة من 50,000 إلى 500,000 دج مع "
            "احتمال تعليق الولوج إلى الدفع الإلكتروني لمدة لا تتجاوز 6 أشهر (المادة 39).",
        ),
        refs=_tri(
            "Law 18-05 (Arts. 8–9, 10–12, 38, 39, 42)",
            "Loi 18-05 (Art. 8-9, 10-12, 38, 39, 42)",
            "القانون 18-05 (المواد 8-9، 10-12، 38، 39، 42)",
        ),
        articles=(
            ("18-05", "8"),
            ("18-05", "9"),
            ("18-05", "10-12"),
            ("18-05", "38"),
            ("18-05", "39-41"),
            ("18-05", "42"),
        ),
        portals=("https://sidjilcom.cnrc.dz/", "https://www.joradp.dz/"),
    ),
    "startup_label": Duty(
        law_code="20-254",
        topic="startup_label",
        direct=_tri(
            "Apply online on startup.dz with the full dossier (CNRC extract, NIF, NIS, bylaws, business "
            "plan, CNAS/CASNOS proof) and meet the Art. 11 criteria (Algerian company, at most 8 years "
            "old, innovative, at most 250 employees, majority locally held). The label lasts 4 years, "
            "renewable once, and gives a full exemption from IBS/IRG/IFU (0%) for 4 years, extended by "
            "2 additional years on renewal (up to 6 years total under the 2026 Finance Law), plus a VAT "
            "exemption and a reduced customs duty (commonly 5%) on imported investment equipment.",
            "Déposez en ligne sur startup.dz le dossier complet (extrait CNRC, NIF, NIS, statuts, "
            "business plan, preuves CNAS/CASNOS) et remplissez les critères de l'Art. 11 (société "
            "algérienne, 8 ans au plus, innovante, 250 salariés au maximum, capital majoritairement "
            "local). Le label dure 4 ans, renouvelable une fois, et ouvre une exonération totale "
            "d'IBS/IRG/IFU (0 %) pendant 4 ans, prolongée de 2 ans supplémentaires en cas de "
            "renouvellement (jusqu'à 6 ans au total selon la loi de finances 2026), ainsi qu'une "
            "exonération de TVA et un droit de douane réduit (souvent 5 %) sur les équipements "
            "d'investissement importés.",
            "قدّم طلباً إلكترونياً على startup.dz بملف كامل (مستخرج CNRC، NIF، NIS، القانون الأساسي، "
            "خطة العمل، إثبات CNAS/CASNOS) واستوفِ شروط المادة 11 (شركة خاضعة للقانون الجزائري، عمرها "
            "8 سنوات كحد أقصى، مبتكرة، 250 عاملاً كحد أقصى، وأغلبية محلية في رأس المال). تدوم العلامة "
            "4 سنوات قابلة للتجديد مرة واحدة، وتمنح إعفاء كاملاً من IBS وIRG وIFU بنسبة 0% لمدة 4 "
            "سنوات، يُمدَّد سنتين إضافيتين عند التجديد (حتى 6 سنوات كحد أقصى بموجب قانون المالية "
            "2026)، إضافة إلى الإعفاء من TVA ورسم جمركي مخفض (غالباً 5%) على معدات الاستثمار "
            "المستوردة.",
        ),
        must=DUTIES["20-254"].must,
        if_not=DUTIES["20-254"].if_not,
        refs=_tri(
            "Decree 20-254 (Arts. 11, 12, 14) as amended by Decree 25-311",
            "Décret 20-254 (Art. 11, 12, 14) modifié par le décret 25-311",
            "المرسوم 20-254 (المواد 11، 12، 14) المعدّل بالمرسوم 25-311",
        ),
        articles=(
            ("20-254", "11"),
            ("20-254", "12"),
            ("20-254", "14"),
            ("25-311", "31 bis 2"),
        ),
        portals=("https://startup.dz/", "https://www.joradp.dz/"),
    ),
    "label_deadline": Duty(
        law_code="20-254",
        topic="label_deadline",
        direct=_tri(
            "The National Committee must answer the application within 30 days of a valid online "
            "submission; if documents are missing, the deadline is suspended and you get 15 days to "
            "complete the file (Art. 13 of Decree 20-254).",
            "La commission nationale doit répondre à la demande dans un délai de 30 jours à compter du "
            "dépôt électronique régulier ; en cas de documents manquants, le délai est suspendu et "
            "15 jours sont accordés pour compléter le dossier (Art. 13 du décret 20-254).",
            "ترد اللجنة الوطنية على الطلب خلال 30 يوماً من تاريخ الإيداع الإلكتروني الصحيح، وفي حالة "
            "نقص الوثائق يُعلَّق الأجل وتُمنح مهلة 15 يوماً لاستكمال الملف (المادة 13 من المرسوم "
            "20-254).",
        ),
        must=_tri(
            "File the complete dossier online on startup.dz and complete any missing documents within "
            "15 days of notification (Art. 13).",
            "Déposez le dossier complet en ligne sur startup.dz et complétez les documents manquants "
            "dans les 15 jours suivant la notification (Art. 13).",
            "قدّم الملف الكامل إلكترونياً على startup.dz واستكمل الوثائق الناقصة خلال 15 يوماً من "
            "الإشعار (المادة 13).",
        ),
        if_not=_tri(
            "Art. 13 does not state a specific penalty for this deadline; complete any missing "
            "documents within the 15-day cure period.",
            "L'Art. 13 ne prévoit aucune peine spécifique pour ce délai ; complétez les documents "
            "manquants dans le délai de 15 jours.",
            "لا تنص المادة 13 على عقوبة محددة لهذا الأجل؛ استكمل الوثائق الناقصة خلال مهلة 15 يوماً.",
        ),
        refs=_tri(
            "Decree 20-254 (Art. 13)",
            "Décret 20-254 (Art. 13)",
            "المرسوم 20-254 (المادة 13)",
        ),
        articles=(("20-254", "13"),),
        portals=("https://startup.dz/", "https://www.joradp.dz/"),
    ),
    "scaleup": Duty(
        law_code="25-311",
        topic="scaleup",
        direct=_tri(
            "For the Scale-up label, you need a company under Algerian law with an innovative product "
            "or model, turnover growth of at least 20% over the last 3 years and at least 3% of revenue "
            "or capital invested in R&D (Art. 31 bis 2 of Decree 25-311).",
            "Pour le label Scale-up, il faut une société de droit algérien avec un produit ou un modèle "
            "innovant, une croissance du chiffre d'affaires d'au moins 20 % sur les 3 dernières années "
            "et au moins 3 % du chiffre d'affaires ou du capital investi en R&D (Art. 31 bis 2 du "
            "décret 25-311).",
            "للحصول على علامة Scale-up، يلزمك شركة خاضعة للقانون الجزائري بمنتج أو نموذج مبتكر، ونمو "
            "في رقم الأعمال لا يقل عن 20% خلال آخر 3 سنوات، واستثمار لا يقل عن 3% من رقم الأعمال أو "
            "رأس المال في البحث والتطوير (المادة 31 مكرر 2 من المرسوم 25-311).",
        ),
        must=DUTIES["25-311"].must,
        if_not=DUTIES["25-311"].if_not,
        refs=_tri(
            "Decree 25-311 (Art. 31 bis 2)",
            "Décret 25-311 (Art. 31 bis 2)",
            "المرسوم 25-311 (المادة 31 مكرر 2)",
        ),
        articles=(("25-311", "31 bis 2"),),
        portals=("https://startup.dz/", "https://www.joradp.dz/"),
    ),
    "sas": Duty(
        law_code="22-09",
        topic="sas",
        direct=_tri(
            "You cannot incorporate as SAS directly: Law 22-09 reserves the SAS/SPAS/SPASU form "
            "for companies holding the Startup label, with notarized bylaws and freely set share capital.",
            "Vous ne pouvez pas vous constituer directement en SAS : la loi 22-09 réserve la "
            "forme SAS/SPAS/SPASU aux sociétés titulaires du label Startup, avec des statuts notariés "
            "et un capital librement fixé.",
            "لا يمكنك التأسيس مباشرة كشركة SAS: القانون رقم 22-09 يحصر شكل SAS/SPAS/SPASU في "
            "الشركات الحاصلة على علامة Startup، بقانون أساسي موثق ورأس مال يحدد بحرية.",
        ),
        must=DUTIES["22-09"].must,
        if_not=DUTIES["22-09"].if_not,
        refs=_tri(
            "Law 22-09 (Art. SAS)",
            "Loi 22-09 (Art. SAS)",
            "القانون رقم 22-09 (SAS)",
        ),
        articles=(("22-09", "SAS"),),
        portals=("https://sidjilcom.cnrc.dz/", "https://www.joradp.dz/"),
    ),
    "foreign_owner": Duty(
        law_code="22-18",
        topic="foreign_owner",
        direct=_tri(
            "It depends on the sector: the 2020 Finance Law ended the 51/49 rule for non-strategic "
            "activities and allows up to 100% foreign ownership, while strategic sectors still require "
            "51% Algerian ownership (Investment Law 22-18).",
            "Cela dépend du secteur : la loi de finances 2020 a mis fin à la règle du 51/49 pour les "
            "activités non stratégiques et permet jusqu'à 100 % de détention étrangère, tandis que les "
            "secteurs stratégiques exigent toujours 51 % de détention algérienne (loi d'investissement "
            "22-18).",
            "يتوقف ذلك على القطاع: أنهى قانون المالية 2020 قاعدة 51/49 في الأنشطة غير الاستراتيجية "
            "ويسمح بملكية أجنبية تصل إلى 100%، بينما لا تزال القطاعات الاستراتيجية تشترط 51% ملكية "
            "جزائرية (قانون الاستثمار 22-18).",
        ),
        must=DUTIES["22-18"].must,
        if_not=DUTIES["22-18"].if_not,
        refs=_tri(
            "Investment Law 22-18 (Art. Investment); Finance Law 2020",
            "Loi d'investissement 22-18 (Art. Investment) ; loi de finances 2020",
            "القانون رقم 22-18 (الاستثمار)؛ قانون المالية 2020",
        ),
        articles=(("22-18", "Investment"),),
        portals=("https://aapi.dz/", "https://sidjilcom.cnrc.dz/"),
    ),
    "auto_entrepreneur": Duty(
        law_code="22-23",
        topic="auto_entrepreneur",
        direct=_tri(
            "The Auto-Entrepreneur pays the 0.5% IFU on turnover, capped at 5,000,000 DZD/year, and is "
            "exempt from VAT below that threshold; register free on anae.dz (not CNRC), obtain the "
            "5-year Auto-Entrepreneur card, and switch to a company if you exceed the cap for 3 "
            "consecutive years (Law 22-23).",
            "L'Auto-Entrepreneur paie l'IFU de 0,5 % du chiffre d'affaires, plafonné à 5 000 000 DZD/an, "
            "et est exonéré de TVA sous ce seuil ; inscrivez-vous gratuitement sur anae.dz (pas au "
            "CNRC), obtenez la carte d'Auto-Entrepreneur valable 5 ans et passez en société si vous "
            "dépassez le plafond 3 années de suite (loi 22-23).",
            "المقاول الذاتي (Auto-Entrepreneur) يدفع IFU بنسبة 0.5% من رقم الأعمال، بسقف 5,000,000 دج "
            "سنوياً، ومعفى من TVA تحت هذا السقف؛ سجّل مجاناً على anae.dz (وليس لدى CNRC)، واحصل على "
            "بطاقة المقاول الذاتي لمدة 5 سنوات، وانتقل إلى شركة إذا تجاوزت السقف 3 سنوات متتالية "
            "(القانون 22-23).",
        ),
        must=DUTIES["22-23"].must,
        if_not=DUTIES["22-23"].if_not,
        refs=_tri(
            "Law 22-23 (Art. Auto-Entrepreneur)",
            "Loi 22-23 (Art. Auto-Entrepreneur)",
            "القانون رقم 22-23 (المقاول الذاتي / Auto-Entrepreneur)",
        ),
        articles=(("22-23", "Auto-Entrepreneur"),),
        portals=("https://anae.dz/", "https://www.mfdgi.gov.dz/"),
    ),
    "company_creation": Duty(
        law_code="15-20",
        topic="company_creation",
        direct=_tri(
            "Start by choosing a legal form such as an EURL (sole founder), SARL (several partners) or "
            "SPA, then notarize the bylaws, deposit the freely set share capital in a bank, register "
            "with the CNRC, and obtain the NIF and CNAS/CASNOS registration (Algerian Commercial Code "
            "as amended by Law 15-20).",
            "Commencez par choisir une forme juridique comme l'EURL (fondateur unique), la SARL "
            "(plusieurs associés) ou la SPA, puis notariez les statuts, déposez le capital librement "
            "fixé en banque, immatriculez-vous au CNRC et obtenez le NIF et l'affiliation CNAS/CASNOS "
            "(Code de commerce algérien modifié par la loi 15-20).",
            "ابدأ باختيار الشكل القانوني مثل EURL (مؤسس واحد) أو SARL (عدة شركاء) أو SPA، ثم وثّق "
            "القانون الأساسي، وأودع رأس المال المحدد بحرية في البنك، وسجّل في CNRC، واحصل على NIF "
            "والتسجيل في CNAS/CASNOS (القانون التجاري الجزائري المعدّل بالقانون رقم 15-20).",
        ),
        must=DUTIES["15-20"].must,
        if_not=DUTIES["15-20"].if_not,
        refs=_tri(
            "Algerian Commercial Code (as amended by Law 15-20)",
            "Code de commerce algérien (modifié par la loi 15-20)",
            "القانون التجاري الجزائري (المعدّل بالقانون رقم 15-20)",
        ),
        articles=(),
        portals=("https://sidjilcom.cnrc.dz/", "https://www.joradp.dz/"),
    ),
    "data_deletion": Duty(
        law_code="18-07",
        topic="data_deletion",
        direct=_tri(
            "Not every deletion request is automatic: where processing does not comply with Law "
            "18-07, the controller must update, rectify, erase or lock the data free of charge "
            "within 10 days of notification (Art. 35); the customer may also object for "
            "legitimate reasons (Art. 36) and may withdraw consent at any time (Art. 7).",
            "Toute demande de suppression n'est pas automatique : lorsque le traitement n'est pas "
            "conforme à la loi 18-07, le responsable doit mettre à jour, rectifier, effacer ou "
            "verrouiller les données gratuitement dans un délai de 10 jours suivant la "
            "notification (Art. 35) ; le client peut aussi s'opposer pour des motifs légitimes "
            "(Art. 36) et retirer son consentement à tout moment (Art. 7).",
            "ليس كل طلب حذف تلقائياً: عندما لا تتوافق المعالجة مع القانون 18-07، يجب على المسؤول "
            "عن المعالجة تحديث المعطيات أو تصحيحها أو محوها أو قفلها مجاناً خلال 10 أيام من "
            "الإخطار (المادة 35)؛ ويمكن للزبون أيضاً الاعتراض لأسباب مشروعة (المادة 36) وسحب "
            "موافقته في أي وقت (المادة 7).",
        ),
        must=_tri(
            "Erase or lock the data free of charge within 10 days of the customer's request where "
            "the processing does not comply with Law 18-07 (Art. 35), respect the customer's right "
            "to object for legitimate reasons and to commercial prospecting (Art. 36), and obtain "
            "explicit consent that the customer can withdraw at any time (Art. 7).",
            "Effacez ou verrouillez les données gratuitement dans un délai de 10 jours à compter de "
            "la demande du client lorsque le traitement n'est pas conforme à la loi 18-07 "
            "(Art. 35), respectez son droit d'opposition pour des motifs légitimes et à la "
            "prospection commerciale (Art. 36) et recueillez un consentement explicite qu'il peut "
            "retirer à tout moment (Art. 7).",
            "امحُ المعطيات أو اقفلها مجاناً خلال 10 أيام من طلب الزبون عندما لا تتوافق المعالجة مع "
            "القانون 18-07 (المادة 35)، واحترم حقه في الاعتراض لأسباب مشروعة وعلى الاستهداف "
            "التجاري (المادة 36)، واحصل على موافقة صريحة يمكنه سحبها في أي وقت (المادة 7).",
        ),
        if_not=_tri(
            "Processing personal data without consent or despite the customer's objection for "
            "commercial prospecting or legitimate reasons is punishable by imprisonment of 1–3 "
            "years and a fine of 100,000–300,000 DZD (Art. 55); a refusal or failure to respond to "
            "an Art. 35 request can be brought before the ANPDP, which investigates.",
            "Le traitement de données personnelles sans consentement ou malgré l'opposition du "
            "client pour la prospection commerciale ou pour des motifs légitimes est puni de 1 à 3 "
            "ans d'emprisonnement et d'une amende de 100 000 à 300 000 DZD (Art. 55) ; un refus ou "
            "une absence de réponse à une demande fondée sur l'Art. 35 peut être porté devant "
            "l'ANPDP, qui enquête.",
            "معالجة المعطيات الشخصية دون موافقة أو رغم اعتراض الزبون لأغراض الاستهداف التجاري أو "
            "لأسباب مشروعة تُعاقب بالحبس من 1 إلى 3 سنوات وغرامة من 100,000 إلى 300,000 دج "
            "(المادة 55)؛ ورفض طلباً مؤسساً على المادة 35 أو عدم الرد عليه يمكن أن يُعرض على "
            "ANPDP التي تجري تحقيقاً.",
        ),
        refs=_tri(
            "Law 18-07 (Arts. 7, 35, 36, 55)",
            "Loi 18-07 (Art. 7, 35, 36, 55)",
            "القانون 18-07 (المواد 7، 35، 36، 55)",
        ),
        articles=(
            ("18-07", "35"),
            ("18-07", "36"),
            ("18-07", "7"),
            ("18-07", "55"),
        ),
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_access": Duty(
        law_code="18-07",
        topic="data_access",
        direct=_tri(
            "The data subject has the right to obtain from you, as controller, confirmation of "
            "whether their personal data are processed, the purposes, the categories of data and "
            "the recipients, and an intelligible copy of the processed data and any available "
            "information on their origin (Art. 34 of Law 18-07).",
            "La personne concernée a le droit d'obtenir de vous, responsable du traitement, la "
            "confirmation que ses données personnelles sont ou non traitées, les finalités, les "
            "catégories de données et les destinataires, ainsi qu'une copie intelligible des données "
            "traitées et toute information disponible sur leur origine (Art. 34 de la loi 18-07).",
            "للشخص المعني الحق في الحصول منك بصفتك مسؤولاً عن المعالجة على تأكيد ما إذا كانت "
            "معطياته الشخصية تُعالج أم لا، وعلى غايات المعالجة وفئات المعطيات والمرسل إليهم، وعلى "
            "نسخة مفهومة من المعطيات المعالجة وعلى كل معلومة متاحة عن مصدرها (المادة 34 من القانون "
            "18-07).",
        ),
        must=_tri(
            "Answer the request: confirm whether the data are processed and provide the purposes, "
            "categories, recipients, an intelligible copy of the data and any available information "
            "on its origin (Art. 34); you may ask the ANPDP for response deadlines for legitimate "
            "requests and object to manifestly abusive or repetitive requests, but you bear the "
            "burden of proving that abuse (Art. 34).",
            "Répondez à la demande : confirmez si les données sont traitées et fournissez les "
            "finalités, les catégories, les destinataires, une copie intelligible des données et "
            "toute information disponible sur leur origine (Art. 34) ; vous pouvez demander à "
            "l'ANPDP des délais de réponse pour les demandes légitimes et vous opposer aux demandes "
            "manifestement abusives ou répétitives, mais la charge de la preuve de cet abus vous "
            "incombe (Art. 34).",
            "استجب للطلب: أكّد ما إذا كانت المعطيات تُعالج وقدّم الغايات وفئات المعطيات والمرسل "
            "إليهم ونسخة مفهومة من المعطيات وكل معلومة متاحة عن مصدرها (المادة 34)؛ ويمكنك طلب آجال "
            "استجابة من ANPDP للطلبات المشروعة والاعتراض على الطلبات التعسفية الواضحة أو المتكررة، "
            "لكن عبء إثبات ذلك يقع عليك (المادة 34).",
        ),
        if_not=_tri(
            "Law 18-07 states no specific penalty for refusing an Art. 34 access request; a refusal "
            "or failure to answer can be brought before the ANPDP, which investigates, and other "
            "penalties apply only to their own offences.",
            "La loi 18-07 ne prévoit aucune peine précise en cas de refus d'une demande d'accès "
            "fondée sur l'Art. 34 ; un refus ou une absence de réponse peut être porté devant "
            "l'ANPDP, qui enquête, et les autres peines ne visent que leurs propres infractions.",
            "لا ينص القانون 18-07 على عقوبة محددة عند رفض طلب ولوج مؤسس على المادة 34؛ ويمكن عرض "
            "الرفض أو عدم الرد على ANPDP التي تجري تحقيقاً، أما العقوبات الأخرى فتقصر على مخالفاتها "
            "الخاصة.",
        ),
        refs=_tri(
            "Law 18-07 (Art. 34)",
            "Loi 18-07 (Art. 34)",
            "القانون 18-07 (المادة 34)",
        ),
        articles=(("18-07", "34"),),
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "data_call_recording": Duty(
        law_code="18-07",
        topic="data_call_recording",
        direct=_tri(
            "You may record calls only with the caller's explicit consent and after informing the "
            "caller first (Arts. 7 and 32 of Law 18-07); other rules on recording calls are not "
            "covered here, so get legal advice before recording.",
            "Vous ne pouvez enregistrer des appels qu'avec le consentement explicite de l'appelant "
            "et après l'avoir informé au préalable (Art. 7 et 32 de la loi 18-07) ; les autres "
            "règles sur l'enregistrement des appels ne sont pas couvertes ici, consultez un avocat "
            "avant d'enregistrer.",
            "لا يمكنك تسجيل المكالمات إلا بموافقة صريحة من المتصل وبعد إعلامه أولاً (المادتان 7 "
            "و32 من القانون 18-07)؛ وهناك قواعد أخرى لتسجيل المكالمات غير مشمولة هنا، لذا استشر "
            "محامياً قبل التسجيل.",
        ),
        must=_tri(
            "Inform the caller first, before collecting the data, of the controller's identity, the "
            "purposes, the recipients, the caller's rights and any transfer abroad (Art. 32), "
            "obtain the caller's explicit consent before recording (Art. 7), apply appropriate "
            "security measures (Art. 38), and check the other rules on recording calls with a "
            "lawyer.",
            "Informez l'appelant au préalable, avant de collecter les données, de l'identité du "
            "responsable, des finalités, des destinataires, de ses droits et de tout transfert à "
            "l'étranger (Art. 32), obtenez son consentement explicite avant l'enregistrement "
            "(Art. 7), appliquez des mesures de sécurité appropriées (Art. 38) et vérifiez avec un "
            "avocat les autres règles sur l'enregistrement des appels.",
            "أعلم المتصل أولاً، قبل جمع المعطيات، بهوية المسؤول عن المعالجة والغايات والمرسل "
            "إليهم وحقوقه وأي نقل إلى الخارج (المادة 32)، واحصل على موافقته الصريحة قبل التسجيل "
            "(المادة 7)، واتخذ تدابير أمنية ملائمة (المادة 38)، وتحقق مع محام من القواعد الأخرى "
            "لتسجيل المكالمات.",
        ),
        if_not=_tri(
            "Processing personal data without explicit consent is punishable by imprisonment of 1–3 "
            "years and a fine of 100,000–300,000 DZD (Art. 55); security failures carry a fine of "
            "200,000–500,000 DZD (Art. 65).",
            "Le traitement de données personnelles sans consentement explicite est puni de 1 à 3 "
            "ans d'emprisonnement et d'une amende de 100 000 à 300 000 DZD (Art. 55) ; les "
            "manquements à la sécurité sont passibles d'une amende de 200 000 à 500 000 DZD "
            "(Art. 65).",
            "معالجة المعطيات الشخصية دون موافقة صريحة تُعاقب بالحبس من 1 إلى 3 سنوات وغرامة من "
            "100,000 إلى 300,000 دج (المادة 55)؛ والإخلال بواجبات الأمن يعاقب بغرامة من 200,000 "
            "إلى 500,000 دج (المادة 65).",
        ),
        refs=_tri(
            "Law 18-07 (Arts. 7, 32, 38, 55, 65)",
            "Loi 18-07 (Art. 7, 32, 38, 55, 65)",
            "القانون 18-07 (المواد 7، 32، 38، 55، 65)",
        ),
        articles=(
            ("18-07", "7"),
            ("18-07", "32"),
            ("18-07", "38"),
            ("18-07", "55"),
            ("18-07", "65"),
        ),
        portals=("https://espace-rt.anpdp.dz/", "https://www.joradp.dz/"),
    ),
    "crypto": Duty(
        law_code="25-10",
        topic="crypto",
        direct={key: f"{value}." for key, value in _CRYPTO_BASE.items()},
        must=_tri(
            "Do not issue, buy, sell, use, hold, trade or promote virtual assets, run an exchange "
            "platform or mine crypto under Art. 6 bis of Law 05-01 (inserted by Law 25-10); choose "
            "a lawful activity instead.",
            "N'émettez pas, n'achetez pas, ne vendez pas, n'utilisez pas, ne détenez pas, "
            "n'échangez pas et ne promouvez pas d'actifs virtuels, n'exploitez pas de plateforme "
            "d'échange et ne minez pas de cryptomonnaies au titre de l'Art. 6 bis de la loi 05-01 "
            "(inséré par la loi 25-10) ; choisissez une activité licite.",
            "لا تُصدر الأصول الافتراضية أو تشترها أو تبعها أو تستعملها أو تحوزها أو تتداولها أو "
            "تروّج لها، ولا تنشئ منصة تداول أو تشغّلها أو تستغلها أو تعدّن العملات المشفرة "
            "(المادة 6 مكرر من القانون 05-01، المدرجة بالقانون 25-10)، واختر نشاطاً قانونياً "
            "بديلاً.",
        ),
        if_not=_tri(
            "Breach of Art. 6 bis is punished by imprisonment of 2 months–1 year and/or a fine of "
            "200,000–1,000,000 DZD (Art. 31 bis of Law 05-01, inserted by Law 25-10), without "
            "prejudice to stricter penalties.",
            "La violation de l'Art. 6 bis est punie de 2 mois à 1 an d'emprisonnement et/ou d'une "
            "amende de 200 000 à 1 000 000 DZD (Art. 31 bis de la loi 05-01, inséré par la loi "
            "25-10), sans préjudice de peines plus sévères.",
            "خرق المادة 6 مكرر يعاقب عليه بالحبس من شهرين إلى سنة وغرامة من 200,000 إلى 1,000,000 "
            "دج أو بإحدى هاتين العقوبتين (المادة 31 مكرر من القانون 05-01، المدرجة بالقانون "
            "25-10)، دون الإخلال بالعقوبات الأشد.",
        ),
        refs=_tri(
            "Law 25-10 (Arts. 5, 13); Law 05-01 (Arts. 6 bis, 31 bis)",
            "Loi 25-10 (Art. 5, 13) ; loi 05-01 (Art. 6 bis, 31 bis)",
            "القانون 25-10 (المادتان 5 و13)؛ القانون 05-01 (المادتان 6 مكرر و31 مكرر)",
        ),
        articles=(("25-10", "6 bis"), ("25-10", "31 bis")),
        portals=("https://www.joradp.dz/",),
    ),
    "unknown": Duty(
        law_code="",
        topic="unknown",
        direct={
            "en": (
                "I don't have enough information to answer this. I can only cover these topics: "
                "Startup and Scale-up labels, SAS and company creation, foreign ownership, "
                "Auto-Entrepreneur, e-commerce, personal-data duties (declaration, consent, security, "
                "DPO, retention, marketing, deletion, access requests, call recording), hosting/processor "
                "contracts, cross-border data transfers, breach notification, and crypto/virtual "
                "assets."
            ),
            "fr": (
                "Je n'ai pas assez d'informations pour répondre à cette question. Je peux seulement "
                "couvrir ces sujets : label Startup et Scale-up, SAS et création de société, "
                "propriété étrangère, Auto-Entrepreneur, commerce électronique, obligations de "
                "protection des données (déclaration, consentement, sécurité, DPO, conservation, marketing, "
                "suppression, demandes d'accès, enregistrement des appels), contrats "
                "d'hébergement/sous-traitance, transferts de données transfrontaliers, notification "
                "des violations et crypto-actifs."
            ),
            "ar": (
                "ليست لدي معلومات كافية للإجابة عن هذا السؤال. يمكنني تغطية هذه المواضيع فقط: "
                "علامة Startup و Scale-up، وشركة SAS وتأسيس الشركات، والملكية الأجنبية، والمقاول "
                "الذاتي، والتجارة الإلكترونية، وواجبات حماية المعطيات (التصريح، الموافقة، الأمن، مندوب حماية "
                "المعطيات، الحفظ، التسويق، حذف الحساب، طلبات الولوج، تسجيل المكالمات)، وعقود "
                "الاستضافة/المعالج الفرعي، ونقل المعطيات إلى الخارج، والإخطار بالخرق، والأصول "
                "الافتراضية والعملات المشفرة."
            ),
            "ary-dz": (
                "ما عنديش معلومات كافية باش نجاوب على هاد السؤال. نقدر نغطي غير هاد المواضيع: "
                "علامة Startup و Scale-up، وشركة SAS وتأسيس الشركات، والملكية الأجنبية، والمقاول "
                "الذاتي، والتجارة الإلكترونية، وواجبات حماية المعطيات (التصريح، الموافقة، الأمن، مندوب حماية "
                "المعطيات، الحفظ، التسويق، حذف الحساب، طلبات الولوج، تسجيل المكالمات)، وعقود "
                "الاستضافة/المعالج الفرعي، ونقل المعطيات للخارج، والإخطار بالخرق، والأصول "
                "الافتراضية والعملات المشفرة."
            ),
        },
        must={
            "en": (
                "Pick one of the covered topics above and ask a specific question so I can match it "
                "to a reliable source."
            ),
            "fr": (
                "Choisissez l'un des sujets couverts ci-dessus et posez une question précise pour "
                "que je puisse la relier à une source fiable."
            ),
            "ar": (
                "اختر موضوعاً من المواضيع المشمولة أعلاه واطرح سؤالاً محدداً حتى أتمكن من ربطه "
                "بمصدر موثوق."
            ),
            "ary-dz": (
                "اختار موضوع من القائمة اللي فوق واطرح سؤال محدد باش نقدر نربطو بمصدر موثوق."
            ),
        },
        if_not={
            "en": (
                "No reliable answer can be given until your question matches a covered topic and a "
                "specific source."
            ),
            "fr": (
                "Aucune réponse fiable ne peut être donnée tant que votre question ne correspond "
                "pas à un sujet couvert et à une source précise."
            ),
            "ar": (
                "لا يمكن تقديم جواب موثوق قبل مطابقة سؤالك بموضوع مشمول ومصدر محدد."
            ),
            "ary-dz": (
                "ما نقدرش نعطيك جواب موثوق قبل ما نطابق سؤالك مع موضوع مشمول ومصدر محدد."
            ),
        },
        refs={
            "en": (
                "No specific source was selected for this question; see the covered topics listed "
                "above."
            ),
            "fr": (
                "Aucune source précise n'a été sélectionnée pour cette question ; consultez les "
                "sujets couverts ci-dessus."
            ),
            "ar": (
                "لم يتم اختيار مصدر محدد لهذا السؤال؛ راجع المواضيع المشمولة المذكورة أعلاه."
            ),
            "ary-dz": (
                "ما تخترناش مصدر محدد لهاد السؤال؛ شوف المواضيع المشمولة اللي فوق."
            ),
        },
        articles=(),
        portals=(),
    ),
    "generic": Duty(
        law_code="",
        topic="generic",
        direct=_tri(
            "Please specify your activity and the authority or rule concerned so I can point you to the "
            "exact Algerian provision.",
            "Veuillez préciser votre activité et l'autorité ou la règle concernée afin que je puisse "
            "vous indiquer la disposition algérienne exacte.",
            "يرجى تحديد نشاطك والسلطة أو القاعدة المعنية حتى أتمكن من إرشادك إلى الحكم الجزائري الدقيق.",
        ),
        must=_tri(
            "Describe your activity, your legal form and the authority concerned.",
            "Précisez votre activité, votre forme juridique et l'autorité concernée.",
            "وضّح نشاطك وشكلك القانوني والسلطة المعنية.",
        ),
        if_not=_tri(
            "No specific penalty can be identified without the relevant rule.",
            "Aucune peine spécifique ne peut être identifiée sans la règle applicable.",
            "لا يمكن تحديد عقوبة محددة دون معرفة القاعدة المعنية.",
        ),
        refs=_tri(
            "No specific law or article identified",
            "Aucune loi ni article précis identifié",
            "لم يتم تحديد قانون أو مادة معينة",
        ),
        articles=(),
        portals=("https://startup.dz/", "https://www.joradp.dz/"),
    ),
}

_PENALTY_INTENT_RE = re.compile(
    r"\b(?:penalt(?:y|ies)|fines?|sanctions?|peines?|amendes?)\b|عقوب|غرام",
    re.IGNORECASE,
)

# Term lists support a trailing "*" for stem matching (e.g. "declar*" matches
# "declare", "declaration" and "declarer"). Latin terms are matched on word
# boundaries so "aws" never matches "laws" and "log" never matches "login";
# Arabic terms stay substring-matched because prefixes/suffixes attach to words.
def _term_pattern(term: str) -> str:
    prefix = term.endswith("*")
    core = term[:-1] if prefix else term
    if re.search(r"[\u0600-\u06FF]", core):
        return re.escape(core)
    left = r"(?<![a-z0-9])" if core[0].isalnum() else ""
    if prefix:
        right = r"[a-z0-9]*"
    else:
        right = r"(?![a-z0-9])" if core[-1].isalnum() else ""
    return f"{left}{re.escape(core)}{right}"


def _has_any(query: str, terms: tuple[str, ...]) -> bool:
    if not query or not terms:
        return False
    pattern = "|".join(_term_pattern(term) for term in terms if term)
    return bool(re.search(pattern, query))


_TRANSFER_TERMS = (
    "transfer*", "transfert*", "abroad", "etranger*", "cross-border", "crossborder",
    "aws", "cloud", "gcp", "azure", "firebase", "supabase", "vercel", "netlify",
    "heroku", "digitalocean", "cloudflare", "openai", "anthropic",
    "google analytics", "analytics",
    "foreign ai", "foreign-ai", "ai api", "foreign api", "api etrangere", "api d'ia",
    "ia etrangere", "foreign server", "serveur etranger", "foreign hosting",
    "hebergement etranger", "hosted abroad", "stockage etranger", "cloud etranger",
    "hors du pays", "outside algeria", "سيرفر", "خوادم", "خارج البلاد", "خارج الوطن",
    "نقل", "خارج", "سحاب", "سحابه",
)
_MARKETING_TERMS = (
    "marketing", "prospection", "prospecting", "publicite", "publicitaire",
    "advertising", "newsletter", "sms", "رسايل تسويقيه", "تسويقيه", "تسويق",
    "رسايل", "دعايه", "اعلان", "اعلانات",
)
_RETENTION_TERMS = (
    "retention", "retain*", "conserv*", "duree de conservation",
    "how long", "combien de temps", "storage period", "keep data",
    "keep personal data", "مده حفظ", "مده الحفظ", "حفظ", "فتره الحفظ",
    "مده الاحتفاظ", "الاحتفاظ",
)
# Sensitive personal data under Art. 18 of Law 18-07 (Art. 3 definition):
# health/medical, biometric, genetic, religious, political, trade-union and
# racial/ethnic data. Terms are matched against the normalized query, so Latin
# accents are stripped and Arabic uses ه/ا/ي forms. Broad bare words such as
# "race" or "طبي" (inside "طبيعي") are avoided.
_SENSITIVE_TERMS = (
    # English
    "sensitive data", "sensitive personal data", "special category data",
    "health data", "health information", "health records", "health record",
    "health app", "health application", "medical data", "medical information",
    "medical records", "medical record", "medical history", "medical app",
    "medical application", "patient data", "patient records", "patient record",
    "health condition", "health conditions", "medical condition",
    "medical conditions", "blood type", "blood types", "blood group",
    "blood groups", "blood pressure", "blood test", "blood tests",
    "heart rate", "heart rates", "heartbeat", "heartbeats", "pulse rate",
    "illness", "illnesses", "disease", "diseases", "symptom", "symptoms",
    "biometric", "biometrics", "biometric data", "fingerprint", "fingerprints",
    "facial recognition", "face recognition",
    "genetic data", "genetic", "dna",
    "religion", "religious", "religious beliefs", "political opinion",
    "political opinions", "political beliefs", "political affiliation",
    "racial origin", "ethnic origin", "ethnicity", "racial data", "ethnic data",
    "trade union", "trade-union", "trade union membership", "union membership",
    # French (unaccented)
    "donnees sensibles", "donnees personnelles sensibles",
    "donnees de sante", "donnees medicales", "donnees relatives a la sante",
    "dossier medical", "dossiers medicaux", "application de sante",
    "application medicale", "app de sante", "app medicale",
    "groupe sanguin", "groupes sanguins", "type de sang", "rythme cardiaque",
    "frequence cardiaque", "battements cardiaques", "pouls",
    "maladie", "maladies", "malade", "malades", "dossier des malades",
    "dossiers des malades", "etat de sante", "probleme de sante",
    "problemes de sante",
    "biometrique", "biometriques", "biometrie", "empreinte digitale",
    "empreintes digitales", "reconnaissance faciale",
    "donnees genetiques", "genetique", "adn",
    "religion", "religieux", "religieuse", "convictions religieuses",
    "opinions politiques", "opinion politique", "convictions politiques",
    "origine raciale", "origine ethnique", "racial", "ethnique",
    "appartenance syndicale", "syndical", "syndicale", "syndicat",
    # Arabic (normalized) and Algerian Darija
    "بيانات حساسه", "معطيات حساسه", "البيانات الحساسه", "المعطيات الحساسه",
    "بيانات شخصيه حساسه",
    "بيانات صحيه", "معطيات صحيه", "معلومات صحيه", "تطبيق صحي", "تطبيق للصحه",
    "القطاع الصحي", "المجال الصحي", "الخدمات الصحيه",
    "بيانات طبيه", "معطيات طبيه", "معلومات طبيه", "ملف طبي", "ملفات طبيه",
    "سجل طبي", "سجلات طبيه", "تطبيق طبي", "تطبيقات طبيه", "وصفه طبيه",
    "وصفات طبيه", "تقارير طبيه", "تقرير طبي", "تحاليل طبيه", "شهاده طبيه",
    "شهادات طبيه", "صوره طبيه", "صور طبيه", "مجال طبي", "قطاع طبي",
    "بيانات المرضي", "معطيات المرضي", "ملفات المرضي", "سجلات المرضي",
    "دوسيات المرضي", "دوسي المرضي",
    "فصيله الدم", "فصيله دم", "فصيله دمويه", "فصائل الدم", "زمره الدم",
    "زمره دمويه", "نوع الدم",
    "نبضات القلب", "نبض القلب", "معدل ضربات القلب", "ضربات القلب",
    "دقات القلب", "معدل النبض", "قياس النبض", "نبض",
    "مرض", "امراض", "مريض", "مريضه",
    "حالات صحيه", "حاله صحيه", "مشاكل صحيه", "مشكله صحيه",
    "امراض مزمنه", "مرض مزمن",
    "بيانات بيومتريه", "معطيات بيومتريه", "بيومتري", "بيومتريه", "بصمه",
    "بصمات", "بصمه الاصبع", "بصمه اليد", "التعرف علي الوجه", "تمييز الوجه",
    "بيانات جينيه", "معطيات جينيه", "جيني", "جينيه", "الحمض النووي",
    "الديانه", "الديانات", "معتقدات دينيه", "بيانات دينيه", "انتماء ديني",
    "دينيه",
    "الاراء السياسيه", "الراي السياسي", "انتماء سياسي", "بيانات سياسيه",
    "معطيات سياسيه",
    "الاصل العرقي", "الاصل الاثني", "الاصول العرقيه", "الاصول الاثنيه",
    "العرقيه", "الاثنيه", "الانتماء العرقي", "الانتماء الاثني",
    "بيانات عرقيه", "بيانات اثنيه",
    "الانتماء النقابي", "الانتماءات النقابيه", "العضويه النقابيه",
    "النقابي", "النقابيه", "نقابي", "نقابيه",
)
_CONSENT_TERMS = ("consent*", "موافقه", "prospecting", "استهداف")
_DECLARE_TERMS = (
    "declar*", "authoriz*", "authoris*", "autoris*", "autorisation*",
    "تصريح", "تصرح", "صرح", "نصرح", "ترخيص",
)
_PROTECT_TERMS = (
    "protect*", "proteg*", "secur*", "حمي", "احمي", "نحمي", "حمايه", "امن", "تامين",
)
_DPO_TERMS = (
    "dpo", "data protection officer", "delegue*", "مندوب",
    "processing register", "register of processing", "register of processing activities",
    "registre des activites", "registre de traitement", "registre du traitement",
    "tenue du registre", "tenue d'un registre", "tenue des registres",
    "operations log", "automated operations log", "carnet*",
    "سجل المعالجه", "سجل انشطه المعالجه", "سجل انشطه", "سجلات المعالجه",
)
_DATA_TERMS = (
    "data", "donnees", "personal", "personnelles", "privacy", "vie privee", "anpdp",
    "18-07", "25-11", "database", "base de donnees", "customer", "customers",
    "client", "clients", "phone", "phones", "telephone", "processing", "traitement*",
    "user", "users", "utilisateur*",
    "breach", "leak", "fuite", "معطيات", "بيانات", "شخصيه", "موافقه", "تصريح",
    "تصرح", "صرح", "ترخيص", "معالجه", "تسريب", "تسرب", "خرق", "اختراق", "نقل",
    "سحابه", "سحاب", "تخزين", "نخزن", "زباين", "زبائن", "عملاء", "هاتف", "المستخدم*",
)
_DELETION_TERMS = (
    "delet*", "eras*", "effac*", "supprim*", "right to be forgotten",
    "droit a l'effacement", "droit a l'oubli",
    "حذف", "محو", "امح", "احذف", "مسح البيانات", "الغاء الحساب",
)
_CALL_RECORDING_TERMS = (
    "call recording", "call recordings", "record calls", "recording calls",
    "record phone calls", "recording phone calls", "record a call", "record my calls",
    "record client calls", "record customer calls",
    "enregistrer des appels", "enregistrement des appels", "enregistrement d'appels",
    "enregistrement d'un appel", "enregistrer les appels", "enregistrer mes appels",
    "تسجيل المكالمات", "تسجيل مكالمات", "تسجيل المكالمة", "تسجيل المكالمات الهاتفية",
    "تسجيل المحادثات الهاتفية", "أسجل المكالمات", "اسجل المكالمات",
)
_DATA_ACCESS_TERMS = (
    "right of access", "access request", "access requests", "subject access", "data access",
    "request access", "requests access", "access his", "access her", "access their",
    "access my", "access our", "copy of", "a copy", "copies of", "intelligible copy",
    "droit d'acces", "demande d'acces", "demandes d'acces", "copie de", "une copie",
    "copie des", "copie des donnees", "acces a ses", "acces a mes", "acces aux donnees",
    "نسخه", "نسخ", "حق الولوج", "طلب ولوج", "طلب الوصول", "طلبات الولوج", "الولوج الي",
    "الوصول الي", "الحصول علي نسخه", "نسخه من", "نسخه مفهومه",
)
_HOSTING_CONTRACT_TERMS = (
    "hosting contract", "contract with my hosting", "contract with our hosting",
    "contract with the hosting", "contract with a hosting", "contract with my host",
    "contract with our host", "contract with the company that hosts",
    "company that hosts", "company which hosts", "company hosting",
    "hosts my data", "hosts our data", "hosts the data", "hosting my data",
    "hosting our data", "host my data", "host our data", "hosting the data",
    "my data host", "data hosting company", "web hosting company", "who hosts my data",
    "hosting company", "hosting provider", "hosting service provider",
    "hosting service", "processor contract", "contract with a processor",
    "contract with my processor", "data processing agreement", "processing agreement",
    "subprocessor", "sub-processor",
    "sous-traitant", "contrat d'hebergement", "contrat avec ma societe d'hebergement",
    "contrat avec mon hebergeur", "contrat avec l'hebergeur", "societe d'hebergement",
    "entreprise qui heberge", "societe qui heberge", "qui heberge mes donnees",
    "qui heberge nos donnees", "heberge mes donnees", "heberge nos donnees",
    "hebergeur de mes donnees", "hebergeur de nos donnees", "entreprise d'hebergement",
    "prestataire d'hebergement", "hebergeur",
    "عقد استضافه", "عقد مع شركه الاستضافه", "عقد مع الاستضافه", "شركه الاستضافه",
    "شركه استضافه", "شركات الاستضافه", "شركات استضافه", "مقدم خدمه الاستضافه",
    "مزود الاستضافه", "مزود استضافه", "متعاقد من الباطن",
    "المعالج الفرعي", "عقد معالجه", "عقد معالج",
    "الشركه التي تستضيف", "الشركه اللي تستضيف", "شركه تستضيف", "شركه التي تستضيف",
    "تستضيف بياناتي", "تستضيف معطياتي", "تستضيف بياناتنا", "تستضيف معطياتنا",
    "تستضيف البيانات", "تستضيف المعطيات", "يستضيف بياناتي", "يستضيف معطياتي",
    "يستضيف بياناتنا", "يستضيف معطياتنا", "يستضيف المعطيات",
    "استضافه بياناتي", "استضافه معطياتي", "شركه استضافه بياناتي",
)
_CRYPTO_EXCHANGE_TERMS = (
    "exchange platform", "exchange platforms", "crypto exchange", "exchange startup",
    "open a crypto exchange", "run an exchange", "running an exchange",
    "plateforme d'echange", "plateformes d'echange", "startup d'echange",
    "منصه تداول", "منصات تداول", "منصه لتبادل", "بورصه عملات", "بورصه",
)
_CRYPTO_MINING_TERMS = (
    "mining", "mine", "mined", "mine crypto", "crypto mining", "mining crypto", "miner",
    "minage", "miner de", "تعدين", "تعدين العملات",
)
_CRYPTO_HOLDING_TERMS = (
    "hold", "holding", "detenir", "detention", "keep crypto", "keep bitcoin",
    "store bitcoin", "store crypto", "conservation",
    "حيازه", "احتفاظ", "الاحتفاظ", "يحتفظ", "نحتفظ", "احتفظ", "خزن",
)
_CRYPTO_TRADING_TERMS = (
    "trade", "trading", "buy", "sell", "buying", "selling", "buy bitcoin", "sell bitcoin",
    "buy crypto", "sell crypto", "buy virtual", "sell virtual", "invest", "investing",
    "exchange", "echanger", "negocier", "acheter", "vendre", "investir",
    "تداول", "شراء", "بيع", "استثمار", "اتجار", "متاجره",
)
_CRYPTO_PAYMENT_TERMS = (
    "pay", "payment", "payments", "accept", "accepting", "bitcoin", "crypto payment",
    "wallet", "payer", "paiement", "paiements", "accepter",
    "ادفع", "الدفع", "مدفوعات", "قبول", "نقبل", "اقبل", "بيتكوين", "محفظه",
)
_WITHOUT_TERMS = ("without", "with no", "sans", "دون", "بدون", "بلا", "بغير", "من غير")
_OPTIONAL_TERMS = (
    "optional", "optionnel", "optionnels", "optionnelle", "facultatif", "facultative",
    "not mandatory", "not required", "pas obligatoire", "pas obligatoires",
    "non obligatoire", "اختياري", "اختياريه", "غير الزامي", "ماشي لازم", "ماشي الزامي",
    "ليس الزاميا",
)
_NEED_TERMS = (
    "احتاج", "نحتاج", "تحتاج", "يحتاج", "هل يجب", "يجب", "هل علي", "لازم",
    "الزامي", "اجباري", "ضروري", "هل من الضروري",
)
_PERMISSION_TERMS = (
    "هل يمكنني", "هل يمكن", "هل استطيع", "هل نستطيع", "واش نقدر", "نقدر",
    "هل مسموح", "مسموح", "واش ممكن",
)
_CRYPTO_TERMS = (
    "crypto", "cryptocurrenc*", "bitcoin*", "virtual asset*", "virtual currenc*",
    "digital asset*", "digital currenc*", "crypto asset*", "crypto-asset*",
    "crypto exchange", "crypto mining", "crypto-mining", "exchange platform",
    "mining crypto", "25-10", "05-01", "binance", "coinbase",
    "عملات مشفره", "عمله مشفره", "العملات المشفره", "عمله رقميه", "عملات رقميه",
    "اصول افتراضيه", "الاصول الافتراضيه", "الاصول الرقميه", "منصه تداول",
    "منصات تداول", "تعدين", "بيتكوين", "كريبتو",
)
_ECOMMERCE_TERMS = (
    "e-commerce", "ecommerce", "18-05", ".dz", "com.dz", "online sale", "sell online",
    "selling online", "local hosting", "cnrc", "delivery", "website", "marketplace",
    "online shop", "domain", "domaine", "vente en ligne", "vendre en ligne",
    "livraison", "boutique", "تجاره الكترونيه", "التجاره الالكترونيه",
    "تجاره عبر الانترنت", "التجاره عبر الانترنت", "بيع عبر الانترنت",
    "البيع عبر الانترنت", "بيع على الانترنت", "البيع على الانترنت",
    "بيع فالانترنت", "البيع فالانترنت", "نبيع فالانترنت", "تبيع فالانترنت",
    "بيع في الانترنت", "البيع في الانترنت", "نبيع في الانترنت", "تبيع في الانترنت",
    "بيع ف الانترنت", "نبيع ف الانترنت", "بيع فالنت", "البيع فالنت", "نبيع فالنت",
    "بيع على النت", "البيع على النت", "نبيع على النت", "بيع عبر النت", "البيع عبر النت",
    "نبيع عبر الانترنت", "البيع عبر الانترنت", "نبيع اونلاين", "تبيع اونلاين",
    "بيع اونلاين", "البيع اونلاين", "توصيل",
    "متجر", "نطاق", "اونلاين", "موقع الكتروني", "موقع بيع", "استضافه الموقع",
)
_STARTUP_TERMS = (
    "label", "startup.dz", "20-254", "علامه", "وسم", "موسسه ناشئه",
    "شركه ناشئه", "ستارتاب",
)
_SCALEUP_TERMS = ("scale-up", "scaleup", "scale up", "25-311")
_SAS_RE = re.compile(r"(?<![a-z])(?:sas|spas|spasu|22-09)(?![a-z])")
_FOREIGN_TERMS = (
    "foreign ownership", "foreign owner", "foreign investor", "foreign company",
    "foreigner", "own 100", "detention etrangere", "investissement etranger",
    "actionnaire etranger", "societe etrangere", "proprietaire etranger",
    "100%", "51/49", "51-49", "aapi", "22-18",
    "ملكيه اجنبيه", "مالك اجنبي", "مستثمر اجنبي", "شركه اجنبيه", "استثمار اجنبي",
    "تملك اجنبي", "مساهم اجنبي",
)
_AUTO_TERMS = (
    "auto-entrepreneur", "auto entrepreneur", "autoentrepreneur", "22-23", "anae",
    "freelance", "المقاول الذاتي", "مقاول ذاتي",
)
_TAX_TERMS = (
    "tax", "taxes", "impot", "impots", "fiscal", "fiscale", "dgi", "ifu", "tva",
    "ضريبه", "ضرايب", "ضرائب", "جبايه", "جبائي",
)
_COMPANY_TERMS = (
    "sarl", "eurl", "societe", "company creation", "company formation",
    "create a company", "creating a company", "start a company", "open a company",
    "set up a company", "register a company", "registering a company",
    "company registration", "incorporate", "incorporer", "creer une entreprise",
    "creation d'entreprise", "immatricul*", "notaire", "statuts", "capital social",
    "شركه", "تاسيس", "سجل تجاري", "موثق", "راسمال",
)
_LABEL_DEADLINE_TERMS = (
    "deadline", "delai", "review deadline", "committee must respond", "اجل",
    "رد اللجنه", "اللجنه الوطنيه",
)
_ARTICLE_13_RE = re.compile(r"(?:article|art\.?|الماده)\s*13(?![0-9])")

# Order in which multiple applicable topics are reported (keeps answers readable).
_TOPIC_ORDER = (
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
    "unknown",
    "generic",
)

# Fixed list Gemini may choose from. "generic" is intentionally not routable:
# out-of-scope or unsure questions must select "unknown", never generic advice.
ROUTING_TOPICS: tuple[str, ...] = tuple(t for t in _TOPIC_ORDER if t != "generic")

ROUTING_TOPIC_LABELS: dict[str, str] = {
    "sas": "SAS incorporation (Law 22-09)",
    "foreign_owner": "foreign ownership (Law 22-18)",
    "startup_label": "Startup label and benefits (Decree 20-254 / 25-311)",
    "label_deadline": "Startup label review deadline (Decree 20-254 Art. 13)",
    "scaleup": "Scale-up label (Decree 25-311)",
    "ecommerce": "e-commerce, online selling, hosting and .com.dz (Law 18-05)",
    "auto_entrepreneur": "Auto-Entrepreneur status, IFU and cap (Law 22-23)",
    "data_sensitive": "sensitive personal data (health, biometric, genetic, religious, political, trade-union, racial/ethnic), Art. 18 exceptions and Art. 57 penalty (Law 18-07)",
    "data_db": "general personal-data obligations and customer databases (Law 18-07 / 25-11)",
    "data_consent": "explicit consent for personal-data processing and Art. 7 exceptions (Law 18-07)",
    "data_declare": "declaration or authorization to the ANPDP (Law 18-07 Arts. 12-13)",
    "data_protect": "security and confidentiality of personal data (Law 18-07 Art. 38)",
    "data_dpo": "DPO, processing register and operations log (Law 25-11 Arts. 41 bis+)",
    "hosting_contract": "hosting/processor contract, processor guarantees and security instructions (Law 18-07 Arts. 38-39, 65)",
    "data_transfer": "cross-border data transfer, foreign hosting/cloud/API or Google Analytics (Law 18-07 Arts. 44-45)",
    "data_retention": "data retention duration and duties (no fixed period)",
    "data_marketing": "marketing, commercial prospecting, SMS consent and objection (Art. 36)",
    "data_deletion": "customer/account deletion, erasure or rectification requests (Arts. 35, 36, 7)",
    "data_access": "right of access, copy of personal data, origin and recipients (Law 18-07 Art. 34)",
    "data_call_recording": "recording phone calls with clients, consent and informing the caller (Arts. 7, 32)",
    "data_penalty_declare": "penalty for processing without declaration/authorization (Art. 56)",
    "data_penalty_consent": "penalty for processing without consent (Art. 55)",
    "data_penalty_marketing": "penalty for unlawful marketing/prospecting",
    "data_penalty_transfer": "penalty for unlawful transfer abroad (Art. 67)",
    "data_penalty_dpo": "penalty for missing DPO/registers (Law 25-11 / 18-07)",
    "crypto": "crypto, virtual assets, crypto exchange platforms and mining (Law 25-10 / 05-01)",
    "breach": "personal-data breach, leak or unauthorized access (Law 18-07 Art. 43)",
    "company_creation": "company creation, legal forms, bylaws and CNRC registration (Law 15-20)",
    "unknown": "question unclear, unsure, or not covered by any other topic",
}
# Backwards/forwards-friendly alias used by callers and tests.
TOPIC_DESCRIPTIONS = ROUTING_TOPIC_LABELS

_TOPIC_ALIASES: dict[str, str] = {
    "sensitive": "data_sensitive",
    "sensitive_data": "data_sensitive",
    "sensitive_personal_data": "data_sensitive",
    "special_categories": "data_sensitive",
    "health": "data_sensitive",
    "health_data": "data_sensitive",
    "medical": "data_sensitive",
    "medical_data": "data_sensitive",
    "patient_data": "data_sensitive",
    "biometric": "data_sensitive",
    "biometrics": "data_sensitive",
    "biometric_data": "data_sensitive",
    "genetic_data": "data_sensitive",
    "transfer": "data_transfer",
    "foreign_transfer": "data_transfer",
    "cross_border_transfer": "data_transfer",
    "transfer_abroad": "data_transfer",
    "data_transfer_abroad": "data_transfer",
    "international_transfer": "data_transfer",
    "google_analytics": "data_transfer",
    "firebase": "data_transfer",
    "dpo": "data_dpo",
    "data_protection_officer": "data_dpo",
    "processing_register": "data_dpo",
    "deletion": "data_deletion",
    "data_erasure": "data_deletion",
    "erasure": "data_deletion",
    "right_to_erasure": "data_deletion",
    "delete_account": "data_deletion",
    "account_deletion": "data_deletion",
    "data_access_rights": "data_access",
    "access_rights": "data_access",
    "right_of_access": "data_access",
    "access_request": "data_access",
    "subject_access_request": "data_access",
    "copy_of_data": "data_access",
    "processor": "hosting_contract",
    "processor_contract": "hosting_contract",
    "hosting": "hosting_contract",
    "hosting_provider": "hosting_contract",
    "contract_with_hosting": "hosting_contract",
    "data_processing_agreement": "hosting_contract",
    "dpa": "hosting_contract",
    "call_recording": "data_call_recording",
    "recording_calls": "data_call_recording",
    "recording_phone_calls": "data_call_recording",
    "phone_call_recording": "data_call_recording",
    "crypto_assets": "crypto",
    "crypto_asset": "crypto",
    "virtual_assets": "crypto",
    "virtual_asset": "crypto",
    "cryptocurrency": "crypto",
    "cryptocurrencies": "crypto",
    "crypto_exchange": "crypto",
    "bitcoin": "crypto",
    "consent": "data_consent",
    "data_consent": "data_consent",
    "explicit_consent": "data_consent",
    "consent_exception": "data_consent",
    "consent_exceptions": "data_consent",
    "art7_consent": "data_consent",
    "declaration": "data_declare",
    "data_declaration": "data_declare",
    "anpdp_declaration": "data_declare",
    "security": "data_protect",
    "data_security": "data_protect",
    "protection": "data_protect",
    "data_protection": "data_db",
    "database": "data_db",
    "customer_database": "data_db",
    "retention": "data_retention",
    "data_conservation": "data_retention",
    "marketing": "data_marketing",
    "prospecting": "data_marketing",
    "commercial_prospecting": "data_marketing",
    "sms_marketing": "data_marketing",
    "startup": "startup_label",
    "startup_labeling": "startup_label",
    "scale_up": "scaleup",
    "foreign_ownership": "foreign_owner",
    "foreign_investment": "foreign_owner",
    "company": "company_creation",
    "company_formation": "company_creation",
    "e_commerce": "ecommerce",
    "online_sales": "ecommerce",
    "autoentrepreneur": "auto_entrepreneur",
    "auto": "auto_entrepreneur",
    "data_breach": "breach",
    "breach_notification": "breach",
    "penalty_declaration": "data_penalty_declare",
    "penalty_consent": "data_penalty_consent",
    "penalty_marketing": "data_penalty_marketing",
    "penalty_transfer": "data_penalty_transfer",
    "penalty_dpo": "data_penalty_dpo",
    "generic": "unknown",
    "other": "unknown",
    "unsure": "unknown",
    "not_covered": "unknown",
    "not_sure": "unknown",
    "out_of_scope": "unknown",
    "none": "unknown",
}
_TOPIC_JSON_KEYS = (
    "topics", "topic", "selected_topics", "selected", "choices", "ids",
    "labels", "answers", "answer", "result", "classification", "route", "routes",
)


def _normalize_topic_token(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")


def canonical_topic(value: str) -> str | None:
    """Map a model-provided topic (id or common alias) onto the fixed topic list."""
    if not isinstance(value, str):
        return None
    token = _normalize_topic_token(value)
    if not token:
        return None
    if token == "unknown":
        return "unknown"
    if token in ROUTING_TOPICS:
        return token
    return _TOPIC_ALIASES.get(token)


def _collect_topic_values(value: object) -> list[str]:
    if isinstance(value, str):
        return [part for part in re.split(r"[,;|\n]+", value) if part.strip()]
    if isinstance(value, list):
        out: list[str] = []
        for item in value:
            out.extend(_collect_topic_values(item))
        return out
    if isinstance(value, dict):
        out: list[str] = []
        matched_key = False
        for key in _TOPIC_JSON_KEYS:
            if key in value:
                matched_key = True
                out.extend(_collect_topic_values(value[key]))
        if not matched_key:
            for item in value.values():
                if isinstance(item, (str, list)):
                    out.extend(_collect_topic_values(item))
        return out
    return []


def parse_topic_choice(raw: str) -> list[str] | None:
    """Parse Gemini's JSON topic selection; return None when it is not usable.

    Accepts a JSON object ({"topics": [...]}, {"topic": "..."}) or array, tolerates
    code fences and surrounding text, ignores unrecognised ids and lets an
    explicit "unknown" dominate any mixed selection.
    """
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text).strip()
    parsed: object = None
    try:
        parsed = json.loads(text)
    except Exception:
        match = re.search(r"\{.*\}|\[.*\]", text, re.DOTALL)
        if match:
            try:
                parsed = json.loads(match.group(0))
            except Exception:
                parsed = None
    if parsed is None:
        return None
    values = _collect_topic_values(parsed)
    topics: list[str] = []
    for value in values:
        topic = canonical_topic(value)
        if topic is None:
            continue
        if topic == "unknown":
            return ["unknown"]
        if topic not in topics:
            topics.append(topic)
    return topics or None


def duties_for_topics(
    topics: list[str] | tuple[str, ...] | None,
    limit: int = 5,
) -> list[Duty]:
    """Build duties for an explicit topic selection (unknown always dominates)."""
    selected: list[str] = []
    for raw in topics or ():
        topic = canonical_topic(raw)
        if topic is None:
            continue
        if topic == "unknown":
            return [TOPIC_DUTIES["unknown"]]
        if topic not in selected:
            selected.append(topic)
    selected.sort(
        key=lambda t: _TOPIC_ORDER.index(t) if t in _TOPIC_ORDER else len(_TOPIC_ORDER)
    )
    duties = [TOPIC_DUTIES[t] for t in selected[: max(limit, 1)] if t in TOPIC_DUTIES]
    return duties or [TOPIC_DUTIES["unknown"]]


def _has_retention_intent(query: str) -> bool:
    """Retention intent only counts with data/processing context (not e.g. label duration)."""
    if not _has_any(query, _RETENTION_TERMS):
        return False
    context_terms = _DATA_TERMS + _DPO_TERMS + (
        "processing", "traitement*", "operations", "انشطه", "المعالجه",
    )
    return _has_any(query, context_terms)


def _data_penalty_topic(query: str) -> str:
    """Pick the single offence article matching a penalty question about data processing."""
    if _has_any(query, _SENSITIVE_TERMS):
        return "data_sensitive"
    if _has_any(query, _DPO_TERMS):
        return "data_penalty_dpo"
    if _has_any(query, _TRANSFER_TERMS):
        return "data_penalty_transfer"
    if _has_any(query, _MARKETING_TERMS):
        return "data_penalty_marketing"
    if _has_any(query, _CONSENT_TERMS):
        return "data_penalty_consent"
    return "data_penalty_declare"


_NEED_LATIN_RE = re.compile(
    r"\b(?:do|does)\s+(?:i|we|my|our|a|an|the|this|that|\w+)\s+"
    r"(?:need|have\s+to|require)\b"
    r"|\bmust\s+(?:i|we)\b"
    r"|(?:^|[?:]\s*)(?:is|are)\s+(?:it|this|that|a|an|the|my|our|\w+)\b"
    r"[^?]{0,80}\b(?:required|mandatory|obligatory|needed|compulsory)\b"
    r"|\bai-je\s+besoin\b|\bavons-nous\s+besoin\b|\bdois-je\b|\bdevons-nous\b"
    r"|\best-ce\s+que\s+(?:je|nous|on)\s+dois\b|\bfaut-il\b"
    r"|\b(?:est-ce\s+)?(?:que\s+)?(?:c'est\s+)?"
    r"(?:obligatoire|obligatoires|requis|requise|necessaire)\b"
)
_PERMISSION_LATIN_RE = re.compile(
    r"\bcan\s+(?:i|we|my|our|a|an|the|this|that|\w+)\b"
    r"|\bmay\s+(?:i|we)\b"
    r"|\ballowed\s+to\b|\bam\s+i\s+allowed\b|\bis\s+it\s+allowed\b|\bis\s+it\s+legal\b"
    r"|\bpuis-je\b|\bpouvons-nous\b|\bpeut-on\b|\bpeut-elle\b|\bpeuvent-ils\b"
    r"|\best-ce\s+que\s+(?:je|on|nous)\s+(?:peux|peut|pouvons)\b"
    r"|\b(?:mon|ma|mes|notre|nos|un|une|le|la|les)\s+\w+\s+(?:peut|peuvent)\b"
    r"|\bje\s+peux\b|\bai-je\s+le\s+droit\b|\best-ce\s+autorise\b|\best-ce\s+permis\b"
)
_SAS_LABEL_DIRECT = _tri(
    "You need the Startup label first: Law 22-09 reserves the SAS/SPAS/SPASU form for companies "
    "holding the Startup label, with notarized bylaws and freely set share capital.",
    "Vous devez d'abord obtenir le label Startup : la loi 22-09 réserve la forme SAS/SPAS/SPASU aux "
    "sociétés titulaires du label Startup, avec des statuts notariés et un capital librement fixé.",
    "تحتاج أولاً إلى علامة Startup: القانون رقم 22-09 يحصر شكل SAS/SPAS/SPASU في الشركات الحاصلة "
    "على علامة Startup، بقانون أساسي موثق ورأس مال يحدد بحرية.",
)
_LABEL_REQUIREMENT_TERMS = ("label", "labels", "labelled", "labeled", "علامه", "العلامه")


def classify_question_direction(query: str) -> str:
    """Classify the yes/no direction asked by the question, if any."""
    q = normalize_arabic_and_latin(query or "")
    if not q:
        return "unclear"
    if _has_any(q, _WITHOUT_TERMS):
        return "without"
    if _has_any(q, _OPTIONAL_TERMS):
        return "optional"
    if _has_any(q, _NEED_TERMS) or _NEED_LATIN_RE.search(q):
        return "need"
    if _has_any(q, _PERMISSION_TERMS) or _PERMISSION_LATIN_RE.search(q):
        return "permission"
    return "unclear"


def _sas_label_requirement(query: str) -> bool:
    q = normalize_arabic_and_latin(query or "")
    sas_match = _SAS_RE.search(q)
    if not sas_match:
        return False
    label_positions = [
        m.start()
        for term in _LABEL_REQUIREMENT_TERMS
        for m in re.finditer(_term_pattern(term), q)
    ]
    return bool(label_positions) and min(label_positions) < sas_match.start()


def _crypto_category(query: str) -> str:
    q = normalize_arabic_and_latin(query or "")
    if _has_any(q, _CRYPTO_EXCHANGE_TERMS):
        return "exchange"
    if _has_any(q, _CRYPTO_MINING_TERMS):
        return "mining"
    if _has_any(q, _CRYPTO_HOLDING_TERMS):
        return "holding"
    if _has_any(q, _CRYPTO_TRADING_TERMS):
        return "trading"
    if _has_any(q, _CRYPTO_PAYMENT_TERMS):
        return "payments"
    return "generic"


def direct_text_for_query(duty: Duty, lang: str, query: str = "") -> str:
    """Return the duty's direct line, tailoring crypto text to the question."""
    key = "ar" if lang == "ary-dz" else lang
    if key not in ("en", "fr", "ar"):
        key = "en"
    if duty.topic == "crypto":
        category = _crypto_category(query)
        return f"{_CRYPTO_BASE[key]}{_CRYPTO_TAILS[category][key]}"
    if duty.topic == "sas":
        if classify_question_direction(query) == "need" and _sas_label_requirement(query):
            return _SAS_LABEL_DIRECT[key]
    return duty.direct_text(lang)


def _data_topic(query: str) -> str:
    """Pick the most specific lawful-data obligation topic for a non-penalty question."""
    if _has_any(query, _SENSITIVE_TERMS):
        return "data_sensitive"
    if _has_any(query, _DELETION_TERMS):
        return "data_deletion"
    if _has_any(query, _CALL_RECORDING_TERMS):
        return "data_call_recording"
    if _has_any(query, _TRANSFER_TERMS):
        return "data_transfer"
    if _has_any(query, _DATA_ACCESS_TERMS):
        return "data_access"
    if _has_retention_intent(query):
        return "data_retention"
    if _has_any(query, _MARKETING_TERMS):
        return "data_marketing"
    if _has_any(query, _CONSENT_TERMS):
        return "data_consent"
    if _has_any(query, _DPO_TERMS):
        return "data_dpo"
    if _has_any(query, _PROTECT_TERMS):
        return "data_protect"
    if _has_any(query, _DECLARE_TERMS):
        return "data_declare"
    return "data_db"


def detect_topics(query: str) -> list[str]:
    """Deterministic keyword routing over the fixed topic list.

    Returns ["unknown"] when nothing covered matches; never returns "generic".
    """
    q_raw = normalize_arabic_and_latin(query or "")
    if not q_raw:
        return ["unknown"]
    if is_breach_query(q_raw):
        return ["breach"]
    # Negated phrases ("no accounts", "without user accounts", "sans compte",
    # "بدون حسابات", "nothing about health") must not trigger data obligations.
    q = strip_negated_data(q_raw).strip()
    if not q:
        return ["unknown"]

    crypto_signal = _has_any(q, _CRYPTO_TERMS)
    sensitive_signal = _has_any(q, _SENSITIVE_TERMS)
    deletion_signal = _has_any(q, _DELETION_TERMS)
    call_signal = _has_any(q, _CALL_RECORDING_TERMS)
    transfer_signal = _has_any(q, _TRANSFER_TERMS)
    marketing_signal = _has_any(q, _MARKETING_TERMS)
    consent_signal = _has_any(q, _CONSENT_TERMS)
    dpo_signal = _has_any(q, _DPO_TERMS)
    access_signal = _has_any(q, _DATA_ACCESS_TERMS)
    hosting_contract_signal = _has_any(q, _HOSTING_CONTRACT_TERMS)
    retention_data = _has_retention_intent(q)
    data_signal = (
        _has_any(q, _DATA_TERMS)
        or dpo_signal
        or marketing_signal
        or consent_signal
        or retention_data
        or transfer_signal
        or deletion_signal
        or call_signal
        or access_signal
        or sensitive_signal
    )
    if (
        _PENALTY_INTENT_RE.search(q)
        and data_signal
        and not (
            crypto_signal
            or deletion_signal
            or call_signal
            or access_signal
            or hosting_contract_signal
        )
    ):
        return [_data_penalty_topic(q)]

    topics: list[str] = []

    def add(topic: str) -> None:
        if topic not in topics:
            topics.append(topic)

    if crypto_signal:
        add("crypto")
    if _has_any(q, _FOREIGN_TERMS):
        add("foreign_owner")
    if _SAS_RE.search(q):
        add("sas")
    if _has_any(q, _SCALEUP_TERMS):
        add("scaleup")
    if _has_any(q, _LABEL_DEADLINE_TERMS) and (
        "20-254" in q or _ARTICLE_13_RE.search(q) or _has_any(q, _STARTUP_TERMS)
    ):
        add("label_deadline")
    elif _has_any(q, _STARTUP_TERMS):
        add("startup_label")
    if _has_any(q, _ECOMMERCE_TERMS):
        add("ecommerce")
    if _has_any(q, _AUTO_TERMS):
        add("auto_entrepreneur")
    if hosting_contract_signal and not transfer_signal:
        add("hosting_contract")
    if sensitive_signal:
        add("data_sensitive")

    # Explicit data sub-topics dispatch before the general data_db fallback and
    # before penalty routing so deletion/call-recording/crypto questions keep
    # their own articles.
    if deletion_signal:
        add("data_deletion")
    if call_signal:
        add("data_call_recording")
    if transfer_signal:
        add("data_transfer")
    if access_signal and not (transfer_signal or deletion_signal):
        add("data_access")
    if data_signal and not (
        deletion_signal
        or call_signal
        or transfer_signal
        or access_signal
        or hosting_contract_signal
    ):
        add(_data_topic(q))
    elif sensitive_signal:
        add("data_sensitive")

    if not topics and _has_any(q, _TAX_TERMS):
        add("auto_entrepreneur")
    if not topics and _has_any(q, _COMPANY_TERMS):
        add("company_creation")
    if not topics:
        return ["unknown"]

    topics.sort(
        key=lambda t: _TOPIC_ORDER.index(t) if t in _TOPIC_ORDER else len(_TOPIC_ORDER)
    )
    return topics


def select_duties(
    plan: QueryPlan,
    matched_articles: list[LegalArticle],
    limit: int = 5,
) -> list[Duty]:
    """Pick the topic-based duties for a question (up to `limit` topics).

    Detection is keyword-based on the normalized question so unrelated FTS hits or
    broad domain tags (for example English "startup" in a DPO question) do not add
    laws that are irrelevant to the answer. Unmatched questions select the
    dedicated "unknown" duty (never the old generic database-advice fallback).
    """
    topics = detect_topics(plan.original_query or "")
    return duties_for_topics(topics, limit=limit)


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
