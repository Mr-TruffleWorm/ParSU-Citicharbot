from openai import OpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough, RunnableLambda
from langchain.llms.base import LLM
from typing import Optional, List, Any, Dict
import os
import re

# Fast chat model (NOT a reranker). Rerank models cannot generate replies.
DEFAULT_NVIDIA_MODEL = "nvidia/nemotron-3.5-bolt-e4b"

_GREETING_RE = re.compile(
    r"^\s*(hi|hello|hey|yo|sup|wassup|good\s*(morning|afternoon|evening)|howdy)\b[\s!.?]*$",
    re.IGNORECASE,
)

# Short reactions / acknowledgements — NOT "yes" (that often means "tell me more")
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

# User accepts an offer for more detail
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
    r"information\s+regarding|more\s+(?:info|details|information)",
    re.IGNORECASE,
)

# User is done — do not dump the checklist again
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

# Short / referential follow-ups that need prior-turn context
_FOLLOWUP_RE = re.compile(
    r"^\s*("
    r"what(?:'s| is| are)?\s+(?:that|this|those|these|the|it|they)\b|"
    r"what\s+credentials\b|which\s+credentials\b|"
    r"how(?:\s+about)?\s*(?:it|that|this|those)?\s*\??\s*$|"
    r"and\s+then\b|what\s+next\b|what\s+about\b|"
    r"where(?:\s+is|\s+do|\s+can)?\b.*\b(?:that|this|it)\b|"
    r"who\s+(?:is|are|do|handles)\b.*\b(?:that|this|it)\b|"
    r"(?:that|this|those|these|it)\s*\??\s*$|"
    r"why\??\s*$|how\??\s*$|when\??\s*$"
    r")",
    re.IGNORECASE,
)

# Common typos seen in student chat (keep explicit; do not over-correct)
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


def is_simple_greeting(text: str) -> bool:
    return bool(_GREETING_RE.match((text or "").strip()))


def is_conversational_reaction(
    text: str, history: Optional[List[Dict[str, str]]] = None
) -> bool:
    """True only for known short ack/doubt phrases — not gibberish or new questions."""
    q = (text or "").strip()
    if not q or len(q) > 48:
        return False
    if is_simple_greeting(q):
        return False
    # "yes"/"ok" after "need more details?" is a request for more info, not an ack
    if _AFFIRM_RE.match(q):
        _, last_assistant = _last_user_assistant(history)
        if assistant_offered_more_detail(last_assistant):
            return False
        # Bare yes/ok with no offer → short ack
        return True
    return bool(_REACTION_RE.match(q))


def is_affirmative(text: str) -> bool:
    return bool(_AFFIRM_RE.match((text or "").strip()))


def is_closing_message(text: str) -> bool:
    return bool(_CLOSING_RE.match((text or "").strip()))


def assistant_offered_more_detail(text: str) -> bool:
    return bool(_OFFER_MORE_RE.search(text or ""))


def assistant_already_listed_documents(text: str) -> bool:
    """Heuristic: prior reply already contained a full-ish document checklist."""
    content = (text or "").strip()
    if not content:
        return False
    if not _ALREADY_LISTED_RE.search(content):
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


def _last_user_assistant(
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


def _topic_hint(prior_user: str, prior_assistant: str) -> str:
    blob = f"{prior_user} {prior_assistant}".lower()
    for label, pattern in (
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
    ):
        if re.search(pattern, blob, re.I):
            return label
    return (prior_user or "the service discussed above")[:120]


def has_substantive_prior_answer(history: Optional[List[Dict[str, str]]]) -> bool:
    """True if the last assistant turn was a real answer (not greeting / error stub)."""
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
    """
    Keyboard smash / empty meaning (e.g. 'ad sd sd', 'asdfgh').
    Not used for real short questions that contain service terms.
    """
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
    if re.search(
        r"enrol|admit|admission|id|tor|document|credential|sias|ictmo|"
        r"registrar|fee|step|irregular|transferee|returnee|shifter|parsu|psu|"
        r"diploma|transcript|clearance|freshman|freshmen|parsucat",
        q,
        re.I,
    ):
        return False
    words = re.findall(r"[A-Za-zÀ-ÿ0-9]+", q)
    if not words:
        return True
    # All tokens are 1–2 chars (e.g. "ad sd sd")
    if all(len(w) <= 2 for w in words):
        return True
    # Single long token with almost no vowels (keyboard mash)
    if len(words) == 1:
        w = words[0].lower()
        if len(w) >= 6:
            vowels = sum(1 for c in w if c in "aeiou")
            if vowels / len(w) <= 0.25:
                return True
    return False


LOW_SIGNAL_REPLY = (
    "I couldn't make out a ParSU Citizen's Charter question from that. "
    "Try asking about admission, enrollment, student ID, or document requests."
)

CLOSING_REPLY = (
    "Alright — you're all set. If you need anything else from the "
    "Citizen's Charter later, just ask."
)


def normalize_query(query: str) -> str:
    """Light spelling cleanup so retrieval matches charter terms."""
    q = (query or "").strip()
    if not q:
        return q
    for pattern, replacement in _QUERY_TYPO_FIXES:
        q = pattern.sub(replacement, q)
    return q


def boost_retrieval_query(query: str) -> str:
    """Add charter keywords so embeddings hit the right service section."""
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
    return q


def build_reaction_prompt(query: str) -> str:
    return (
        "The user sent a short reaction, doubt, or acknowledgement "
        f'(message: "{query}"), NOT a request to repeat the full procedure.\n'
        "Reply in 1–3 short sentences only.\n"
        "- Do NOT repeat the full summary, numbered steps, or required-documents list.\n"
        "- Do NOT start with Hello / Hi.\n"
        "- Do NOT ask 'Do you need more details about the required documents?'\n"
        "- Briefly confirm the prior answer is from the Citizen's Charter, or ask which "
        "single part they want clarified."
    )


def build_already_listed_prompt(query: str, topic: str) -> str:
    return (
        f'The user said "{query}" after you ALREADY listed the full required '
        f"documents for {topic}. Reply in 1–2 short sentences only.\n"
        "- Do NOT repeat the document list.\n"
        "- Do NOT ask 'Do you need more details about the required documents?' again.\n"
        "- Ask which single item they want clarified (form, receipt, Affidavit of Loss, "
        "or authorization letter), or invite a new question."
    )


def wants_document_list_again(
    query: str, history: Optional[List[Dict[str, str]]] = None
) -> bool:
    """
    True when we should expand into a FULL checklist.
    False when the last assistant message already listed documents and the user
    only said yes / more details again.
    """
    q = (query or "").strip()
    _, last_assistant = _last_user_assistant(history)
    already = assistant_already_listed_documents(last_assistant)

    if is_affirmative(q) and assistant_offered_more_detail(last_assistant):
        return not already

    if _DOC_REQUEST_RE.search(q) or (
        is_affirmative(q) and re.search(r"doc|detail|list|tell", q, re.I)
    ):
        # Explicit "tell me the documents" once is OK even if partial list existed;
        # only block if a full checklist was already given AND message is bare yes/more.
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


def expand_followup_query(query: str, history: Optional[List[Dict[str, str]]] = None) -> str:
    """
    Expand short follow-ups using the last user+assistant turn so retrieval
    and the model resolve references like 'what credentials?'.
    """
    q = (query or "").strip()
    if not q or not history:
        return q

    if is_closing_message(q):
        return q

    last_user, last_assistant = _last_user_assistant(history)
    if not last_user and not last_assistant:
        return q

    topic = _topic_hint(last_user, last_assistant)

    # "yes" after offer — only force full list if not already listed
    if is_affirmative(q) and assistant_offered_more_detail(last_assistant):
        if assistant_already_listed_documents(last_assistant):
            return q
        return (
            f"List ALL required documents and steps for {topic} from the "
            f"Citizen's Charter checklist. Include every item (forms, receipts, "
            f"IDs, Affidavit of Loss if applicable). Also state authorization "
            f"letter + valid ID when a parent/authorized representative claims. "
            f"Office and processing time if present. Do not omit items. "
            f"After listing, do NOT ask if they need more details about the "
            f"required documents; stop or ask which single item to clarify."
        )

    # Explicit ask for documents / more info on the same topic
    if wants_document_list_again(q, history):
        return (
            f"{q}\n\n"
            f"(User wants the FULL required-documents list for {topic}. "
            f"Previous user question: {last_user[:200]}. "
            f"Include every checklist item from CONTEXT, not only the "
            f"representative/authorization note. After listing, do NOT ask "
            f"'Do you need more details about the required documents?')"
        )

    # Pure reactions must not re-retrieve and restate the last full answer
    if is_conversational_reaction(q, history):
        return q

    word_count = len(q.split())
    looks_followup = word_count <= 10 or bool(_FOLLOWUP_RE.search(q))
    if not looks_followup:
        return q

    prior_user = last_user[:240]
    prior_bot = last_assistant[:400]
    return (
        f"{q}\n\n"
        f"(Follow-up about prior conversation on {topic}. "
        f"Previous user question: {prior_user}. "
        f"Previous assistant answer: {prior_bot})"
    )


GREETING_REPLY = (
    "Hello! I'm the ParSU Citicharbot. I can help with Partido State University "
    "Citizen's Charter topics like admission, enrollment, student ID, and document "
    "requests. What would you like to know?"
)


class ConversationalNvidiaLLM(LLM):
    """NVIDIA NIM chat LLM wrapper with short conversation memory."""

    client: Any = None
    model: str = DEFAULT_NVIDIA_MODEL
    conversation_history: List[Dict[str, str]] = []
    max_history_length: int = 5  # keep last 5 Q&A pairs

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        api_key = os.getenv("NVIDIA_API_KEY")
        if not api_key:
            raise ValueError("NVIDIA_API_KEY environment variable is required")

        model = os.getenv("NVIDIA_MODEL", DEFAULT_NVIDIA_MODEL)
        object.__setattr__(self, "model", model)
        object.__setattr__(
            self,
            "client",
            OpenAI(
                base_url="https://integrate.api.nvidia.com/v1",
                api_key=api_key,
                timeout=60.0,
            ),
        )
        object.__setattr__(self, "conversation_history", [])

    @property
    def _llm_type(self) -> str:
        return "conversational_nvidia"

    def add_to_history(self, user_message: str, assistant_response: str):
        self.conversation_history.append({"role": "user", "content": user_message})
        self.conversation_history.append(
            {"role": "assistant", "content": assistant_response}
        )
        if len(self.conversation_history) > self.max_history_length * 2:
            self.conversation_history = self.conversation_history[
                -(self.max_history_length * 2) :
            ]

    def clear_history(self):
        self.conversation_history = []

    def _call(self, prompt: str, stop: Optional[List[str]] = None, **kwargs) -> str:
        try:
            messages: List[Dict[str, str]] = []
            if self.conversation_history:
                messages.extend(self.conversation_history)
            messages.append({"role": "user", "content": prompt})

            request_kwargs: Dict[str, Any] = {
                "model": self.model,
                "messages": messages,
                "max_tokens": int(kwargs.get("max_tokens", 450)),
                "temperature": float(kwargs.get("temperature", 0.3)),
                "top_p": 0.7,
            }
            if stop:
                request_kwargs["stop"] = stop

            # DeepSeek-only: disable slow default thinking mode
            if "deepseek" in (self.model or "").lower():
                request_kwargs["extra_body"] = {
                    "chat_template_kwargs": {
                        "thinking": False,
                        "reasoning_effort": "none",
                    }
                }

            response = self.client.chat.completions.create(**request_kwargs)

            if response and response.choices:
                message = response.choices[0].message
                return (message.content or "").strip()
            return str(response)

        except Exception as e:
            raise RuntimeError(f"Error calling NVIDIA API: {e}")


def setup_llm():
    return ConversationalNvidiaLLM()


def setup_prompt_template():
    template = (
        "You are ParSU Citicharbot, a helpful assistant for Partido State University.\n\n"
        "Rules:\n"
        "1. Earlier chat messages are the conversation history. ALWAYS use them. "
        "Resolve follow-ups and short questions like 'what credentials?', 'how?', "
        "'that office', 'and then?' using the prior user/assistant turns BEFORE "
        "asking for clarification. Never open with Hello/Hi if history already exists.\n"
        "2. Match reply LENGTH to the user's intent:\n"
        "   - New procedure question → short summary, then numbered steps, required "
        "documents, and office when present in CONTEXT.\n"
        "   - User asks for required documents, says 'yes' to more details (and the "
        "list was NOT already given), or 'tell me the documents' → list the COMPLETE "
        "checklist from CONTEXT. Do NOT answer with only the authorization-letter "
        "line if more items exist.\n"
        "   - If you already listed the full checklist in a prior turn and the user "
        "says 'yes' / 'more details' again → do NOT repeat the list; ask which one "
        "item to clarify, or invite a new question.\n"
        "   - Follow-up asking for ONE other detail → answer only that detail.\n"
        "   - Short reaction/doubt only (e.g. 'huh?', 'weh di nga?') → 1–3 "
        "sentences; do not re-paste the full list unless they asked for it.\n"
        "3. For university procedures, requirements, fees, and offices, use the "
        "CONTEXT from the Citizen's Charter below, interpreted in light of the "
        "conversation history. Prefer the most specific matching service when "
        "the user already stated their situation: freshman / incoming freshmen / "
        "first-year → Incoming Freshmen (Undergrad) requirements; irregular → "
        "Enrolment for Irregular Students; etc. Do NOT answer a freshman question "
        "using only irregular/returnee/shifter context.\n"
        "3b. Never invent Facebook pages, websites, or bit.ly links that are not "
        "present in CONTEXT. If CONTEXT lacks the answer, say the charter excerpt "
        "on hand does not include that detail and suggest asking the Registrar — "
        "do not fabricate external URLs.\n"
        "4. Ask a clarifying question ONLY if both conversation history and CONTEXT "
        "still leave the request ambiguous (e.g. freshman vs transferee when never "
        "stated). Do NOT ask for clarification when the user already said they are "
        "an irregular / regular / transferee / returnee / shifter student, or when "
        "the prior turn already supplies the referent.\n"
        "5. If the question is unrelated to ParSU or the Citizen's Charter, briefly "
        "say you can't help with that topic, then redirect: admission, enrollment, "
        "student ID, document requests, and other charter services.\n"
        "6. Never invent fees, requirements, or offices not supported by CONTEXT or "
        "the prior assistant answer grounded in the charter. If unknown, say so "
        "briefly. Do NOT pitch unrelated services unless the user asks what else "
        "you can help with.\n"
        "7. Stay friendly. After delivering a COMPLETE required-documents checklist, "
        "do NOT ask 'Do you need any more details about the required documents?' "
        "Stop, or ask which single item to clarify. Never end every reply with the "
        "same follow-up question.\n\n"
        "CONTEXT:\n{context}\n\n"
        "USER QUERY:\n{query}"
    )
    return ChatPromptTemplate.from_template(template), StrOutputParser()


def _format_docs(docs) -> str:
    parts = []
    total = 0
    max_chars = 3500
    for doc in docs:
        text = (doc.page_content or "").strip()
        if not text:
            continue
        if total + len(text) > max_chars:
            remaining = max_chars - total
            if remaining > 100:
                parts.append(text[:remaining])
            break
        parts.append(text)
        total += len(text)
    return "\n\n---\n\n".join(parts)


def assemble_chain(retriever, prompt, llm, output_parser):
    return (
        {
            "context": retriever | RunnableLambda(_format_docs),
            "query": RunnablePassthrough(),
        }
        | prompt
        | llm
        | output_parser
    )
