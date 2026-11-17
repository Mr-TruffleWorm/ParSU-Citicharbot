import os
from pathlib import Path
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings.fastembed import FastEmbedEmbeddings

# Permanent project cache (NOT Windows Temp — Temp can be wiped and forces re-download)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
FASTEMBED_CACHE_DIR = PROJECT_ROOT / "models" / "fastembed_cache"


def create_embedding_model():
    """
    Download embedding model once into models/fastembed_cache, then reuse it.
    First run: downloads ~60–70MB. Later runs: load from disk only.
    """
    FASTEMBED_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    # Quiet Windows symlink warnings (cache still works without symlinks)
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    os.environ.setdefault("FASTEMBED_CACHE_PATH", str(FASTEMBED_CACHE_DIR))

    return FastEmbedEmbeddings(
        model_name="BAAI/bge-small-en-v1.5",
        max_length=512,
        cache_dir=str(FASTEMBED_CACHE_DIR),
        normalize=True,
        batch_size=64,
        doc_embed_type="default",
    )


def create_vector_store(chunks, embeddings, persist_directory):
    """Create or load a FAISS vector store with FastEmbed."""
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
    """FAISS-only retriever (faster than ensemble FAISS+BM25 for a single PDF)."""
    return vector_store.as_retriever(search_kwargs={"k": k})
