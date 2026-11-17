import os
from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

DEFAULT_FAQ_PATH = "data/charter_faq.md"


def load_document(pdf_path):
    """Load a PDF document using PyPDFLoader."""
    loader = PyPDFLoader(pdf_path)
    return loader.load()


def load_faq_documents(faq_path: str = DEFAULT_FAQ_PATH):
    """
    Load curated markdown FAQ as one Document per ## section.
    Returns [] if the file is missing.
    """
    path = Path(faq_path)
    if not path.exists():
        return []

    text = path.read_text(encoding="utf-8")
    sections: list[Document] = []
    current_title = "Charter FAQ"
    current_parts: list[str] = []

    def flush():
        body = "\n".join(current_parts).strip()
        if not body:
            return
        sections.append(
            Document(
                page_content=body,
                metadata={
                    "source": str(path).replace("\\", "/"),
                    "title": current_title,
                    "kind": "curated_faq",
                },
            )
        )

    for line in text.splitlines():
        if line.startswith("## "):
            flush()
            current_title = line[3:].strip() or "Charter FAQ"
            current_parts = [line]
        else:
            current_parts.append(line)
    flush()
    return sections


def load_knowledge_documents(
    pdf_path: str = "data/charter_data.pdf",
    faq_path: str = DEFAULT_FAQ_PATH,
):
    """PDF pages + curated FAQ sections (FAQ first so rebuilds always include it)."""
    docs = []
    if faq_path and os.path.exists(faq_path):
        docs.extend(load_faq_documents(faq_path))
    if pdf_path and os.path.exists(pdf_path):
        docs.extend(load_document(pdf_path))
    return docs


def recursive_chunk(data, chunk_size=600, chunk_overlap=100):
    """Split loaded document into chunks using RecursiveCharacterTextSplitter."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    return splitter.split_documents(data)
