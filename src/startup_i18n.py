"""Localized strings for the "Check my startup" mode (en, fr, ar, ary-dz).

Every user-facing sentence shown by the checkup flow lives here so the four
supported languages stay in sync. Checklist duties, risks and sources are NOT
stored here: they always come from the curated records in ``obligations.py``.
"""

from __future__ import annotations

LANGS: tuple[str, ...] = ("en", "fr", "ar", "ary-dz")
AR_LANGS: tuple[str, ...] = ("ar", "ary-dz")


def _t(en: str, fr: str, ar: str, ary: str) -> dict[str, str]:
    return {"en": en, "fr": fr, "ar": ar, "ary-dz": ary}


BETA_LABELS: dict[str, str] = {
    "en": "Beta - not legal advice",
    "fr": "Bêta - pas un avis juridique",
    "ar": "نسخة تجريبية - ليست استشارة قانونية",
    "ary-dz": "نسخة تجريبية - ماشي استشارة قانونية",
}

STRINGS: dict[str, dict[str, str]] = {
    "title": _t(
        "Check my startup",
        "Vérifier ma startup",
        "افحص مشروعي الناشئ",
        "افحص الستارتاب تاعي",
    ),
    "open": _t(
        "Check my startup",
        "Vérifier ma startup",
        "افحص مشروعي الناشئ",
        "افحص الستارتاب تاعي",
    ),
    "close": _t("Close", "Fermer", "إغلاق", "سدّ"),
    "intro": _t(
        "Describe your business in one or two sentences. I will ask only the missing details, one at a time, then build a legal checklist from the official texts.",
        "Décrivez votre activité en une ou deux phrases. Je poserai uniquement les questions manquantes, une par une, puis je construirai une liste de vérification juridique à partir des textes officiels.",
        "صف نشاطك في جملة أو جملتين. سأطرح فقط الأسئلة الناقصة، سؤالاً واحداً في كل مرة، ثم أبني قائمة تحقق قانونية من النصوص الرسمية.",
        "وصف النشاط تاعك في جملة ولا جوج. نسقساك غير على الحوايج الناقصة، سؤال واحد في كل مرة، ومن بعد نبني ليك قائمة تحقق قانونية من النصوص الرسمية.",
    ),
    "placeholder": _t(
        "Example: I sell clothes online and store customer orders and phone numbers on AWS...",
        "Exemple : je vends des vêtements en ligne et je stocke les commandes et numéros de téléphone des clients sur AWS...",
        "مثال: أبيع ملابس عبر الإنترنت وأخزّن طلبات الزبائن وأرقام هواتفهم على AWS...",
        "مثال: نبيع حوايج أونلاين ونخزّن الطلبات وأرقام تيليفون الزبائن على AWS...",
    ),
    "start": _t("Start the check", "Commencer", "ابدأ الفحص", "ابدا الفحص"),
    "privacy": _t(
        "Do not enter your name or contact details. Your description and answers stay in this browser session's memory only and are not saved.",
        "N’entrez ni nom ni coordonnées. Votre description et vos réponses restent uniquement dans la mémoire de cette session de navigateur et ne sont pas enregistrées.",
        "لا تُدخل اسمك أو بيانات اتصالك. يبقى وصفك وأجوبتك في ذاكرة جلسة المتصفح هذه فقط ولا يتم حفظها.",
        "ما تدخلش سميتك ولا معلومات الاتصال تاعك. الوصف والأجوبة تاعك يبقاو غير في ذاكرة الجلسة هادي وما يتسجّلوش.",
    ),
    "fallback_notice": _t(
        "The live AI is unavailable, so I am using the fixed questionnaire.",
        "L’IA en direct est indisponible, j’utilise donc le questionnaire fixe.",
        "الذكاء الاصطناعي المباشر غير متاح، لذلك أستخدم الاستبيان الثابت.",
        "الذكاء الاصطناعي المباشر ما راهوش متاح، على هذا نستعمل الاستبيان الثابت.",
    ),
    "step_title": _t(
        "What the agent did",
        "Ce que l’agent a fait",
        "ما فعله الوكيل",
        "واش دار الوكيل",
    ),
    "answer_placeholder": _t(
        "Type your answer or pick a button",
        "Écrivez votre réponse ou choisissez un bouton",
        "اكتب جوابك أو اختر زراً",
        "اكتب جوابك ولا اختار زر",
    ),
    "answer_send": _t("Send answer", "Envoyer la réponse", "إرسال الجواب", "صيفط الجواب"),
    "skip": _t("Skip this question", "Passer cette question", "تخطَّ هذا السؤال", "تعدّى هذا السؤال"),
    "build_now": _t(
        "Build my checklist now",
        "Construire ma liste maintenant",
        "ابنِ قائمتي الآن",
        "ابني القائمة تاعي دوكا",
    ),
    "restart": _t("Start over", "Recommencer", "ابدأ من جديد", "ابدا من جديد"),
    "question_progress": _t(
        "One question at a time",
        "Une question à la fois",
        "سؤال واحد في كل مرة",
        "سؤال واحد في كل مرة",
    ),
    "not_answered": _t(
        "Not answered (unknown, not “no”)",
        "Sans réponse (inconnu, pas « non »)",
        "لم يُجب (غير معروف، وليس «لا»)",
        "ما جاوبش (مجهول، ماشي «لا»)",
    ),
    "why_applies": _t(
        "Because you answered — {fact}: {answer}.",
        "Parce que vous avez répondu — {fact} : {answer}.",
        "لأنك أجبت — {fact}: {answer}.",
        "على خاطر جاوبت — {fact}: {answer}.",
    ),
    "why_maybe": _t(
        "This may apply because your answer is missing or unclear — {fact}: {answer}. A missing answer is never treated as “no”, so ask a lawyer.",
        "Cela peut s’appliquer car votre réponse est absente ou incertaine — {fact} : {answer}. Une réponse absente n’est jamais traitée comme « non » ; demandez à un avocat.",
        "قد ينطبق هذا لأن جوابك ناقص أو غير واضح — {fact}: {answer}. الجواب الناقص لا يُعتبر أبداً «لا»، لذلك استشر محامياً.",
        "يمكن ينطبق هذا على خاطر جوابك ناقص ولا ما واضحش — {fact}: {answer}. الجواب الناقص عمره ما يتحسب «لا»، على هذا شاور محامي.",
    ),
    "why_maybe_choice": _t(
        "This may apply depending on your choice — {fact}: {answer}. Ask a lawyer.",
        "Cela peut s’appliquer selon votre choix — {fact} : {answer}. Demandez à un avocat.",
        "قد ينطبق هذا حسب اختيارك — {fact}: {answer}. استشر محامياً.",
        "يمكن ينطبق هذا على حساب اختيارك — {fact}: {answer}. شاور محامي.",
    ),
    "why_not_covered": _t(
        "Not covered for you because of your answer — {fact}: {answer}.",
        "Non concerné dans votre cas d’après votre réponse — {fact} : {answer}.",
        "غير مشمول في حالتك حسب جوابك — {fact}: {answer}.",
        "ماشي داخل في حالتك على حساب جوابك — {fact}: {answer}.",
    ),
    "why_sensitive_mixed": _t(
        "Your answer lists several kinds of data — {fact}: {answer}. Some may be sensitive (health, biometrics, genetic, religion, political opinions, trade union, racial/ethnic origin); processing sensitive data is prohibited unless an Art. 18 exception applies, so ask a lawyer before collecting it.",
        "Votre réponse cite plusieurs types de données — {fact} : {answer}. Certaines peuvent être sensibles (santé, biométrie, génétique, religion, opinions politiques, appartenance syndicale, origine raciale/ethnique) ; le traitement des données sensibles est interdit sauf exception de l’Art. 18, demandez donc à un avocat avant de les collecter.",
        "جوابك يذكر عدة أنواع من المعطيات — {fact}: {answer}. قد يكون بعضها حساساً (الصحة، البصمات، الجينات، الدين، الآراء السياسية، الانتماء النقابي، الأصل العرقي/الإثني)؛ معالجة المعطيات الحساسة محظورة إلا إذا انطبق استثناء من المادة 18، لذلك استشر محامياً قبل جمعها.",
        "جوابك يذكر بزاف من الأنواع تاع المعطيات — {fact}: {answer}. يمكن بعضها حساس (الصحة، البصمات، الجينات، الدين، الآراء السياسية، الانتماء النقابي، الأصل العرقي/الإثني)؛ معالجة المعطيات الحساسة محظورة إلا إذا انطبق استثناء من المادة 18، على هذا شاور محامي قبل ما تجمعها.",
    ),
    "why_sensitive_maybe": _t(
        "This may apply because your answer is missing or unclear — {fact}: {answer}. A missing answer is never treated as “no”. If any data is sensitive (health, biometrics, genetic, religion, political opinions, trade union, racial/ethnic origin), processing is prohibited unless an Art. 18 exception applies; ask a lawyer before collecting it.",
        "Cela peut s’appliquer car votre réponse est absente ou incertaine — {fact} : {answer}. Une réponse absente n’est jamais traitée comme « non ». Si des données sont sensibles (santé, biométrie, génétique, religion, opinions politiques, appartenance syndicale, origine raciale/ethnique), leur traitement est interdit sauf exception de l’Art. 18 ; demandez à un avocat avant de les collecter.",
        "قد ينطبق هذا لأن جوابك ناقص أو غير واضح — {fact}: {answer}. الجواب الناقص لا يُعتبر أبداً «لا». إذا كانت أي معطيات حساسة (الصحة، البصمات، الجينات، الدين، الآراء السياسية، الانتماء النقابي، الأصل العرقي/الإثني)، فمعالجتها محظورة إلا إذا انطبق استثناء من المادة 18؛ استشر محامياً قبل جمعها.",
        "يمكن ينطبق هذا على خاطر جوابك ناقص ولا ما واضحش — {fact}: {answer}. الجواب الناقص عمره ما يتحسب «لا». إذا كاين معطيات حساسة (الصحة، البصمات، الجينات، الدين، الآراء السياسية، الانتماء النقابي، الأصل العرقي/الإثني)، معالجتها محظورة إلا إذا انطبق استثناء من المادة 18؛ شاور محامي قبل ما تجمعها.",
    ),
    "why_label_intent": _t(
        "You mentioned the Startup label or SAS in your description.",
        "Vous avez mentionné le label Startup ou la SAS dans votre description.",
        "ذكرت وسم Startup أو SAS في وصفك.",
        "ذكرت وسم Startup ولا SAS في الوصف تاعك.",
    ),
    "why_crypto_priority": _t(
        "Your business is crypto or virtual assets, and Law 25-10 bans that activity, so this checklist focuses on that ban.",
        "Votre activité porte sur les crypto-actifs, que la loi 25-10 interdit ; cette liste se concentre donc sur cette interdiction.",
        "نشاطك يتعلق بالعملات الرقمية التي يحظرها القانون 25-10، لذلك تركّز هذه القائمة على هذا الحظر.",
        "نشاطك على العملات الرقمية اللي يحظرها القانون 25-10، على هذا القائمة تركّز على الحظر هذا.",
    ),
    "not_covered_what": _t(
        "No action is required under this topic for the business you described.",
        "Aucune action n’est requise sur ce sujet pour l’activité que vous avez décrite.",
        "لا يوجد إجراء مطلوب في هذا الموضوع بالنسبة للنشاط الذي وصفته.",
        "ما كاين حتى إجراء مطلوب في الموضوع هذا على النشاط اللي وصفته.",
    ),
    "not_covered_risk": _t(
        "Not assessed as applicable from your answers.",
        "Non évalué comme applicable d’après vos réponses.",
        "لم يُقيَّم كمنطبق بناءً على أجوبتك.",
        "ما تّقيّمش كمنطبق على حساب أجوبتك.",
    ),
    "group_online": _t(
        "Online selling",
        "Vente en ligne",
        "البيع عبر الإنترنت",
        "البيع أونلاين",
    ),
    "group_company": _t(
        "Company and formalities",
        "Société et formalités",
        "الشركة والإجراءات",
        "الشركة والإجراءات",
    ),
    "group_data": _t(
        "Personal data",
        "Données personnelles",
        "المعطيات الشخصية",
        "المعطيات الشخصية",
    ),
    "group_crypto": _t(
        "Crypto rules",
        "Règles crypto",
        "قواعد العملات الرقمية",
        "قواعد العملات الرقمية",
    ),
    "checklist_intro": _t(
        "Here is your checklist, built in code from the official texts. Applies to you: {applies}. May apply — ask a lawyer: {maybe}. Not covered: {not_covered}.",
        "Voici votre liste, construite par le code à partir des textes officiels. S’applique à vous : {applies}. Peut s’appliquer — demandez à un avocat : {maybe}. Non concerné : {not_covered}.",
        "هذه قائمتك، بُنيت برمجياً من النصوص الرسمية. تنطبق عليك: {applies}. قد تنطبق — استشر محامياً: {maybe}. غير مشمولة: {not_covered}.",
        "هادي القائمة تاعك، تبنات بالكود من النصوص الرسمية. تنطبق عليك: {applies}. يمكن تنطبق — شاور محامي: {maybe}. ماشي مشمولة: {not_covered}.",
    ),
    "checklist_facts": _t(
        "What you told us",
        "Ce que vous nous avez dit",
        "ما أخبرتنا به",
        "واش قلتلنا",
    ),
    "section_applies": _t("Applies to you", "S’applique à vous", "تنطبق عليك", "تنطبق عليك"),
    "section_may_apply": _t(
        "May apply — ask a lawyer",
        "Peut s’appliquer — demandez à un avocat",
        "قد تنطبق — استشر محامياً",
        "يمكن تنطبق — شاور محامي",
    ),
    "section_not_covered": _t("Not covered", "Non concerné", "غير مشمولة", "ماشي مشمولة"),
    "what": _t("What to do", "Ce que vous devez faire", "ما يجب عليك فعله", "واش لازم تدير"),
    "why": _t("Why it applies to you", "Pourquoi cela s’applique à vous", "لماذا تنطبق عليك", "علاش تنطبق عليك"),
    "risk": _t("If you don't", "Si vous ne le faites pas", "إذا لم تفعل", "إذا ما درتوش"),
    "source": _t("Source", "Source", "المصدر", "المصدر"),
    "final_disclaimer": _t(
        "This is general information from the local legal corpus, not legal advice. Verify the current official text on JORADP or the official portal, and ask a lawyer before acting.",
        "Ce sont des informations générales issues du corpus juridique local, pas un avis juridique. Vérifiez le texte officiel en vigueur sur JORADP ou le portail officiel, et consultez un avocat avant d’agir.",
        "هذه معلومات عامة من المدونة القانونية المحلية وليست استشارة قانونية. تحقّق من النص الرسمي الساري على JORADP أو البوابة الرسمية، واستشر محامياً قبل التصرف.",
        "هادي معلومات عامة من المدونة القانونية المحلية وماشي استشارة قانونية. تحقّق من النص الرسمي الساري في JORADP ولا البوابة الرسمية، وشاور محامي قبل ما تدير أي حاجة.",
    ),
    "out_of_scope": _t(
        "I can only check Algerian startup, e-commerce and personal-data rules. This description looks outside that scope, so I cannot build a checklist for it. You can describe your business differently or ask a normal question.",
        "Je vérifie uniquement les règles algériennes sur les startups, le e-commerce et les données personnelles. Cette description semble hors de ce champ ; je ne peux donc pas construire de liste. Vous pouvez décrire votre activité autrement ou poser une question normale.",
        "أفحص فقط قواعد الشركات الناشئة والتجارة الإلكترونية والمعطيات الشخصية في الجزائر. يبدو أن هذا الوصف خارج هذا النطاق، لذلك لا أستطيع بناء قائمة له. يمكنك وصف نشاطك بطريقة أخرى أو طرح سؤال عادي.",
        "نفحص غير قواعد الستارتاب والتجارة الإلكترونية والمعطيات الشخصية في الجزائر. الوصف هذا يبان خارج النطاق، على هذا ما نقدرش نبني ليه قائمة. تقدر توصف نشاطك بطريقة أخرى ولا تسقسي سؤال عادي.",
    ),
    "question_preamble": _t(
        "Thanks. I need one detail to build your checklist.",
        "Merci. Il me manque un détail pour construire votre liste.",
        "شكراً. أحتاج تفصيلاً واحداً لبناء قائمتك.",
        "شكراً. نحتاج تفصيل واحد باش نبني القائمة تاعك.",
    ),
    "confirm_prompt": _t(
        "You sounded unsure, so please confirm. Choose the answer that fits, or choose “Not sure” if you still don’t know.",
        "Votre réponse semblait hésitante ; merci de confirmer. Choisissez la réponse qui convient, ou « Pas sûr » si vous ne savez toujours pas.",
        "يبدو أن جوابك غير متأكد، لذا يُرجى التأكيد. اختر الجواب المناسب، أو «لست متأكداً» إذا كنت ما زلت لا تعرف.",
        "جوابك بانك ماشي متأكد، على هذا أكّد معانا. اختر الجواب اللي يوافقك، ولا «ماشي متأكد» إذا ما زلت ما تعرفش.",
    ),
    "answer_recap": _t(
        "Noted: {fact} — {answer}.",
        "Noté : {fact} — {answer}.",
        "تم التسجيل: {fact} — {answer}.",
        "تسجّل: {fact} — {answer}.",
    ),
    "error_generic": _t(
        "The check could not continue. Please try again.",
        "La vérification n’a pas pu continuer. Veuillez réessayer.",
        "تعذّر متابعة الفحص. حاول مرة أخرى.",
        "ما قدرناش نكملو الفحص. عاود جرّب.",
    ),
    "step_reading": _t(
        "Reading your description.",
        "Lecture de votre description.",
        "قراءة وصفك.",
        "قراءة الوصف تاعك.",
    ),
    "step_lookup": _t(
        "Checking the rules on: {topic}.",
        "Vérification des règles sur : {topic}.",
        "التحقق من القواعد المتعلقة بـ: {topic}.",
        "نتحققو من القواعد على: {topic}.",
    ),
    "step_asking": _t(
        "Asking you one question: {topic}.",
        "Je vous pose une question : {topic}.",
        "أطرح عليك سؤالاً واحداً: {topic}.",
        "نسقسيك سؤال واحد: {topic}.",
    ),
    "step_confirm": _t(
        "Checking that answer with you: {topic}.",
        "Je vérifie cette réponse avec vous : {topic}.",
        "أتحقق معك من هذا الجواب: {topic}.",
        "نتأكد معاك من الجواب هذا: {topic}.",
    ),
    "step_answered": _t(
        "Noted your answer on: {topic}.",
        "Réponse enregistrée sur : {topic}.",
        "تم تسجيل جوابك حول: {topic}.",
        "تسجّل جوابك على: {topic}.",
    ),
    "step_skipped": _t(
        "You skipped this question; it stays unknown, not “no”.",
        "Vous avez passé cette question ; elle reste inconnue, pas « non ».",
        "تخطّيت هذا السؤال؛ يبقى غير معروف، وليس «لا».",
        "تعدّيت السؤال هذا؛ يبقى مجهول، ماشي «لا».",
    ),
    "step_building": _t(
        "Building your checklist from the local legal texts.",
        "Construction de votre liste à partir des textes juridiques locaux.",
        "بناء قائمتك من النصوص القانونية المحلية.",
        "نبنيو القائمة تاعك من النصوص القانونية المحلية.",
    ),
    "step_build_now": _t(
        "You asked to build the checklist now.",
        "Vous avez demandé de construire la liste maintenant.",
        "طلبت بناء القائمة الآن.",
        "طلبت تبني القائمة دوكا.",
    ),
    "step_out_of_scope": _t(
        "Checking whether this business is covered.",
        "Vérification de la couverture de cette activité.",
        "التحقق مما إذا كان هذا النشاط مشمولاً.",
        "نتحققو واش النشاط هذا داخل في النطاق.",
    ),
    "step_fallback": _t(
        "Live AI is unavailable, so I am switching to the fixed questionnaire.",
        "L’IA en direct est indisponible, je passe au questionnaire fixe.",
        "الذكاء الاصطناعي المباشر غير متاح، لذلك أنتقل إلى الاستبيان الثابت.",
        "الذكاء الاصطناعي المباشر ما راهوش متاح، على هذا نروحو للاستبيان الثابت.",
    ),
    "step_limit": _t(
        "Step limit reached, so I am building the checklist with what I have.",
        "Limite d’étapes atteinte : je construis la liste avec les informations disponibles.",
        "تم بلوغ حد الخطوات، لذلك أبني القائمة بما لديّ.",
        "وصلنا حد الخطوات، على هذا نبنيو القائمة باللي عندنا.",
    ),
    "step_call_limit": _t(
        "Model-call limit reached, so I am switching to the fixed questionnaire.",
        "Limite d’appels au modèle atteinte : je passe au questionnaire fixe.",
        "تم بلوغ حد استدعاءات النموذج، لذلك أنتقل إلى الاستبيان الثابت.",
        "وصلنا حد الاستدعاءات تاع الموديل، على هذا نروحو للاستبيان الثابت.",
    ),
    "step_invalid": _t(
        "The AI reply was not valid, so I am switching to the fixed questionnaire.",
        "La réponse de l’IA n’était pas valide : je passe au questionnaire fixe.",
        "جواب الذكاء الاصطناعي لم يكن صالحاً، لذلك أنتقل إلى الاستبيان الثابت.",
        "جواب الذكاء الاصطناعي ما كانش صحيح، على هذا نروحو للاستبيان الثابت.",
    ),
    "step_error": _t(
        "The AI call failed, so I am switching to the fixed questionnaire.",
        "L’appel à l’IA a échoué : je passe au questionnaire fixe.",
        "فشل استدعاء الذكاء الاصطناعي، لذلك أنتقل إلى الاستبيان الثابت.",
        "فشل استدعاء الذكاء الاصطناعي، على هذا نروحو للاستبيان الثابت.",
    ),
    "step_refused": _t(
        "This request asks how to bypass the law, so I cannot continue.",
        "Cette demande vise à contourner la loi, je ne peux donc pas continuer.",
        "هذا الطلب يسأل عن كيفية التحايل على القانون، لذلك لا يمكنني المتابعة.",
        "الطلب هذا يسقسي كيفاش تتحايل على القانون، على هذا ما نقدرش نكمل.",
    ),
    "step_already_known": _t(
        "That detail is already known or was skipped, so the agent moves on.",
        "Ce détail est déjà connu ou a été passé, l’agent continue donc.",
        "هذا التفصيل معروف مسبقاً أو تم تخطيه، لذلك ينتقل الوكيل إلى غيره.",
        "التفصيل هذا معروف ولا تعدّى، على هذا الوكيل يكمل.",
    ),
}


FACT_LABELS: dict[str, dict[str, str]] = {
    "business_activity": _t(
        "What the business does", "Activité de l’entreprise", "نشاط المشروع", "نشاط المشروع"
    ),
    "sells_online": _t(
        "Selling online", "Vente en ligne", "البيع عبر الإنترنت", "البيع أونلاين"
    ),
    "collects_personal_data": _t(
        "Personal data collected",
        "Données personnelles collectées",
        "المعطيات الشخصية المجمّعة",
        "المعطيات الشخصية اللي تجمع",
    ),
    "data_hosting": _t(
        "Where data is hosted", "Hébergement des données", "مكان استضافة المعطيات", "وين مستضافة المعطيات"
    ),
    "sends_marketing": _t(
        "Marketing messages", "Messages marketing", "الرسائل التسويقية", "الرسائل التسويقية"
    ),
    "company_form": _t("Company form", "Forme juridique", "الصيغة القانونية", "الصيغة القانونية"),
}


QUESTIONS: dict[str, dict[str, str]] = {
    "business_activity": _t(
        "What does your business do?",
        "Que fait votre entreprise ?",
        "ما هو نشاط مشروعك؟",
        "واش يدير مشروعك؟",
    ),
    "sells_online": _t(
        "Do you sell products or services online?",
        "Vendez-vous des produits ou des services en ligne ?",
        "هل تبيع منتجات أو خدمات عبر الإنترنت؟",
        "واش تبيع منتجات ولا خدمات أونلاين؟",
    ),
    "collects_personal_data": _t(
        "Do you collect personal data, and what kind?",
        "Collectez-vous des données personnelles, et lesquelles ?",
        "هل تجمع معطيات شخصية، وما نوعها؟",
        "واش تجمع معطيات شخصية، وشنو نوعها؟",
    ),
    "data_hosting": _t(
        "Where are your website and data hosted?",
        "Où sont hébergés votre site et vos données ?",
        "أين يُستضاف موقعك وبياناتك؟",
        "وين مستضافين موقعك والبيانات تاعك؟",
    ),
    "sends_marketing": _t(
        "Do you send marketing messages (SMS, email, promotions)?",
        "Envoyez-vous des messages marketing (SMS, e-mail, promotions) ?",
        "هل ترسل رسائل تسويقية (رسائل قصيرة، بريد إلكتروني، عروض)؟",
        "واش تصيفط رسائل تسويقية (SMS، إيميل، عروض)؟",
    ),
    "company_form": _t(
        "Which company form do you have today?",
        "Quelle forme juridique avez-vous aujourd’hui ?",
        "ما هي الصيغة القانونية لشركتك حالياً؟",
        "شنو الصيغة القانونية تاع شركتك دوكا؟",
    ),
}


OPTION_LABELS: dict[str, dict[str, dict[str, str]]] = {
    "business_activity": {
        "ecommerce": _t(
            "Online shop / e-commerce", "Boutique en ligne / e-commerce", "متجر إلكتروني / تجارة إلكترونية", "متجر أونلاين / تجارة إلكترونية"
        ),
        "saas": _t(
            "SaaS or mobile app", "SaaS ou application mobile", "تطبيق ويب أو تطبيق هاتف", "تطبيق ويب ولا تطبيق تيليفون"
        ),
        "crypto": _t(
            "Crypto / virtual assets", "Crypto / actifs virtuels", "عملات رقمية / أصول افتراضية", "عملات رقمية / أصول افتراضية"
        ),
        "services": _t(
            "Services / consulting", "Services / conseil", "خدمات / استشارات", "خدمات / استشارات"
        ),
        "other": _t("Something else", "Autre activité", "نشاط آخر", "حاجة أخرى"),
    },
    "sells_online": {
        "yes": _t("Yes, online sales", "Oui, vente en ligne", "نعم، بيع عبر الإنترنت", "إيه، نبيع أونلاين"),
        "no": _t("No, not online", "Non, pas en ligne", "لا، ليس عبر الإنترنت", "لا، ماشي أونلاين"),
        "not_sure": _t("Not sure", "Pas sûr", "غير متأكد", "ما نعرفش"),
    },
    "collects_personal_data": {
        "contact": _t(
            "Contact details (names, phone, email, address)",
            "Coordonnées (noms, téléphone, e-mail, adresse)",
            "بيانات الاتصال (الاسم، الهاتف، البريد، العنوان)",
            "معلومات الاتصال (الاسم، التيليفون، الإيميل، العنوان)",
        ),
        "account": _t(
            "Customer accounts / order history",
            "Comptes clients / historique des commandes",
            "حسابات الزبائن / سجل الطلبات",
            "حسابات الزبائن / سجل الطلبات",
        ),
        "payment": _t(
            "Payment or banking details",
            "Données de paiement ou bancaires",
            "بيانات الدفع أو البيانات البنكية",
            "معلومات الدفع ولا البنك",
        ),
        "sensitive": _t(
            "Sensitive data (health, biometrics, religion...)",
            "Données sensibles (santé, biométrie, religion...)",
            "بيانات حساسة (الصحة، البصمات، الدين...)",
            "معلومات حساسة (الصحة، البصمات، الدين...)",
        ),
        "mixed": _t("Several of these", "Plusieurs de ces données", "عدة أنواع منها", "بزاف من هادو"),
        "none": _t("None", "Aucune", "لا شيء", "حتى نوع"),
        "not_sure": _t("Not sure", "Pas sûr", "غير متأكد", "ما نعرفش"),
    },
    "data_hosting": {
        "algeria_self": _t(
            "In Algeria, on my own server", "En Algérie, sur mon propre serveur", "في الجزائر، على خادمي الخاص", "في الجزائر، على السيرفر تاعي"
        ),
        "algeria_provider": _t(
            "In Algeria, with a local hosting company",
            "En Algérie, chez un hébergeur local",
            "في الجزائر، لدى شركة استضافة محلية",
            "في الجزائر، عند شركة استضافة محلية",
        ),
        "abroad_cloud": _t(
            "Abroad / foreign cloud (AWS, Google Cloud, Firebase...)",
            "À l’étranger / cloud étranger (AWS, Google Cloud, Firebase...)",
            "في الخارج / سحابة أجنبية (AWS، Google Cloud، Firebase...)",
            "في الخارج / كلاود أجنبي (AWS، Google Cloud، Firebase...)",
        ),
        "not_sure": _t("Not sure", "Pas sûr", "غير متأكد", "ما نعرفش"),
    },
    "sends_marketing": {
        "yes": _t("Yes", "Oui", "نعم", "إيه"),
        "no": _t("No", "Non", "لا", "لا"),
        "not_sure": _t("Not sure", "Pas sûr", "غير متأكد", "ما نعرفش"),
    },
    "company_form": {
        "not_created": _t(
            "Not registered yet", "Pas encore immatriculée", "غير مسجلة بعد", "ما زال ما تسجلتش"
        ),
        "auto_entrepreneur": _t(
            "Auto-Entrepreneur", "Auto-Entrepreneur", "مقاول ذاتي", "مقاول ذاتي"
        ),
        "eurl_sarl": _t("EURL or SARL", "EURL ou SARL", "EURL أو SARL", "EURL ولا SARL"),
        "sas": _t(
            "SAS / labelled startup", "SAS / startup labellisée", "SAS / شركة ناشئة موسومة", "SAS / ستارتاب موسومة"
        ),
        "other_existing": _t(
            "Another registered form", "Une autre forme immatriculée", "صيغة أخرى مسجلة", "صيغة أخرى مسجلة"
        ),
        "not_sure": _t("Not sure", "Pas sûr", "غير متأكد", "ما نعرفش"),
    },
}


TOPIC_NAMES: dict[str, dict[str, str]] = {
    "crypto": _t(
        "Crypto and virtual assets", "Crypto et actifs virtuels", "العملات الرقمية والأصول الافتراضية", "العملات الرقمية والأصول الافتراضية"
    ),
    "ecommerce": _t(
        "Online selling / e-commerce", "Vente en ligne / e-commerce", "البيع عبر الإنترنت / التجارة الإلكترونية", "البيع أونلاين / التجارة الإلكترونية"
    ),
    "company_creation": _t(
        "Company creation", "Création d’entreprise", "تأسيس الشركة", "تأسيس الشركة"
    ),
    "auto_entrepreneur": _t(
        "Auto-Entrepreneur status", "Statut Auto-Entrepreneur", "صفة المقاول الذاتي", "صفة المقاول الذاتي"
    ),
    "sas": _t("SAS company form", "Forme juridique SAS", "الصيغة القانونية SAS", "الصيغة القانونية SAS"),
    "startup_label": _t("Startup label", "Label Startup", "وسم Startup", "وسم Startup"),
    "data_sensitive": _t(
        "Sensitive personal data",
        "Données personnelles sensibles",
        "المعطيات الشخصية الحساسة",
        "المعطيات الشخصية الحساسة",
    ),
    "data_consent": _t(
        "Explicit consent for personal data",
        "Consentement explicite aux données personnelles",
        "الموافقة الصريحة على معالجة المعطيات",
        "الموافقة الصريحة على المعطيات",
    ),
    "data_declare": _t(
        "ANPDP declaration", "Déclaration à l’ANPDP", "التصريح لدى ANPDP", "التصريح لدى ANPDP"
    ),
    "data_protect": _t(
        "Data security and governance",
        "Sécurité et gouvernance des données",
        "أمن المعطيات وحكامتها",
        "أمن المعطيات وحكامتها",
    ),
    "data_dpo": _t(
        "Data protection officer (DPO)",
        "Délégué à la protection des données (DPO)",
        "مندوب حماية المعطيات",
        "مندوب حماية المعطيات",
    ),
    "data_transfer": _t(
        "Transferring data abroad", "Transfert de données à l’étranger", "نقل المعطيات إلى الخارج", "نقل المعطيات للخارج"
    ),
    "hosting_contract": _t(
        "Hosting / processor contract",
        "Contrat d’hébergement / sous-traitance",
        "عقد الاستضافة / المعالج",
        "عقد الاستضافة / المعالج",
    ),
    "data_marketing": _t(
        "Marketing messages", "Messages marketing", "الرسائل التسويقية", "الرسائل التسويقية"
    ),
}


def text(lang: str, key: str) -> str:
    """Return one localized UI string, falling back to English."""
    table = STRINGS.get(key)
    if not table:
        return key
    return table.get(lang) or table.get("en") or key


def fact_label(lang: str, fact_id: str) -> str:
    table = FACT_LABELS.get(fact_id, {})
    return table.get(lang) or table.get("en") or fact_id


def question_text(lang: str, fact_id: str) -> str:
    table = QUESTIONS.get(fact_id, {})
    return table.get(lang) or table.get("en") or fact_id


def option_label(lang: str, fact_id: str, key: str) -> str:
    table = OPTION_LABELS.get(fact_id, {}).get(key, {})
    return table.get(lang) or table.get("en") or key


def topic_name(lang: str, topic_id: str) -> str:
    table = TOPIC_NAMES.get(topic_id, {})
    return table.get(lang) or table.get("en") or topic_id


def beta_label(lang: str) -> str:
    return BETA_LABELS.get(lang) or BETA_LABELS["en"]
