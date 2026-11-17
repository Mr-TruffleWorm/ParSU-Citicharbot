"""Load and chunk charter PDF + curated FAQ markdown."""

from __future__ import annotations

from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

DEFAULT_FAQ_PATH = "data/charter_faq.md"
DEFAULT_PDF_PATH = "data/charter_data.pdf"


def load_document(pdf_path: str):
    return PyPDFLoader(pdf_path).load()


def load_faq_documents(faq_path: str = DEFAULT_FAQ_PATH) -> list[Document]:
    path = Path(faq_path)
    if not path.exists():
        return []

    text = path.read_text(encoding="utf-8")
    sections: list[Document] = []
    current_title = "Charter FAQ"
    current_parts: list[str] = []

    def flush() -> None:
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


def recursive_chunk(data, chunk_size: int = 600, chunk_overlap: int = 100):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    return splitter.split_documents(data)
