"""RAG backend: index charter sources and answer chat turns."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import pickle

from dotenv import load_dotenv

from src.conversation import (
    CLOSING_REPLY,
    GREETING_REPLY,
    LOW_SIGNAL_REPLY,
    assistant_already_listed_documents,
    assistant_offered_more_detail,
    boost_retrieval_query,
    expand_followup_query,
    has_substantive_prior_answer,
    is_affirmative,
    is_closing_message,
    is_conversational_reaction,
    is_low_signal_query,
    is_simple_greeting,
    last_user_assistant,
    normalize_query,
    topic_hint,
)
from src.documents import (
    DEFAULT_FAQ_PATH,
    DEFAULT_PDF_PATH,
    load_document,
    load_faq_documents,
    recursive_chunk,
)
from src.llm import assemble_chain, setup_llm, setup_prompt_template
from src.prompts import build_already_listed_prompt, build_reaction_prompt
from src.retriever import create_embedding_model, create_vector_store, setup_retriever

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)
load_dotenv()

INDEX_FILES = ("index.faiss", "index.pkl", "chunks.pkl", "source_manifest.json")


class PSUChatBackend:
    def __init__(self, persist_directory: str = "faiss_db"):
        self.persist_directory = persist_directory
        self.chunks_path = os.path.join(persist_directory, "chunks.pkl")
        self.manifest_path = os.path.join(persist_directory, "source_manifest.json")

        self.chain = None
        self.llm = None
        self.chunks = None
        self.vector_store = None
        self.is_initialized = False

        os.makedirs(self.persist_directory, exist_ok=True)

    def _save_chunks(self, chunks) -> None:
        with open(self.chunks_path, "wb") as handle:
            pickle.dump(chunks, handle)

    def _load_chunks(self):
        if not os.path.exists(self.chunks_path):
            return None
        with open(self.chunks_path, "rb") as handle:
            return pickle.load(handle)

    def _source_paths(self, pdf_path: str, faq_path: str) -> list[str]:
        paths = []
        if pdf_path:
            paths.append(pdf_path)
        if faq_path and os.path.exists(faq_path):
            paths.append(faq_path)
        return paths

    def _file_fingerprint(self, path: str) -> dict:
        digest = hashlib.sha256()
        with open(path, "rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        return {
            "path": path.replace("\\", "/"),
            "size": os.path.getsize(path),
            "mtime": os.path.getmtime(path),
            "sha256": digest.hexdigest(),
        }

    def _build_manifest(self, pdf_path: str, faq_path: str) -> dict:
        files = [
            self._file_fingerprint(path)
            for path in self._source_paths(pdf_path, faq_path)
            if os.path.exists(path)
        ]
        return {"version": 1, "files": files}

    def _manifest_matches(self, expected: dict) -> bool:
        if not os.path.exists(self.manifest_path):
            return False
        try:
            with open(self.manifest_path, "r", encoding="utf-8") as handle:
                current = json.load(handle)
        except (OSError, json.JSONDecodeError):
            return False
        return current == expected

    def _save_manifest(self, manifest: dict) -> None:
        with open(self.manifest_path, "w", encoding="utf-8") as handle:
            json.dump(manifest, handle, indent=2)

    def _clear_index(self) -> None:
        for name in INDEX_FILES:
            path = os.path.join(self.persist_directory, name)
            if os.path.isfile(path):
                os.remove(path)
                logger.info("Removed stale index file: %s", path)

    def _load_source_chunks(self, pdf_path: str, faq_path: str):
        faq_docs = load_faq_documents(faq_path) if faq_path else []
        pdf_docs = load_document(pdf_path)
        return list(faq_docs) + recursive_chunk(pdf_docs)

    def _remember(self, query: str, reply: str) -> None:
        if self.llm:
            self.llm.add_to_history(query, reply)

    def initialize_system(
        self,
        pdf_path: str = DEFAULT_PDF_PATH,
        faq_path: str = DEFAULT_FAQ_PATH,
    ):
        try:
            logger.info("Initializing the system...")

            if not os.getenv("NVIDIA_API_KEY"):
                return False, "NVIDIA API key not found. Set NVIDIA_API_KEY in your .env file."

            if not os.path.exists(pdf_path):
                return False, f"PDF file not found at {pdf_path}"

            embeddings = create_embedding_model()
            index_file = os.path.join(self.persist_directory, "index.faiss")
            manifest = self._build_manifest(pdf_path, faq_path)
            needs_rebuild = (not os.path.exists(index_file)) or (
                not self._manifest_matches(manifest)
            )

            if needs_rebuild:
                if os.path.exists(index_file):
                    logger.info("Knowledge sources changed; rebuilding FAISS index...")
                    self._clear_index()
                else:
                    logger.info("Building FAISS index from PDF + FAQ...")

                self.chunks = self._load_source_chunks(pdf_path, faq_path)
                if not self.chunks:
                    return False, "No documents loaded from PDF/FAQ."

                self._save_chunks(self.chunks)
                self.vector_store = create_vector_store(
                    self.chunks, embeddings, self.persist_directory
                )
                self._save_manifest(manifest)
                logger.info(
                    "Indexed %s chunks from %s source file(s)",
                    len(self.chunks),
                    len(manifest.get("files", [])),
                )
            else:
                logger.info("Loading FAISS index from %s", self.persist_directory)
                self.vector_store = create_vector_store(
                    [], embeddings, self.persist_directory
                )
                self.chunks = self._load_chunks()
                if self.chunks is None:
                    self.chunks = self._load_source_chunks(pdf_path, faq_path)
                    self._save_chunks(self.chunks)

            retriever = setup_retriever(self.vector_store, k=5)
            self.llm = setup_llm()
            prompt, output_parser = setup_prompt_template()
            self.chain = assemble_chain(retriever, prompt, self.llm, output_parser)
            self.is_initialized = True
            logger.info("System initialized successfully")
            return True, "System initialized successfully!"
        except Exception as exc:
            logger.error("Error during initialization: %s", str(exc), exc_info=True)
            return False, f"Error during initialization: {str(exc)}"

    def generate_response(self, query: str):
        if not self.chain or not self.llm:
            return False, "System not initialized. Please initialize first."

        try:
            preview = query[:50] + ("..." if len(query) > 50 else "")
            logger.info("Generating response for query: %s", preview)

            cleaned = normalize_query(query)
            history = list(self.llm.conversation_history)

            if is_simple_greeting(query):
                if not history:
                    self._remember(query, GREETING_REPLY)
                    return True, GREETING_REPLY
                if has_substantive_prior_answer(history):
                    response = self.llm._call(
                        build_reaction_prompt(cleaned),
                        max_tokens=80,
                        temperature=0.2,
                    )
                    self._remember(query, response)
                    return True, response
                again = (
                    "Hi again — what Citizen's Charter service can I help you with "
                    "(admission, enrollment, library, dental, IDs, and more)?"
                )
                self._remember(query, again)
                return True, again

            if is_low_signal_query(cleaned):
                self._remember(query, LOW_SIGNAL_REPLY)
                return True, LOW_SIGNAL_REPLY

            if is_closing_message(cleaned) and has_substantive_prior_answer(history):
                self._remember(query, CLOSING_REPLY)
                return True, CLOSING_REPLY

            last_user, last_assistant = last_user_assistant(history)

            if (
                is_affirmative(cleaned)
                and assistant_offered_more_detail(last_assistant)
                and assistant_already_listed_documents(last_assistant)
            ):
                response = self.llm._call(
                    build_already_listed_prompt(
                        cleaned, topic_hint(last_user, last_assistant)
                    ),
                    max_tokens=100,
                    temperature=0.2,
                )
                self._remember(query, response)
                return True, response

            if is_conversational_reaction(cleaned, history) and has_substantive_prior_answer(
                history
            ):
                response = self.llm._call(
                    build_reaction_prompt(cleaned),
                    max_tokens=120,
                    temperature=0.2,
                )
                self._remember(query, response)
                return True, response

            retrieval_query = boost_retrieval_query(
                expand_followup_query(cleaned, history)
            )
            response = self.chain.invoke(retrieval_query)
            self._remember(query, response)
            return True, response
        except Exception as exc:
            logger.error("Error generating response: %s", str(exc), exc_info=True)
            return False, f"Error generating response: {str(exc)}"
