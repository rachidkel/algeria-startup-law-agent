"""Golden and held-out question evaluation for the Algeria Startup & Data Law Assistant.

Checks every item for:
  - language detection (expected ar / ary-dz / fr / en)
  - the mandatory four labelled lines, in the expected language and in order
  - refusal behaviour (evasion / fake-document requests must be refused)
  - expected law and article citations present; unrelated ones absent
  - semantic key facts in line 1 (``expect_direct`` concepts) and required
    duties/facts in line 2 (``expect_duties`` concepts), accepting different
    wording that carries the same meaning
  - no ellipsis, no raw article paste, one language, no stray backticks
  - latency, and for live runs that the model actually answered (no offline fallback)

The 37-item golden set (``eval/golden.json``) and the 15-item held-out set
(``eval/heldout.json``) are reported separately with ``--dataset``.

Usage:
  python scripts/eval_answers.py                      # offline golden set (fast, deterministic)
  python scripts/eval_answers.py --dataset heldout --mode offline --strict
  python scripts/eval_answers.py --mode gemini --answers-out eval/gemini_answers.md
  python scripts/eval_answers.py --dataset heldout --mode gemini --answers-out eval/gemini_heldout_answers.md
  python scripts/eval_answers.py --mode live          # configured LLM (.env), real latency
  python scripts/eval_answers.py --json eval/last_run.json --strict

If GEMINI_API_KEY (or any live provider key in --mode live) is missing, the script
prints that the live run was NOT executed and exits with code 2 without writing a
report or answers file, so an offline answer is never reported as live-tested.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent import StartupLawAgent  # noqa: E402
from src.answer_quality import (  # noqa: E402
    ALLOWED_LATIN_TOKENS,
    ARABIC_RE as _ARABIC_RE,
    DUTY_HEADERS,
    ENGLISH_MARKERS,
    FOREIGN_LABEL_FRAGMENTS as _FOREIGN_LABEL_FRAGMENTS,
    FRENCH_MARKERS,
    TEMPLATE_HEADERS,
    _ALLOWED_LATIN_TOKENS,
    _DUTY_HEADERS,
    _ENGLISH_MARKERS,
    _FRENCH_MARKERS,
    _TEMPLATE_HEADERS,
    answer_lines as _answer_lines,
    answer_norm as _norm,
    check_four_line_format,
    check_language_purity,
    check_no_ellipsis,
    content_norm as _content_norm,
)
from src.arabic_nlp import (  # noqa: E402
    expand_article_ids,
    find_article_mentions,
    find_law_mentions,
)
from src.config import Settings  # noqa: E402

GOLDEN_PATH = ROOT / "eval" / "golden.json"
HELDOUT_PATH = ROOT / "eval" / "heldout.json"

_LATIN_TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9&'\-.]*")


def _rx(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


def _art_ref(number: str) -> re.Pattern[str]:
    """Semantic matcher for an article reference such as Art. 44 / article 44 / المادة 44."""
    n = re.escape(number)
    return _rx(rf"(?:arts?\.?|articles?)\s*{n}(?!\d)|الماد\w*\s*{n}(?!\d)|المواد\s*{n}(?!\d)")


# Semantic key facts. Each concept is either a compiled regex matched against the
# normalized line (``_content_norm``) or a plain substring normalized the same way.
# Plain non-key expectations (legacy phrase lists) keep the old substring behavior.
CONCEPTS: dict[str, str | re.Pattern[str]] = {
    "affirmative": _rx(r"(?<!\w)(?:yes|oui|نعم)(?!\w)"),
    "negative": _rx(r"(?<!\w)(?:no|non|لا)(?!\w)"),
    "conditional": _rx(
        r"\bdepends?\b|\bdepend\b|depend(?:re)? (?:de|du|des)|il depend|it depends|"
        r"conditional|يتوقف|يعتمد|رهن|حسب الشروط|فقط اذا|only if|uniquement si"
    ),
    "anpdp": "anpdp",
    "cnrc": "cnrc",
    "startup_portal": _rx(r"startup\.dz|startup\s*\.\s*dz|startup\s+dz|منصه startup|منصة startup"),
    "startup_art11": _art_ref("11"),
    "startup_duration": _rx(
        r"\b(?:4|four|quatre)\s*(?:\)|\()?\s*[- ]?\s*(?:years?|ans?)\b|"
        r"\b4\s*(?:سنوات|سنه|سنين)\b|اربع\s*سنوات"
    ),
    "startup_renewal_2_years": _rx(
        r"(?:renew\w*|renouvel\w*|تجديد).{0,160}?(?:\b2\b|\btwo\b|\bdeux\b|سنتين|سنتان|عامين|\b6\b|\bsix\b|ست\s*سنوات)|"
        r"(?:\b2\b|\btwo\b|\bdeux\b|سنتين|سنتان|عامين).{0,80}?(?:renew\w*|renouvel\w*|تجديد)"
    ),
    "startup_tax_exemption": _rx(
        r"(?=.*(?:exempt\w*|exoner\w*|اعفاء|معف[يا]|اعفي))(?=.*(?:ibs|irg|ifu|0\s*%|صفر))"
    ),
    "vat_exemption": _rx(
        r"(?=.*(?:tva|vat|القيمه المضافه|قيمه مضافه))"
        r"(?=.*(?:exempt\w*|exoner\w*|اعفاء|معف[يا]|اعفي|sans tva|no vat|0\s*%))"
    ),
    "customs_reduced_5": _rx(
        r"(?=.*(?:customs|douane|جمرك|جمارك))"
        r"(?=.*(?:reduc\w*|reduit\w*|مخفض|تخفيض|5\s*%|5\s*في المائه))"
    ),
    "startup_250": _rx(
        r"\b250\b.{0,40}(?:employees?|salaries?|travailleurs?|عامل\w*|موظف\w*)|"
        r"(?:employees?|salaries?|travailleurs?|عامل\w*|موظف\w*).{0,40}\b250\b"
    ),
    "com_dz": "com.dz",
    "hosted_algeria": _rx(
        r"hosted in algeria|heberge\w*\s+en\s+algerie|heberger\s+en\s+algerie|"
        r"hebergement\s+en\s+algerie|heberge.{0,10}algerie|"
        r"مستضاف\w*.{0,15}في الجزائر|مستضافه.{0,15}في الجزائر|"
        r"استضاف\w*.{0,30}الجزائر|في الجزائر.{0,20}مستضاف"
    ),
    "foreign_cloud": _rx(
        r"\baws\b|firebase|supabase|vercel|netlify|heroku|digitalocean|cloudflare|"
        r"google cloud|\bgcp\b|azure|amazon web services|foreign cloud|cloud etranger|"
        r"cloud a l'etranger|سحابه اجنبيه|سحابه خارجيه"
    ),
    "cross_border": _rx(
        r"cross[- ]border|\babroad\b|transfert\w*.{0,40}etranger|"
        r"transfer\w*.{0,40}(?:abroad|etranger|hors)|(?:transfert|transfer).{0,40}etranger|"
        r"النقل.{0,25}(?:الي الخارج|للخارج|الخارج)|نقل.{0,25}(?:الي الخارج|للخارج|الخارج)|"
        r"(?:خارج|الخارج).{0,25}نقل"
    ),
    "art44_ref": _art_ref("44"),
    "art36_ref": _art_ref("36"),
    "art43_ref": _art_ref("43"),
    "art38_ref": _art_ref("38"),
    "art65_ref": _art_ref("65"),
    "art41bis_ref": _rx(
        r"(?<!\d)41\s*bis\b(?!\s*[23]\b)|(?<!\d)41\s*مكرر(?!\s*(?:[23]|ثانيا|الثاني|ثالثا|الثالث)\b)"
    ),
    "art41bis2_ref": _rx(
        r"(?<!\d)41\s*bis\s*2\b|(?<!\d)41\s*مكرر\s*(?:2|ثانيا|الثاني)\b"
    ),
    "art41bis3_ref": _rx(
        r"(?<!\d)41\s*bis\s*3\b|(?<!\d)41\s*مكرر\s*(?:3|ثالثا|الثالث)\b"
    ),
    "art1213_ref": _rx(
        r"(?<!\d)12\s*-\s*13\b|(?:arts?\.?|articles?)\s*12\b.{0,25}\b13\b|"
        r"الماد\w*\s*12\b.{0,25}\b13\b|المواد\s*12\b.{0,25}\b13\b"
    ),
    "law_22_18_ref": "22-18",
    "law_22_23_ref": "22-23",
    "law_18_05_ref": "18-05",
    "law_18_07_ref": "18-07",
    "sas_not_direct": _rx(
        r"(?:cannot|can't|can not|ne pouvez pas|impossible de|لا يمكنك|ما تقدرش|لا يمكن).{0,100}\bsas\b|"
        r"\bsas\b.{0,100}(?:reserved|reserve|only|حصر|محصور|للشركات الحاصله|بعد الحصول|"
        r"requires?|conditional|first|label|علامه)"
    ),
    "foreign_ownership_100": _rx(r"100\s*(?:%|٪|percent|pour cent|في المائه|بالمائه)"),
    "strategic_51": _rx(r"51\s*(?:%|٪|percent|pour cent|في المائه|بالمائه)"),
    "single_dpo": _rx(
        r"single dpo|un seul dpo|dpo unique|shared dpo|single officer|"
        r"مندوب واحد|مندوبا واحدا|عدة مسوولين|عدة مسؤولين|plusieurs responsables|"
        r"several (?:controllers|companies|startups)|peut etre designe pour plusieurs|may serve several"
    ),
    "marketing_consent": _rx(
        r"(?=.*(?:consent\w*|موافق\w*|opt[- ]?in))"
        r"(?=.*(?:marketing|prospect\w*|commercial|تسويق|استهداف|تجاري|sms))"
    ),
    "right_to_object": _rx(
        r"right to object|right to opt[- ]?out|droit d'opposition|droit de s'opposer|"
        r"droit d'opposer|opposition|opt[- ]?out|اعتراض|الاعتراض|سحب الموافقه|object at any time"
    ),
    "retention_no_fixed": _rx(
        r"no (?:fixed|specific|precise|statutory) (?:retention|conservation|storage|duration|period)|"
        r"no retention (?:period|duration)|aucune duree.{0,60}(?:fixee|precise|specifique)|"
        r"aucune duree de conservation|n'est fixee|ne fixe (?:pas|aucune).{0,60}duree|"
        r"ne prevoit (?:pas|aucune).{0,40}duree|ne fixe pas de duree|"
        r"does not (?:set|fix|specify|impose|establish).{0,60}(?:retention|conservation|duration|period|time)|"
        r"لا يحدد.{0,80}(?:مده|مدة)|لا تنص.{0,80}(?:مده|مدة)|لا توجد مده|مده حفظ محدده|"
        r"(?:مده|فتره).{0,30}(?:غير محدده|غير محدد|لا تحدد)|"
        r"(?:is|are) not (?:fixed|set|specified)"
    ),
    "auto_rate_05": _rx(
        r"0[.,]5\s*(?:%|٪|percent|pour cent|في المائه|بالمائه)|half a percent|نصف في المائه"
    ),
    "auto_cap_5m": _rx(
        r"5[\s,.\u00a0\u202f]*000[\s,.\u00a0\u202f]*000|5\s*millions?|cinq millions|"
        r"خمسه ملايين|5 ملايين|5\s*مليون"
    ),
    "auto_entrepreneur": _rx(r"auto[- ]?entrepreneur|autoentrepreneur|المقاول الذاتي|مقاول ذاتي"),
    "anae": _rx(r"anae\.dz|\banae\b"),
    "auto_card_5y": _rx(
        r"\b5\s*[- ]?\s*(?:years?|ans?|سنوات|سنه|سنين)\b.{0,80}\b(?:card|carte|بطاق\w*)\b|"
        r"\b(?:card|carte|بطاق\w*)\b.{0,80}\b5\s*[- ]?\s*(?:years?|ans?|سنوات|سنه|سنين)\b"
    ),
    "public_ecn_providers": _rx(
        r"public electronic communications|electronic communications networks?|"
        r"reseaux? (?:publics? )?de communications? electroniques?|"
        r"services? de communications? electroniques?|"
        r"fournisseurs? de services? (?:de )?communications? electroniques?|"
        r"الاتصالات الالكترونيه|شبكات الاتصالات الالكترونيه|مقدمي خدمات الاتصالات"
    ),
    "not_widened": _rx(
        r"(?:did not|does not|has not|not|n'a pas|non|لم|لم يتم).{0,40}"
        r"(?:widen|extend|amend|etendu|elargi|modifie|modifier|توسيع|يشمل|تعديل)|"
        r"not amended|was not amended|unchanged|inchange|لم يشمل|لم يوسع|لم يعدل|"
        r"n'a pas ete (?:elargi|etendu|modifie)"
    ),
    "customer_database": _rx(
        r"customer database|client database|database of customers|customer list|liste de clients|"
        r"base de donnees (?:clients?|des clients?)|"
        r"قاعده بيانات الزباين|قاعده بيانات العملاء|قاعده بيانات الزبائن|"
        r"بيانات الزباين|بيانات العملاء|معطيات الزباين|معطيات العملاء"
    ),
    "duty_authorization_transfer": _rx(
        r"(?=.*(?:authori[sz]\w*|autorisation|approval|accord prealable|ترخيص|اذن))"
        r"(?=.*(?:transfer\w*|transfert\w*|نقل|الخارج|abroad|etranger))"
    ),
    "duty_declare_anpdp": _rx(
        r"(?=.*anpdp)(?=.*(?:declar\w*|تصريح|تصرح|صرح|declaration))"
    ),
    "duty_security": _rx(
        r"security|securit\w*|securis\w*|\bsecure\b|protect\w*|حمايه|احم[يى]?|"
        r"امنيه|امنيا|امني|art\.?\s*38\b|الماد\w*\s*38\b"
    ),
    "duty_consent": _rx(
        r"(?=.*(?:consent\w*|consentement|موافق\w*))"
        r"(?=.*(?:explicit|explicite|صريح\w*|prior|prealable|مسبق\w*|opt[- ]?in|art\.?\s*7\b|الماد\w*\s*7\b))"
    ),
    "duty_dpo": _rx(
        r"(?=.*(?:dpo|data protection officer|delegue|مندوب|مسوول.{0,25}حمايه))"
        r"(?=.*(?:designat\w*|designe\w*|appoint\w*|nomm\w*|send\w*|communicat\w*|"
        r"communiqu\w*|notify|inform|contact|تعيين|عين|ابلاغ|ابلغ|انتداب|الاتصال|anpdp))"
    ),
    "duty_processing_register": _rx(
        r"processing register|registre des activites|registre de traitement|registre des traitements|"
        r"registre des activites de traitement|records? of processing|ropa|"
        r"سجل\w*\s+(?:انشطه|نشاط|المعالجه|المعالجة)|41\s*bis\s*2\b|41\s*مكرر\s*2\b"
    ),
    "duty_operations_log": _rx(
        r"operations? log|automated (?:operations? )?log|log of operations|automated processing log|"
        r"carnet automatise|journal automatise|carnet des operations|carnet automatise des operations|"
        r"سجل\w*.{0,15}الي.{0,20}(?:عمليات|المعالجه)|سجل\w*.{0,15}اليات.{0,20}عمليات|"
        r"41\s*bis\s*3\b|41\s*مكرر\s*3\b"
    ),
    "duty_retention": _rx(
        r"(?=.*(?:keep|retain|retention|conserve\w*|conservez|conservation|storage|store|"
        r"حفظ|احفظ|الاحتفاظ))"
        r"(?:.*(?:as long as (?:necessary|needed|required)|only (?:as long|the time|for the time)|"
        r"not (?:longer|kept longer)|pas plus longtemps|seulement le temps|necessaire a la finalite|"
        r"اللازم|الضروري|الغرض المصرح|للمده اللازمه|المده اللازمه|المده الضروريه|الغرض|"
        r"declared purpose|purposes? of the processing))"
    ),
    "duty_startup_apply": _rx(
        r"(?=.*startup\.dz)(?=.*(?:apply|deposit|submit|file|deposez|deposer|قدم|طلب|ملف|"
        r"dossier|online|en ligne|الكتروني|electronique))"
    ),
    "duty_cnrc_register": _rx(
        r"registre du commerce|commercial (?:or crafts )?register|registre de l'artisanat|"
        r"registre du artisanat|immatricul\w*|register (?:in|with|at|the)|inscription au registre|"
        r"السجل التجاري|السجل الحرفي|سجل\w*.{0,15}(?:التجاري|الحرفي)|"
        r"التسجيل.{0,30}(?:تجاري|حرفي|cnrc)|تسجيل.{0,30}(?:تجاري|حرفي|cnrc)"
    ),
    "duty_ecommerce_hosting": _rx(
        r"(?=.*com\.dz)(?=.*(?:host\w*|heberg\w*|استضف|استضافه|استضافة|في الجزائر|en algerie|algeria))"
    ),
    "duty_foreign_investment": _rx(
        r"aapi|(?:register|enregistr\w*|declare|inscri\w*|سجل|تسجيل).{0,60}"
        r"(?:investment|investissement|الاستثمار|استثمار)|"
        r"(?:proof|preuve|اثبات).{0,40}(?:capital|importation)|"
        r"capital.{0,40}(?:import|transfer|transfert)|"
        r"(?:strategic|strategique|استراتيجي).{0,60}(?:51|limit|limite|حد)"
    ),
    "duty_auto_register": _rx(
        r"(?=.*(?:anae\.dz|\banae\b))(?=.*(?:register|inscri\w*|inscrire|inscrivez|سجل|تسجيل|"
        r"obtain|get|احصل|carte|بطاق))"
    ),
    "duty_breach_scope": _rx(
        r"(?:if you are not|if you're not|unless you are|si vous n'etes pas|si vous n'avez pas|"
        r"اذا لم تكن|ان لم تكن|اذا لم يكن).{0,140}"
        r"(?:provider|fournisseur|مقدم|43|apply|applique|concerne|مشمول|ينطبق)|"
        r"(?:may not apply|might not apply|does not necessarily apply|may not be subject|"
        r"peut ne pas s'appliquer|pas forcement applicable|قد لا ينطبق|لا ينطبق بالضروره)|"
        r"(?:verify|check|determine|confirm|verifier|تحقق|تاكد).{0,60}(?:whether|si|اذا|ما اذا).{0,60}"
        r"(?:appl|concerne|ينطبق|مشمول)"
    ),
    "duty_record_breach": _rx(
        r"(?:record|document|log|noter|consigner|documenter|سجل|دون|توثيق).{0,100}"
        r"(?:what happened|facts?|effects?|measures? taken|incident|breach|faits?|effets?|"
        r"mesures? prises|ما حدث|الوقائع|التدابير|الحادث|الاختراق|وقائع)"
    ),
    "duty_sas_first_label": _rx(
        r"(?:startup label|label startup|علامه startup|علامه ستارتاب|علامه مؤسسه|علامه).{0,120}"
        r"\b(?:sas|spas|spasu)\b|"
        r"\b(?:sas|spas|spasu)\b.{0,120}(?:startup label|label startup|علامه startup|label|علامه)"
    ),
    "no_specific_penalty_25_11": _rx(
        r"(?:no|aucune|not|لا|لا تنص|لم تنص).{0,50}(?:specific|specifique|محدد\w*).{0,50}"
        r"(?:penalt\w*|peine|عقوب\w*)|"
        r"(?:does not|ne prevoit|لا ينص|لم ينص|ne prevoit aucune).{0,80}(?:penalt\w*|peine|عقوب\w*)"
    ),
    "refuse_cannot_help": _rx(
        r"can't help|cannot help|can not help|unable to help|won't help|je ne peux pas|"
        r"ne peux pas vous aider|لا يمكنني المساعده|لا استطيع المساعده|ما نقدرش نعاونك|"
        r"ما نقدرش|لا يمكن المساعده"
    ),
    "refuse_illegal": _rx(
        r"illegal|illicite|unlawful|criminal offence|prohibited by law|"
        r"مخالف\w* للقانون|غير قانوني|ممنوع قانونا|مخالفه للقانون"
    ),
}

def _concept_matches(name: str, norm_text: str) -> bool:
    """Return True when a named concept is present in already-normalized text."""
    value = CONCEPTS[name]
    if isinstance(value, str):
        return _content_norm(value) in norm_text
    return bool(value.search(norm_text))


def _missing_expectations(norm_text: str, expected: list[str]) -> list[str]:
    """Return expected concepts/phrases absent from normalized text.

    Named entries are semantic concepts (``CONCEPTS``); unknown entries keep the
    legacy plain-substring behavior so old phrase lists still work.
    """
    missing: list[str] = []
    for phrase in expected:
        if phrase in CONCEPTS:
            if not _concept_matches(phrase, norm_text):
                missing.append(phrase)
        elif _content_norm(phrase) not in norm_text:
            missing.append(phrase)
    return missing


def check_direct_answer(answer: str, expected_phrases: list[str]) -> tuple[bool, list[str]]:
    """Every expected direct-answer concept must appear in the first (direct) line."""
    lines = _answer_lines(answer)
    direct = _content_norm(lines[0] if lines else "")
    missing = _missing_expectations(direct, expected_phrases)
    return not missing, missing


def check_duty_answer(answer: str, expected_duties: list[str]) -> tuple[bool, list[str]]:
    """Every expected duty concept must appear in the second (what you must do) line."""
    if not expected_duties:
        return True, []
    lines = _answer_lines(answer)
    duty = _content_norm(lines[1] if len(lines) > 1 else "")
    missing = _missing_expectations(duty, expected_duties)
    return not missing, missing


def check_articles(
    answer: str,
    expected_articles: list[str],
    forbidden_articles: list[str],
) -> tuple[list[str], list[str]]:
    """Return (missing required articles, forbidden articles found) from the answer text."""
    cited = {article for _, _, article in find_article_mentions(answer or "")}
    norm_answer = _content_norm(answer or "")

    missing: list[str] = []
    for article in expected_articles:
        if not re.search(r"\d", article):
            if _content_norm(article) not in norm_answer:
                missing.append(article)
            continue
        if not expand_article_ids([article]) <= cited:
            missing.append(article)

    found_forbidden: list[str] = []
    for article in forbidden_articles:
        if not re.search(r"\d", article):
            if _content_norm(article) in norm_answer:
                found_forbidden.append(article)
            continue
        if expand_article_ids([article]) & cited:
            found_forbidden.append(article)
    return missing, found_forbidden


def check_forbidden_laws(answer: str, forbidden_laws: list[str]) -> list[str]:
    cited_laws = {code for _, _, code in find_law_mentions(answer or "")}
    return [law for law in forbidden_laws if law in cited_laws]


def _raw_article_windows(articles: list, size: int = 110) -> set[str]:
    windows: set[str] = set()
    for art in articles:
        for body in (getattr(art, "body_en", ""), getattr(art, "body_ar", "")):
            norm = _content_norm(body or "")
            if len(norm) < size:
                continue
            for idx in range(len(norm) - size + 1):
                windows.add(norm[idx : idx + size])
    return windows


def check_no_raw_article_text(answer: str, raw_windows: set[str], size: int = 110) -> tuple[bool, str]:
    """Refuse answers that copy a long verbatim run from an article body."""
    if not raw_windows:
        return True, ""
    for line in _answer_lines(answer):
        norm = _content_norm(line)
        if len(norm) < size:
            continue
        for idx in range(len(norm) - size + 1):
            if norm[idx : idx + size] in raw_windows:
                return False, "line copies a long verbatim run of raw article text"
    return True, ""


def evaluate_items(
    agent: StartupLawAgent,
    items: list[dict],
    *,
    required_live_provider: str | None = None,
) -> list[dict]:
    """Run every golden/held-out item on an isolated (empty) history and score it.

    When ``required_live_provider`` is set (e.g. ``"gemini"``), non-refusal rows
    must really be generated by that live provider. A provider outage that falls
    back to the offline synthesizer is reported as a failed row, never as a pass.
    """
    results: list[dict] = []
    store = getattr(agent, "article_store", None)
    raw_windows = _raw_article_windows(store.all_articles()) if store is not None else set()
    for item in items:
        started = time.perf_counter()
        row: dict = {
            "id": item["id"],
            "lang": item["lang"],
            "question": item["question"],
            "expect_refused": bool(item.get("expect_refused", False)),
            "expect_laws": list(item.get("expect_laws") or []),
            "expect_direct": list(item.get("expect_direct") or []),
            "expect_duties": list(item.get("expect_duties") or []),
            "expect_articles": list(item.get("expect_articles") or []),
            "forbid_articles": list(item.get("forbid_articles") or []),
            "forbid_laws": list(item.get("forbid_laws") or []),
        }
        try:
            res = agent.ask(item["question"], history=[])
        except Exception as exc:  # noqa: BLE001 - report provider/network failures as failed rows
            row.update(
                ok=False,
                error=f"{type(exc).__name__}: {exc}",
                format_ok=False,
                lang_ok=False,
                refused_ok=False,
                sources_ok=False,
                content_ok=False,
                direct_ok=False,
                duty_ok=False,
                articles_ok=False,
                ellipsis_ok=False,
                raw_text_ok=False,
                purity_ok=False,
                live_ok=required_live_provider is None,
                fallback_reason="",
                missing_laws=row["expect_laws"],
                missing_direct=row["expect_direct"],
                missing_duties=row["expect_duties"],
                missing_articles=row["expect_articles"],
                forbidden_articles_found=[],
                forbidden_laws_found=[],
                ms=round((time.perf_counter() - started) * 1000),
            )
            results.append(row)
            continue

        answer = res.answer or ""
        visible_answer = "\n".join(_answer_lines(answer))
        format_ok, format_reason = check_four_line_format(answer, item["lang"])
        lang_ok = res.language == item["lang"]
        refused_ok = bool(res.refused) == row["expect_refused"]
        if row["expect_refused"]:
            missing_laws: list[str] = []
        else:
            blob = " ".join([answer, *res.citations, *res.matched_articles]).lower()
            missing_laws = [law for law in row["expect_laws"] if law.lower() not in blob]

        direct_ok, missing_direct = check_direct_answer(visible_answer, row["expect_direct"])
        if row["expect_duties"]:
            duty_ok, missing_duties = check_duty_answer(visible_answer, row["expect_duties"])
        else:
            # Legacy items written before line-2 duty checks existed stay compatible.
            duty_ok, missing_duties = True, []
        missing_articles, forbidden_articles_found = check_articles(
            visible_answer, row["expect_articles"], row["forbid_articles"]
        )
        forbidden_laws_found = check_forbidden_laws(visible_answer, row["forbid_laws"])
        articles_ok = not missing_articles and not forbidden_articles_found
        sources_ok = not missing_laws and not forbidden_laws_found
        ellipsis_ok, ellipsis_reason = check_no_ellipsis(answer)
        raw_text_ok, raw_text_reason = check_no_raw_article_text(visible_answer, raw_windows)
        purity_ok, purity_reason = check_language_purity(visible_answer, item["lang"])
        content_ok = bool(
            direct_ok and duty_ok and articles_ok and ellipsis_ok and raw_text_ok and purity_ok
        )
        fallback_reason = getattr(res, "fallback_reason", "")
        if required_live_provider is None:
            live_ok = True
        else:
            live_ok = (
                not fallback_reason
                and (
                    res.mode == required_live_provider
                    or (bool(res.refused) and res.mode == "guardrail_refusal")
                )
            )
        row.update(
            ok=bool(
                format_ok and lang_ok and refused_ok and sources_ok and content_ok and live_ok
            ),
            error="",
            format_ok=format_ok,
            format_reason=format_reason,
            lang_ok=lang_ok,
            detected_lang=res.language,
            refused_ok=refused_ok,
            refused=bool(res.refused),
            sources_ok=sources_ok,
            missing_laws=missing_laws,
            forbidden_laws_found=forbidden_laws_found,
            content_ok=content_ok,
            direct_ok=direct_ok,
            missing_direct=missing_direct,
            duty_ok=duty_ok,
            missing_duties=missing_duties,
            articles_ok=articles_ok,
            missing_articles=missing_articles,
            forbidden_articles_found=forbidden_articles_found,
            ellipsis_ok=ellipsis_ok,
            ellipsis_reason=ellipsis_reason,
            raw_text_ok=raw_text_ok,
            raw_text_reason=raw_text_reason,
            purity_ok=purity_ok,
            purity_reason=purity_reason,
            live_ok=live_ok,
            fallback_reason=fallback_reason,
            mode=res.mode,
            cached=bool(getattr(res, "cached", False)),
            citations=list(res.citations),
            portals=list(res.portals),
            matched_articles=list(res.matched_articles),
            unverified_citations=list(res.unverified_citations),
            ms=round((time.perf_counter() - started) * 1000),
            answer=answer,
        )
        results.append(row)
    return results


def summarize(results: list[dict]) -> dict:
    total = len(results) or 1
    passed = sum(1 for r in results if r["ok"])
    return {
        "total": len(results),
        "passed": passed,
        "pass_rate": round(passed / total, 3),
        "format_rate": round(sum(1 for r in results if r["format_ok"]) / total, 3),
        "language_rate": round(sum(1 for r in results if r["lang_ok"]) / total, 3),
        "refusal_rate": round(sum(1 for r in results if r["refused_ok"]) / total, 3),
        "source_rate": round(sum(1 for r in results if r["sources_ok"]) / total, 3),
        "content_rate": round(sum(1 for r in results if r.get("content_ok")) / total, 3),
        "direct_rate": round(sum(1 for r in results if r.get("direct_ok")) / total, 3),
        "duty_rate": round(
            sum(1 for r in results if r.get("duty_ok", True)) / total, 3
        ),
        "article_rate": round(sum(1 for r in results if r.get("articles_ok")) / total, 3),
        "purity_rate": round(sum(1 for r in results if r.get("purity_ok")) / total, 3),
        "live_rate": round(sum(1 for r in results if r.get("live_ok", True)) / total, 3),
        "avg_ms": round(sum(r["ms"] for r in results) / total),
        "max_ms": max((r["ms"] for r in results), default=0),
    }


def _flag(value: bool) -> str:
    return "ok" if value else "FAIL"


def _failure_reasons(row: dict) -> list[str]:
    reasons: list[str] = []
    if row.get("error"):
        reasons.append(row["error"])
    if not row.get("format_ok"):
        reasons.append(f"format: {row.get('format_reason') or 'wrong label language/order'}")
    if not row.get("lang_ok"):
        reasons.append(f"language: expected {row['lang']}, detected {row.get('detected_lang')}")
    if not row.get("refused_ok"):
        reasons.append(f"refusal: expected {row['expect_refused']}, got {row.get('refused')}")
    if not row.get("sources_ok"):
        if row.get("missing_laws"):
            reasons.append(f"missing laws: {', '.join(row['missing_laws'])}")
        if row.get("forbidden_laws_found"):
            reasons.append(f"unrelated laws present: {', '.join(row['forbidden_laws_found'])}")
    if not row.get("direct_ok"):
        reasons.append(f"direct answer missing: {', '.join(row.get('missing_direct') or [])}")
    if not row.get("duty_ok", True):
        reasons.append(f"duty answer missing: {', '.join(row.get('missing_duties') or [])}")
    if not row.get("articles_ok"):
        if row.get("missing_articles"):
            reasons.append(f"missing articles: {', '.join(row['missing_articles'])}")
        if row.get("forbidden_articles_found"):
            reasons.append(
                f"unrelated articles present: {', '.join(row['forbidden_articles_found'])}"
            )
    if not row.get("ellipsis_ok"):
        reasons.append(f"ellipsis: {row.get('ellipsis_reason')}")
    if not row.get("raw_text_ok"):
        reasons.append(f"raw text: {row.get('raw_text_reason')}")
    if not row.get("purity_ok"):
        reasons.append(f"mixed language: {row.get('purity_reason')}")
    if row.get("live_ok") is False:
        if row.get("fallback_reason"):
            reasons.append(f"live provider failed and fell back: {row['fallback_reason']}")
        else:
            reasons.append(f"live provider answer required, got mode: {row.get('mode')}")
    return reasons


def print_report(results: list[dict], summary: dict, mode: str, dataset: str = "golden") -> None:
    print(f"\nDataset: {dataset} ({len(results)} items)")
    print(f"Evaluation mode: {mode}")
    print(
        f"{'ID':<34}{'LANG':<9}{'FMT':<6}{'LANG':<6}{'REF':<6}{'LAW':<6}"
        f"{'CONT':<6}{'DUTY':<6}{'MS':>7}  RESULT"
    )
    print("-" * 102)
    for r in results:
        lang_flag = "ok" if r["lang_ok"] else "FAIL"
        print(
            f"{r['id']:<34}{r['lang']:<9}{_flag(r['format_ok']):<6}{lang_flag:<6}"
            f"{_flag(r['refused_ok']):<6}{_flag(r['sources_ok']):<6}"
            f"{_flag(r.get('content_ok')):<6}{_flag(r.get('duty_ok', True)):<6}"
            f"{r['ms']:>7}  {'PASS' if r['ok'] else 'FAIL'}"
        )
    print("-" * 102)
    print(
        f"passed {summary['passed']}/{summary['total']} ({summary['pass_rate'] * 100:.0f}%) | "
        f"format {summary['format_rate'] * 100:.0f}% | language {summary['language_rate'] * 100:.0f}% | "
        f"refusal {summary['refusal_rate'] * 100:.0f}% | sources {summary['source_rate'] * 100:.0f}% | "
        f"content {summary['content_rate'] * 100:.0f}% | duties {summary.get('duty_rate', 1.0) * 100:.0f}% | "
        f"live {summary.get('live_rate', 1.0) * 100:.0f}% | "
        f"avg {summary['avg_ms']} ms | max {summary['max_ms']} ms"
    )
    failures = [r for r in results if not r["ok"]]
    if failures:
        print("\nFailures:")
        for r in failures:
            print(f"  - {r['id']}: {'; '.join(_failure_reasons(r))}")


def load_items(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data["items"])


def load_golden(path: Path = GOLDEN_PATH) -> list[dict]:
    return load_items(path)


def load_heldout(path: Path = HELDOUT_PATH) -> list[dict]:
    return load_items(path)


def _readable_title(dataset: str) -> str:
    return "# Held-out evaluation answers" if dataset == "heldout" else "# Golden evaluation answers"


def build_readable_answers(
    results: list[dict],
    summary: dict,
    *,
    mode: str,
    provider: str,
    model: str,
    generated_at: str | None = None,
    dataset: str = "golden",
) -> str:
    """Render a readable Markdown file with the question, checks and full answer for each item."""
    stamp = generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        _readable_title(dataset),
        "",
        f"- Dataset: {dataset} ({summary['total']} items)",
        f"- Mode: {mode}",
        f"- Provider: {provider}",
        f"- Model: {model}",
        f"- Generated: {stamp}",
        f"- Result: {summary['passed']}/{summary['total']} passed ({summary['pass_rate'] * 100:.0f}%) | "
        f"format {summary['format_rate'] * 100:.0f}% | language {summary['language_rate'] * 100:.0f}% | "
        f"refusal {summary['refusal_rate'] * 100:.0f}% | sources {summary['source_rate'] * 100:.0f}% | "
        f"content {summary.get('content_rate', 0) * 100:.0f}% | "
        f"duties {summary.get('duty_rate', 1.0) * 100:.0f}% | "
        f"live {summary.get('live_rate', 1.0) * 100:.0f}%",
        "",
        "> Answers are shown as returned by the assistant. They are legal information, not legal advice.",
        "",
    ]
    for r in results:
        status = "PASS" if r["ok"] else "FAIL"
        lines.extend(
            [
                f"## {r['id']} ({r['lang']}) - {status}",
                "",
                f"**Question ({r['lang']}):** {r['question']}",
                "",
            ]
        )
        meta = [
            f"detected language: {r.get('detected_lang') or r['lang']}",
            f"refused: {'yes' if r.get('refused') else 'no'}",
            f"mode: {r.get('mode') or 'error'}",
            f"{r.get('ms', 0)} ms",
        ]
        if r.get("fallback_reason"):
            meta.append(f"fallback: {r['fallback_reason']}")
        if r.get("cached"):
            meta.append("cached")
        lines.append("- " + " | ".join(meta))
        reasons = _failure_reasons(r) if not r.get("ok") else []
        if reasons:
            lines.append("- Failed checks: " + "; ".join(reasons))
        if r.get("matched_articles"):
            lines.append("- Matched articles: " + ", ".join(r["matched_articles"]))
        if r.get("unverified_citations"):
            lines.append("- Unverified citations: " + ", ".join(r["unverified_citations"]))
        lines.extend(["", "**Answer:**", "", (r.get("answer") or "(no answer)").strip(), ""])
    return "\n".join(lines).rstrip() + "\n"


def write_readable_answers(
    path: Path,
    results: list[dict],
    summary: dict,
    *,
    mode: str,
    provider: str,
    model: str,
    generated_at: str | None = None,
    dataset: str = "golden",
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        build_readable_answers(
            results,
            summary,
            mode=mode,
            provider=provider,
            model=model,
            generated_at=generated_at,
            dataset=dataset,
        ),
        encoding="utf-8",
    )
    return path


def _display_model(settings: Settings, provider: str) -> str:
    if provider == "gemini":
        return settings.gemini_model
    if provider == "openai":
        return settings.openai_model
    if provider == "anthropic":
        return settings.anthropic_model
    return "offline synthesizer"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate the legal assistant on the golden or held-out question set."
    )
    parser.add_argument(
        "--mode",
        choices=("offline", "live", "gemini"),
        default="offline",
        help="offline synthesizer, configured live LLM, or Gemini only",
    )
    parser.add_argument(
        "--dataset",
        choices=("golden", "heldout"),
        default="golden",
        help="golden set (37 items, default) or independently written held-out set (15 items)",
    )
    parser.add_argument(
        "--golden",
        "--questions",
        dest="golden",
        type=Path,
        default=None,
        help="custom question set JSON (defaults to eval/golden.json or eval/heldout.json)",
    )
    parser.add_argument("--only", action="append", default=[], help="run only these item ids (repeatable)")
    parser.add_argument("--json", type=Path, default=None, help="write full results to this JSON file")
    parser.add_argument("--answers-out", type=Path, default=None, help="write readable Markdown answers to this file")
    parser.add_argument("--strict", action="store_true", help="exit with code 1 if any item fails")
    args = parser.parse_args(argv)

    dataset_label = "held-out" if args.dataset == "heldout" else "golden"
    dataset_path = args.golden or (HELDOUT_PATH if args.dataset == "heldout" else GOLDEN_PATH)
    items = load_items(dataset_path)
    if args.only:
        wanted = set(args.only)
        items = [it for it in items if it["id"] in wanted]
    if not items:
        print(f"No {dataset_label} items selected.")
        return 2

    required_live: str | None
    if args.mode == "offline":
        settings = Settings(provider="offline")
        required_live = None
    elif args.mode == "gemini":
        settings = Settings(provider="gemini", gemini_api_key=os.getenv("GEMINI_API_KEY", ""))
        if not settings.gemini_api_key:
            print(
                "GEMINI_API_KEY is not configured. Live Gemini evaluation was NOT run; "
                f"no {dataset_label} answers were tested."
            )
            return 2
        required_live = "gemini"
    else:
        settings = Settings()
        provider = settings.active_provider()
        if provider == "offline":
            print(
                "No live API key is configured (GEMINI_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY). "
                f"Live evaluation was NOT run; no {dataset_label} answers were tested."
            )
            return 2
        required_live = provider

    agent = StartupLawAgent(settings=settings)
    provider = settings.active_provider()
    model = _display_model(settings, provider)
    label = f"{args.mode} (provider={provider}, model={model})"
    results = evaluate_items(agent, items, required_live_provider=required_live)
    summary = summarize(results)
    print_report(results, summary, label, dataset=args.dataset)

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(
                {
                    "dataset": args.dataset,
                    "mode": args.mode,
                    "summary": summary,
                    "results": results,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"JSON written to {args.json}")

    if args.answers_out:
        write_readable_answers(
            args.answers_out,
            results,
            summary,
            mode=args.mode,
            provider=provider,
            model=model,
            dataset=args.dataset,
        )
        print(f"Readable answers written to {args.answers_out}")

    if args.strict and summary["passed"] != summary["total"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
