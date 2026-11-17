import hashlib
import json
import logging
import os
import pickle

from dotenv import load_dotenv

from src.data_processing import load_document, load_faq_documents, recursive_chunk
from src.retriever import create_embedding_model, create_vector_store, setup_retriever
from src.llm import (
    setup_llm,
    setup_prompt_template,
    assemble_chain,
    is_simple_greeting,
    is_conversational_reaction,
    is_affirmative,
    is_closing_message,
    has_substantive_prior_answer,
    is_low_signal_query,
    assistant_offered_more_detail,
    assistant_already_listed_documents,
    build_reaction_prompt,
    build_already_listed_prompt,
    _last_user_assistant,
    _topic_hint,
    GREETING_REPLY,
    LOW_SIGNAL_REPLY,
    CLOSING_REPLY,
    expand_followup_query,
    normalize_query,
    boost_retrieval_query,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)
load_dotenv()

DEFAULT_FAQ_PATH = "data/charter_faq.md"


class PSUChatBackend:
    def __init__(self, persist_directory="faiss_db"):
        """Initialize backend with conversation memory support."""
        self.chain = None
        self.llm = None
        self.persist_directory = persist_directory
        self.chunks = None
        self.vector_store = None
        self.is_initialized = False
        self.chunks_path = os.path.join(self.persist_directory, "chunks.pkl")
        self.manifest_path = os.path.join(self.persist_directory, "source_manifest.json")

        os.makedirs(self.persist_directory, exist_ok=True)

    def _save_chunks(self, chunks):
        with open(self.chunks_path, "wb") as f:
            pickle.dump(chunks, f)

    def _load_chunks(self):
        if not os.path.exists(self.chunks_path):
            return None
        with open(self.chunks_path, "rb") as f:
            return pickle.load(f)

    def _source_paths(self, pdf_path: str, faq_path: str):
        paths = []
        if pdf_path:
            paths.append(pdf_path)
        if faq_path and os.path.exists(faq_path):
            paths.append(faq_path)
        return paths

    def _file_fingerprint(self, path: str) -> dict:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                h.update(block)
        return {
            "path": path.replace("\\", "/"),
            "size": os.path.getsize(path),
            "mtime": os.path.getmtime(path),
            "sha256": h.hexdigest(),
        }

    def _build_manifest(self, pdf_path: str, faq_path: str) -> dict:
        files = []
        for path in self._source_paths(pdf_path, faq_path):
            if os.path.exists(path):
                files.append(self._file_fingerprint(path))
        return {"version": 1, "files": files}

    def _manifest_matches(self, expected: dict) -> bool:
        if not os.path.exists(self.manifest_path):
            return False
        try:
            with open(self.manifest_path, "r", encoding="utf-8") as f:
                current = json.load(f)
        except (OSError, json.JSONDecodeError):
            return False
        return current == expected

    def _save_manifest(self, manifest: dict):
        with open(self.manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)

    def _clear_index(self):
        """Remove FAISS + chunk cache so knowledge sources rebuild cleanly."""
        for name in ("index.faiss", "index.pkl", "chunks.pkl", "source_manifest.json"):
            path = os.path.join(self.persist_directory, name)
            if os.path.isfile(path):
                os.remove(path)
                logger.info("Removed stale index file: %s", path)

    def initialize_system(
        self,
        pdf_path="data/charter_data.pdf",
        faq_path=DEFAULT_FAQ_PATH,
    ):
        """Initialize once: rebuild FAISS when PDF/FAQ fingerprints change."""
        try:
            logger.info("Initializing the system...")

            nvidia_api_key = os.getenv("NVIDIA_API_KEY")
            if not nvidia_api_key:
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
                    logger.info(
                        "Knowledge sources changed (PDF/FAQ). Rebuilding FAISS index..."
                    )
                    self._clear_index()
                else:
                    logger.info("Building new FAISS index from PDF + curated FAQ...")

                faq_docs = load_faq_documents(faq_path) if faq_path else []
                pdf_docs = load_document(pdf_path)
                # Keep curated FAQ sections whole; only split noisy PDF pages
                self.chunks = list(faq_docs) + recursive_chunk(pdf_docs)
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
                logger.info("Loading existing FAISS index from %s", self.persist_directory)
                self.vector_store = create_vector_store([], embeddings, self.persist_directory)
                self.chunks = self._load_chunks()
                if self.chunks is None:
                    logger.info("Chunk cache missing; reparsing PDF+FAQ for cache...")
                    faq_docs = load_faq_documents(faq_path) if faq_path else []
                    pdf_docs = load_document(pdf_path)
                    self.chunks = list(faq_docs) + recursive_chunk(pdf_docs)
                    self._save_chunks(self.chunks)

            logger.info("Setting up retriever + LLM chain...")
            retriever = setup_retriever(self.vector_store, k=5)
            self.llm = setup_llm()
            prompt, output_parser = setup_prompt_template()
            self.chain = assemble_chain(retriever, prompt, self.llm, output_parser)

            self.is_initialized = True
            logger.info("System initialized successfully!")
            return True, "System initialized successfully!"
        except Exception as e:
            logger.error("Error during initialization: %s", str(e), exc_info=True)
            return False, f"Error during initialization: {str(e)}"

    def generate_response(self, query):
        if not self.chain:
            logger.warning("Attempt to generate response with uninitialized system")
            return False, "System not initialized. Please initialize first."

        try:
            logger.info(
                "Generating response for query: %s",
                query[:50] + "..." if len(query) > 50 else query,
            )

            # Greetings don't need RAG + NVIDIA (instant local reply)
            if is_simple_greeting(query):
                if self.llm and hasattr(self.llm, "add_to_history"):
                    self.llm.add_to_history(query, GREETING_REPLY)
                return True, GREETING_REPLY

            cleaned = normalize_query(query)
            history = (
                list(self.llm.conversation_history)
                if self.llm and hasattr(self.llm, "conversation_history")
                else []
            )

            # Gibberish / empty meaning — local redirect, no NVIDIA call
            if is_low_signal_query(cleaned):
                logger.info("Low-signal query; local redirect")
                if self.llm and hasattr(self.llm, "add_to_history"):
                    self.llm.add_to_history(query, LOW_SIGNAL_REPLY)
                return True, LOW_SIGNAL_REPLY

            # "nothing more" / "that's all" — close without dumping the list
            if is_closing_message(cleaned) and has_substantive_prior_answer(history):
                logger.info("Closing path; local goodbye")
                if self.llm and hasattr(self.llm, "add_to_history"):
                    self.llm.add_to_history(query, CLOSING_REPLY)
                return True, CLOSING_REPLY

            last_user, last_assistant = _last_user_assistant(history)

            # "yes" after offer, but checklist already given — don't loop
            if (
                is_affirmative(cleaned)
                and assistant_offered_more_detail(last_assistant)
                and assistant_already_listed_documents(last_assistant)
            ):
                logger.info("Already-listed path; skip checklist dump")
                topic = _topic_hint(last_user, last_assistant)
                response = self.llm._call(
                    build_already_listed_prompt(cleaned, topic),
                    max_tokens=100,
                    temperature=0.2,
                )
                if self.llm and hasattr(self.llm, "add_to_history"):
                    self.llm.add_to_history(query, response)
                return True, response

            # Short reactions only after a real prior answer (not greeting-only)
            if is_conversational_reaction(cleaned, history) and has_substantive_prior_answer(
                history
            ):
                logger.info("Short reaction path (no full RAG restatement)")
                response = self.llm._call(
                    build_reaction_prompt(cleaned),
                    max_tokens=120,
                    temperature=0.2,
                )
                if self.llm and hasattr(self.llm, "add_to_history"):
                    self.llm.add_to_history(query, response)
                return True, response

            retrieval_query = boost_retrieval_query(
                expand_followup_query(cleaned, history)
            )
            if retrieval_query != query:
                logger.info("Retrieval query: %s", retrieval_query[:160])

            response = self.chain.invoke(retrieval_query)
            if self.llm and hasattr(self.llm, "add_to_history"):
                # Store the user's original words, not the expanded retrieval query
                self.llm.add_to_history(query, response)
            return True, response
        except Exception as e:
            logger.error("Error generating response: %s", str(e), exc_info=True)
            return False, f"Error generating response: {str(e)}"

    def clear_conversation_history(self):
        if self.llm and hasattr(self.llm, "clear_history"):
            self.llm.clear_history()
            return True, "Conversation history cleared"
        return False, "No conversation history to clear"

    def get_conversation_history(self):
        if self.llm and hasattr(self.llm, "conversation_history"):
            return self.llm.conversation_history
        return []
