"""FastAPI wrapper around existing PSUChatBackend (does not modify src/)."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from threading import Lock
from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from src.backend_config import PSUChatBackend

logger = logging.getLogger(__name__)

FRIENDLY_ERROR = "Sorry, I couldn't find an answer right now. Please try again."
NOT_READY = "The chatbot is not ready yet. Please try again in a moment."

# Shared RAG instance (filled in lifespan)
_backend: PSUChatBackend | None = None
_init_ok: bool = False
_init_detail: str = "not started"
_lock = Lock()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _backend, _init_ok, _init_detail
    _backend = PSUChatBackend()
    ok, detail = _backend.initialize_system()
    _init_ok = bool(ok)
    _init_detail = detail or ("ok" if ok else "initialization failed")
    if not _init_ok:
        logger.error("RAG initialization failed: %s", _init_detail)
    else:
        logger.info("RAG initialized: %s", _init_detail)
    yield


app = FastAPI(title="ParSU Citicharbot API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class HistoryItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    history: list[HistoryItem] = Field(default_factory=list, max_length=10)


class ChatResponse(BaseModel):
    ok: bool
    answer: str


class HealthResponse(BaseModel):
    status: Literal["ok", "error"]
    detail: str


def _apply_history_and_generate(question: str, history: list[dict]) -> tuple[bool, str]:
    """Set llm.conversation_history then call generate_response under the lock."""
    with _lock:
        if not _init_ok or _backend is None:
            return False, NOT_READY

        # Match ConversationalNvidiaLLM: last 5 Q&A pairs = last 10 messages
        trimmed = history[-10:]
        if _backend.llm is not None:
            _backend.llm.conversation_history = [
                {"role": item["role"], "content": item["content"]} for item in trimmed
            ]

        return _backend.generate_response(question)


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    if _init_ok:
        return HealthResponse(status="ok", detail=_init_detail)
    return HealthResponse(status="error", detail=_init_detail)


@app.post("/api/chat", response_model=ChatResponse)
async def chat(body: ChatRequest) -> ChatResponse:
    try:
        history = [item.model_dump() for item in body.history][-10:]
        ok, answer = await run_in_threadpool(
            _apply_history_and_generate, body.question, history
        )
        if not ok:
            logger.error("generate_response failed: %s", answer)
            return ChatResponse(ok=False, answer=FRIENDLY_ERROR)
        return ChatResponse(ok=True, answer=answer)
    except Exception:
        logger.exception("Unhandled error in /api/chat")
        return ChatResponse(ok=False, answer=FRIENDLY_ERROR)
