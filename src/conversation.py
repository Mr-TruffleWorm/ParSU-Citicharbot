"""Intent helpers: greetings, follow-ups, typo fixes, retrieval query shaping."""

from __future__ import annotations

import re
from typing import Dict, List, Optional

_GREETING_RE = re.compile(
    r"^\s*(hi|hello|hey|yo|sup|wassup|good\s*(morning|afternoon|evening)|howdy)\b[\s!.?]*$",
    re.IGNORECASE,
)

# "yes" is handled separately — it often means "tell me more"
_REACTION_RE = re.compile(
    r"^\s*("
    r"huh+\??|hmm+|h+m+|haha+|lol|lmao|wow|okk+|k+|thanks?(?:\s+you)?|"
    r"ty|thx|no\??|nope|oh+|ah+|eh+\??|uh+\??|"
    r"weh(?:\s+di\s+nga)?(?:\??)?|di\s+nga\??|talaga\??|ano\??|wait|"
    r"really\??|seriously\??|for\s+real\??|no\s+way\??|wow\s+really\??|"
    r"got\s+it|i\s+see|makes\s+sense|cool|nice|salamat"
    r")[\s!?.]*$",
    re.IGNORECASE,
)

_AFFIRM_RE = re.compile(
    r"^\s*(yes|yep|yup|yeah|yea|please|sure|ok(?:ay)?|sige)"
    r"(?:\s+please)?(?:\s*,?\s*(?:tell\s+me|list\s+(?:them|it)|more\s+details?))?"
    r"[\s!?.]*$",
    re.IGNORECASE,
)

_OFFER_MORE_RE = re.compile(
    r"do you need (?:any )?more|need more details|would you like (?:more|me to)|"
    r"want (?:me to )?(?:list|provide|share)|shall i (?:list|provide|share)|"
    r"any more details",
    re.IGNORECASE,
)

_DOC_REQUEST_RE = re.compile(
    r"required\s+doc|documents?|checklist|what\s+(?:are|do)\s+(?:the\s+)?"
    r"(?:requirements|docs)|tell\s+(?:it\s+)?(?:to\s+)?me|list\s+(?:them|the|all)|"
    r"information\s+regarding|more\s+(?:info|details|information)|"
    r"provide\s+more|explain(?:\s+to\s+me)?(?:\s+clearly)?|how\s+can\s+i\b",
    re.IGNORECASE,
)

# Staff procedure columns in the charter (not "PSU personnel" as a client type)
_PROCESS_REQUEST_RE = re.compile(
    r"agency\s+actions?|personnel\s+actions?|staff\s+actions?|"
    r"what\s+(?:does|do)\s+(?:the\s+)?(?:nurse|staff|librarian|office|agency)\b|"
    r"(?:the\s+)?process(?:\s+regarding)?|procedure|how\s+(?:does|do)\s+it\s+work|"
    r"client\s+steps?|steps?\s+(?:of|for|in)\b",
    re.IGNORECASE,
)

_ROLE_STUDENT_RE = re.compile(
    r"\b(?:i\s*am|i'm|im|as\s+a)\s+(?:a\s+)?student\b|"
    r"\bfor\s+(?:a\s+)?student\b|\bstudent\s+po\b",
    re.IGNORECASE,
)

_ROLE_PERSONNEL_RE = re.compile(
    r"\b(?:i\s*am|i'm|im|as\s+a)\s+(?:an?\s+)?"
    r"(?:personnel|employee|faculty|staff|teacher|instructor)\b",
    re.IGNORECASE,
)

_CLOSING_RE = re.compile(
    r"^\s*("
    r"nothing\s+more|nothing\s+else|no\s+more(?:\s+details?)?|"
    r"that'?s\s+all|thats\s+all|all\s+good|i'?m\s+good|im\s+good|"
    r"no\s+thanks?|no\s+need|enough|stop|never\s+mind|nvm|"
    r"i'?m\s+fine|im\s+fine|all\s+set|nope\s+that'?s\s+it"
    r")[\s!?.]*$",
    re.IGNORECASE,
)

_ALREADY_LISTED_RE = re.compile(
    r"required documents|checklist for|documents for|"
    r"PSU-F-|Affidavit of Loss|Official Receipt",
    re.IGNORECASE,
)

_FOLLOWUP_RE = re.compile(
    r"^\s*("
    r"what(?:'s| is| are)?\s+(?:that|this|those|these|the|it|they)\b|"
    r"what\s+credentials\b|which\s+credentials\b|"
    r"how(?:\s+about)?\b|"
    r"and\s+then\b|what\s+next\b|what\s+about\b|"
    r"where(?:\s+is|\s+do|\s+can)?\b.*\b(?:that|this|it)\b|"
    r"who\s+(?:is|are|do|handles)\b.*\b(?:that|this|it)\b|"
    r"(?:that|this|those|these|it)\s*\??\s*$|"
    r"why\??\s*$|how\??\s*$|when\??\s*$|"
    r"i\s*am\s+a\s+student|i'?m\s+a\s+student|agency\s+actions?|"
    r"personnel\s+actions?|more\s+information|explain"
    r")",
    re.IGNORECASE,
)

_QUERY_TYPO_FIXES = (
    (re.compile(r"\birrigular\b", re.I), "irregular"),
    (re.compile(r"\birrefualr\b", re.I), "irregular"),
    (re.compile(r"\birregualr\b", re.I), "irregular"),
    (re.compile(r"\birreular\b", re.I), "irregular"),
    (re.compile(r"\birregulr\b", re.I), "irregular"),
    (re.compile(r"\birregulara\b", re.I), "irregular"),
    (re.compile(r"\benrolmend\b", re.I), "enrollment"),
    (re.compile(r"\benroling\b", re.I), "enrolling"),
    (re.compile(r"\bdilploma\b", re.I), "diploma"),
    (re.compile(r"\bdiplma\b", re.I), "diploma"),
    (re.compile(r"\brquired\b", re.I), "required"),
    (re.compile(r"\brequred\b", re.I), "required"),
    (re.compile(r"\bareh\b", re.I), "are"),
    (re.compile(r"\basa\b", re.I), "as a"),
    (re.compile(r"\bfresmen\b", re.I), "freshmen"),
    (re.compile(r"\bfreshamn\b", re.I), "freshman"),
    (re.compile(r"\bparsucat\b", re.I), "ParSUCAT"),
)

_SERVICE_TERMS_RE = re.compile(
    r"enrol|admit|admission|id|tor|document|credential|sias|ictmo|"
    r"registrar|fee|step|irregular|transferee|returnee|shifter|parsu|psu|"
    r"diploma|transcript|clearance|freshman|freshmen|parsucat|"
    r"library|borrow|book|return|dental|dentist|clinic|tooth",
    re.I,
)

_TOPIC_PATTERNS = (
    (
        "incoming freshmen undergrad enrollment ParSUCAT SIS Form138",
        r"freshman|freshmen|incoming\s+fresh|first[\s-]?year|parsucat|form\s*138",
    ),
    ("diploma re-issuance", r"diploma"),
    ("irregular student enrolment", r"irregular"),
    ("regular student enrolment", r"regular\s+student|enrolment for regular"),
    ("official transcript of records", r"\botr\b|transcript"),
    ("student ID", r"student\s+id|\bid\s+card"),
    ("transferee enrolment", r"transferee"),
    (
        "dental consultation treatment Medical and Dental Clinic CMPSCLI001",
        r"dental|dentist|tooth|oral\s+health|cli001|cmpscli",
    ),
    (
        "returning of books library CMPSLIB004",
        r"return(?:ing)?\s+(?:of\s+)?books?|book\s+drop|lib004|cmpslib004",
    ),
    (
        "borrowing of books library CMPSLIB003",
        r"borrow(?:ing)?\s+(?:of\s+)?books?|library\s+card|lib003|cmpslib003|\blibrary\b",
    ),
)

GREETING_REPLY = (
    "Hello! I'm the ParSU Citicharbot. I can help with Partido State University "
    "Citizen's Charter topics like admission, enrollment, student ID, and document "
    "requests. What would you like to know?"
)

LOW_SIGNAL_REPLY = (
    "I couldn't make out a ParSU Citizen's Charter question from that. "
    "Try asking about admission, enrollment, student ID, or document requests."
)

CLOSING_REPLY = (
    "Alright — you're all set. If you need anything else from the "
    "Citizen's Charter later, just ask."
)


def is_simple_greeting(text: str) -> bool:
    return bool(_GREETING_RE.match((text or "").strip()))


def is_affirmative(text: str) -> bool:
    return bool(_AFFIRM_RE.match((text or "").strip()))


def is_closing_message(text: str) -> bool:
    return bool(_CLOSING_RE.match((text or "").strip()))


def assistant_offered_more_detail(text: str) -> bool:
    return bool(_OFFER_MORE_RE.search(text or ""))


def last_user_assistant(
    history: Optional[List[Dict[str, str]]],
) -> tuple[str, str]:
    last_user = ""
    last_assistant = ""
    if not history:
        return last_user, last_assistant

    for msg in reversed(history):
        role = msg.get("role")
        content = (msg.get("content") or "").strip()
        if not content:
            continue
        if role == "assistant" and not last_assistant:
            last_assistant = content
        elif role == "user" and not last_user:
            last_user = content
        if last_user and last_assistant:
            break

    return last_user, last_assistant


def topic_hint(prior_user: str, prior_assistant: str) -> str:
    blob = f"{prior_user} {prior_assistant}".lower()
    for label, pattern in _TOPIC_PATTERNS:
        if re.search(pattern, blob, re.I):
            return label
    return (prior_user or "the service discussed above")[:120]


def assistant_already_listed_documents(text: str) -> bool:
    content = (text or "").strip()
    if not content or not _ALREADY_LISTED_RE.search(content):
        return False

    items = len(re.findall(r"(?:^|\n)\s*(?:\d+[\.\)]|[-•*])\s+\S", content))
    form_hits = len(
        re.findall(
            r"PSU-F-|Affidavit of Loss|Official Receipt|Authorization letter",
            content,
            re.I,
        )
    )
    return items >= 3 or form_hits >= 3


def is_conversational_reaction(
    text: str, history: Optional[List[Dict[str, str]]] = None
) -> bool:
    q = (text or "").strip()
    if not q or len(q) > 48 or is_simple_greeting(q):
        return False

    if _AFFIRM_RE.match(q):
        _, last_assistant = last_user_assistant(history)
        if assistant_offered_more_detail(last_assistant):
            return False
        return True

    return bool(_REACTION_RE.match(q))


def has_substantive_prior_answer(history: Optional[List[Dict[str, str]]]) -> bool:
    if not history:
        return False

    for msg in reversed(history):
        if msg.get("role") != "assistant":
            continue
        content = (msg.get("content") or "").strip()
        if not content:
            return False
        if "couldn't find an answer" in content.lower():
            return False
        if "What would you like to know?" in content and len(content) < 280:
            return False
        return len(content) >= 120

    return False


def is_low_signal_query(text: str) -> bool:
    q = (text or "").strip()
    if not q:
        return True
    if (
        is_simple_greeting(q)
        or is_conversational_reaction(q)
        or is_affirmative(q)
        or is_closing_message(q)
    ):
        return False
    if _SERVICE_TERMS_RE.search(q):
        return False

    words = re.findall(r"[A-Za-zÀ-ÿ0-9]+", q)
    if not words:
        return True
    if all(len(w) <= 2 for w in words):
        return True

    if len(words) == 1:
        w = words[0].lower()
        if len(w) >= 6:
            vowels = sum(1 for c in w if c in "aeiou")
            if vowels / len(w) <= 0.25:
                return True

    return False


def normalize_query(query: str) -> str:
    q = (query or "").strip()
    if not q:
        return q
    for pattern, replacement in _QUERY_TYPO_FIXES:
        q = pattern.sub(replacement, q)
    return q


def boost_retrieval_query(query: str) -> str:
    q = (query or "").strip()
    if not q:
        return q

    if re.search(r"freshman|freshmen|first[\s-]?year|incoming\s+fresh", q, re.I) and re.search(
        r"enrol|admit|how|requirement|document|process",
        q,
        re.I,
    ):
        return (
            f"{q}\n\n"
            "(Incoming Freshmen Undergrad online registration requirements: "
            "SIS PSU-F-URO-39, Form138, ParSUCAT PSU-F-GAP-04, Good Moral, "
            "PSA birth certificate, 2x2 pictures)"
        )

    if re.search(r"\bparsucat\b", q, re.I):
        return (
            f"{q}\n\n"
            "(ParSUCAT Result PSU-F-GAP-04 Incoming Freshmen Undergrad enrollment)"
        )

    if re.search(r"dental|dentist|tooth|oral\s+health", q, re.I):
        return (
            f"{q}\n\n"
            "(Dental Consultation / Treatment CMPSCLI001 CLI001 Medical and Dental Clinic "
            "Oral Health Record PSU-F-CLI-03 Agency Actions Client Steps)"
        )

    if re.search(r"return(?:ing)?\s+(?:of\s+)?books?|book\s+drop", q, re.I):
        return (
            f"{q}\n\n"
            "(Returning of Books LIB004 CMPSLIB004 Library overdue fines Agency Actions)"
        )

    if re.search(r"borrow(?:ing)?\s+(?:of\s+)?books?|\blibrary\b", q, re.I):
        return (
            f"{q}\n\n"
            "(Borrowing of Books LIB003 CMPSLIB003 validated library card "
            "PSU-F-LIB-02 Client Steps Agency Actions)"
        )

    return q


def wants_document_list_again(
    query: str, history: Optional[List[Dict[str, str]]] = None
) -> bool:
    q = (query or "").strip()
    _, last_assistant = last_user_assistant(history)
    already = assistant_already_listed_documents(last_assistant)

    if is_affirmative(q) and assistant_offered_more_detail(last_assistant):
        return not already

    if _DOC_REQUEST_RE.search(q) or (
        is_affirmative(q) and re.search(r"doc|detail|list|tell", q, re.I)
    ):
        if already and is_affirmative(q) and not re.search(
            r"what|which|form|receipt|affidavit|authorization|list\s+all",
            q,
            re.I,
        ):
            return False
        if already and re.search(
            r"^(yes|yep|yup|yeah|more|more details|the documents?)\b",
            q,
            re.I,
        ):
            return False
        return True

    return False


def expand_followup_query(
    query: str, history: Optional[List[Dict[str, str]]] = None
) -> str:
    q = (query or "").strip()
    if not q or not history or is_closing_message(q):
        return q

    last_user, last_assistant = last_user_assistant(history)
    if not last_user and not last_assistant:
        return q

    topic = topic_hint(last_user, last_assistant)
    prior = (
        f"Previous user question: {last_user[:200]}. "
        f"Previous assistant answer: {last_assistant[:400]}."
    )

    if is_affirmative(q) and assistant_offered_more_detail(last_assistant):
        if assistant_already_listed_documents(last_assistant):
            return q
        return (
            f"List ALL required documents and Client Steps / Agency Actions for "
            f"{topic} from the Citizen's Charter. Include every checklist item "
            f"and office/processing time when present. Do not omit items. "
            f"After listing, do NOT ask if they need more details about the "
            f"required documents; stop or ask which single item to clarify."
        )

    if _PROCESS_REQUEST_RE.search(q):
        return (
            f"{q}\n\n"
            f"(User wants Agency Actions / Client Steps / process for {topic} — "
            f"what clinic or office STAFF do — NOT another requirements dump. "
            f"If they said 'personnel actions', that means staff actions in the "
            f"Agency Actions column, not PSU employee client requirements. "
            f"{prior})"
        )

    if _ROLE_STUDENT_RE.search(q):
        return (
            f"{q}\n\n"
            f"(User is a STUDENT asking about {topic}. List only student-applicable "
            f"requirements and steps from CONTEXT. Do NOT tell a student to get a "
            f"University Personnel's ID / Employee ID. {prior})"
        )

    if _ROLE_PERSONNEL_RE.search(q):
        return (
            f"{q}\n\n"
            f"(User is PSU personnel/employee asking about {topic}. Prefer "
            f"personnel/employee requirements from CONTEXT. {prior})"
        )

    if wants_document_list_again(q, history):
        return (
            f"{q}\n\n"
            f"(User wants fuller information for {topic}: complete requirements "
            f"checklist AND Client Steps / Agency Actions from CONTEXT when present. "
            f"{prior} Do NOT ask 'Do you need more details about the required "
            f"documents?' afterward.)"
        )

    if is_conversational_reaction(q, history):
        return q

    word_count = len(q.split())
    looks_followup = word_count <= 12 or bool(_FOLLOWUP_RE.search(q))
    if not looks_followup:
        return q

    return (
        f"{q}\n\n"
        f"(Follow-up about prior conversation on {topic}. {prior})"
    )
