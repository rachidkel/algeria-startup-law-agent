"""Plain-language duties and consequences per Algerian law for the short answer format.

Penalty amounts and terms below follow the official JORADP wording of Law 18-07
(Arts. 55, 56, 65, 66, 67) and Law 18-05 (Arts. 38–42), which were compared with
the official texts. Law 25-11 contains no separate penalty provisions of its own.
Art. 43 is kept scoped to its actual addressees: service providers on public
electronic communications networks open to the public.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from .arabic_nlp import normalize_arabic_and_latin
from .article_store import LegalArticle
from .query_planner import QueryPlan, is_breach_query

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

# Normalized keyword sets used to pick the tailored 18-07 consequence (order matters).
_TRANSFER_KEYWORDS = (
    "transfer", "transfert", "abroad", "etranger", "cross-border", "crossborder",
    "aws", "cloud", "gcp", "azure", "نقل", "خارج", "سحاب", "سحابه",
)
_CONSENT_KEYWORDS = ("consent", "consentement", "موافقه", "موافقة", "prospecting", "استهداف")
_DECLARATION_KEYWORDS = (
    "declar", "authorization", "autorisation", "تصريح", "ترخيص", "تصرح",
)

# Priority order when several laws apply: data + e-commerce are the most common startup risks.
_PRIORITY = ("18-07", "18-05", "20-254", "22-09", "22-18", "22-23", "15-20", "25-311", "25-11")


def _duty_18_07_variant(query_norm: str) -> str | None:
    if is_breach_query(query_norm):
        return "breach"
    if any(k in query_norm for k in _TRANSFER_KEYWORDS):
        return "transfer"
    if any(k in query_norm for k in _CONSENT_KEYWORDS):
        return "consent"
    if any(k in query_norm for k in _DECLARATION_KEYWORDS):
        return "declaration"
    return None


def select_duties(
    plan: QueryPlan,
    matched_articles: list[LegalArticle],
    limit: int = 1,
) -> list[Duty]:
    """Pick the most relevant duties for a question (max `limit` laws).

    Domain/keyword routing is preferred over raw FTS article hits, because the FTS
    layer often returns loosely related laws that would add noise to the short answer.
    """
    query = normalize_arabic_and_latin(plan.original_query or "")
    domains = set(plan.all_domains)
    codes: list[str] = []

    def add(code: str) -> None:
        if code in DUTIES and code not in codes:
            codes.append(code)

    if "data_protection" in domains or any(
        k in query
        for k in (
            "anpdp", "aws", "cloud", "database", "personal data", "donnees", "معطيات",
            "بيانات", "dpo", "breach", "privacy", "vie privee", "consent", "consentement",
            "declar", "تصريح", "ترخيص", "موافقه", "نقل", "خرق",
        )
    ):
        add("18-07")
    if "ecommerce_digital" in domains or any(
        k in query
        for k in (
            "ecommerce", "e-commerce", "18-05", ".dz", "com.dz", "online sale",
            "local hosting", "hosting", "تجاره", "موقع", "استضافه", "نطاق", "بيع",
        )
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
    if any(
        k in query
        for k in (
            "25-11", "dpo", "data breach", "45 bis", "registre", "سجل", "سجلات",
            "5 jours", "5 days", "5 ايام",
        )
    ):
        add("25-11")

    if not codes:
        for art in matched_articles:
            add(art.law_code)

    codes.sort(key=lambda c: _PRIORITY.index(c) if c in _PRIORITY else len(_PRIORITY))
    selected: list[Duty] = []
    for code in codes[:limit]:
        duty = DUTIES[code]
        if code == "18-07":
            variant = _duty_18_07_variant(query)
            if variant == "breach":
                duty = replace(duty, must=_MUST_18_07_BREACH, if_not=_IF_NOT_18_07["breach"])
            elif variant is not None:
                duty = replace(duty, if_not=_IF_NOT_18_07[variant])
        selected.append(duty)
    return selected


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
