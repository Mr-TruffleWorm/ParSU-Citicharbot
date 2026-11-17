"""NVIDIA NIM chat model and LangChain RAG chain wiring."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from langchain.llms.base import LLM
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda, RunnablePassthrough
from openai import OpenAI

from src.prompts import SYSTEM_PROMPT

DEFAULT_NVIDIA_MODEL = "nvidia/nemotron-3.5-bolt-e4b"
_CONTEXT_CHAR_LIMIT = 3500


class ConversationalNvidiaLLM(LLM):
    client: Any = None
    model: str = DEFAULT_NVIDIA_MODEL
    conversation_history: List[Dict[str, str]] = []
    max_history_length: int = 5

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

    def add_to_history(self, user_message: str, assistant_response: str) -> None:
        self.conversation_history.append({"role": "user", "content": user_message})
        self.conversation_history.append(
            {"role": "assistant", "content": assistant_response}
        )
        max_messages = self.max_history_length * 2
        if len(self.conversation_history) > max_messages:
            self.conversation_history = self.conversation_history[-max_messages:]

    def clear_history(self) -> None:
        self.conversation_history = []

    def _call(
        self, prompt: str, stop: Optional[List[str]] = None, **kwargs
    ) -> str:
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

        try:
            response = self.client.chat.completions.create(**request_kwargs)
        except Exception as exc:
            raise RuntimeError(f"Error calling NVIDIA API: {exc}") from exc

        if response and response.choices:
            return (response.choices[0].message.content or "").strip()
        return str(response)


def setup_llm() -> ConversationalNvidiaLLM:
    return ConversationalNvidiaLLM()


def setup_prompt_template():
    prompt = ChatPromptTemplate.from_template(SYSTEM_PROMPT)
    return prompt, StrOutputParser()


def _format_docs(docs) -> str:
    parts = []
    total = 0
    for doc in docs:
        text = (doc.page_content or "").strip()
        if not text:
            continue
        if total + len(text) > _CONTEXT_CHAR_LIMIT:
            remaining = _CONTEXT_CHAR_LIMIT - total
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
