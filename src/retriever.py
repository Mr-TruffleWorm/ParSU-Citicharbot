"""FAISS vector store + FastEmbed embeddings."""

from __future__ import annotations

import os
from pathlib import Path

from langchain_community.embeddings.fastembed import FastEmbedEmbeddings
from langchain_community.vectorstores import FAISS

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FASTEMBED_CACHE_DIR = PROJECT_ROOT / "models" / "fastembed_cache"
DEFAULT_EMBED_MODEL = "BAAI/bge-small-en-v1.5"


def create_embedding_model():
    FASTEMBED_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    os.environ.setdefault("FASTEMBED_CACHE_PATH", str(FASTEMBED_CACHE_DIR))

    return FastEmbedEmbeddings(
        model_name=DEFAULT_EMBED_MODEL,
        max_length=512,
        cache_dir=str(FASTEMBED_CACHE_DIR),
        normalize=True,
        batch_size=64,
        doc_embed_type="default",
    )


def create_vector_store(chunks, embeddings, persist_directory: str):
    index_file = os.path.join(persist_directory, "index.faiss")
    if os.path.exists(index_file):
        return FAISS.load_local(
            persist_directory,
            embeddings,
            allow_dangerous_deserialization=True,
        )

    vector_store = FAISS.from_documents(documents=chunks, embedding=embeddings)
    os.makedirs(persist_directory, exist_ok=True)
    vector_store.save_local(persist_directory)
    return vector_store


def setup_retriever(vector_store, k: int = 3):
    return vector_store.as_retriever(search_kwargs={"k": k})
