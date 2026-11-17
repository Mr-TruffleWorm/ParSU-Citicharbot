"""
Audit extractable text quality per PDF page.

Usage (venv active, from project root):
  python scripts/audit_pdf_text.py
  python scripts/audit_pdf_text.py --pdf data/charter_data.pdf
"""

from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path

from pypdf import PdfReader

WEAK_CHARS = 80
TOPICS = [
    "irregular",
    "ictmo",
    "sias",
    "enrolment",
    "enrollment",
    "student id",
    "credentials",
    "evaluation",
    "registrar",
    "transferee",
    "returnee",
    "shifter",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit PDF page text density")
    parser.add_argument("--pdf", default="data/charter_data.pdf")
    parser.add_argument("--out-dir", default="data")
    parser.add_argument("--weak-chars", type=int, default=WEAK_CHARS)
    args = parser.parse_args()

    pdf_path = Path(args.pdf)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if not pdf_path.exists():
        print(f"PDF not found: {pdf_path}")
        return 1

    reader = PdfReader(str(pdf_path))
    empty: list[int] = []
    weak: list[int] = []
    lengths: list[int] = []
    topic_hits: dict[str, list[tuple[int, str]]] = {t: [] for t in TOPICS}

    for i, page in enumerate(reader.pages):
        page_no = i + 1
        raw = page.extract_text() or ""
        text = re.sub(r"\s+", " ", raw).strip()
        n = len(text)
        lengths.append(n)
        if n == 0:
            empty.append(page_no)
        elif n < args.weak_chars:
            weak.append(page_no)

        lower = text.lower()
        for topic in TOPICS:
            if topic in lower and len(topic_hits[topic]) < 8:
                idx = lower.find(topic)
                start = max(0, idx - 80)
                end = min(len(text), idx + 200)
                topic_hits[topic].append((page_no, text[start:end]))

    audit_path = out_dir / "ocr_page_audit.txt"
    hits_path = out_dir / "ocr_topic_hits.txt"

    avg = (sum(lengths) / len(lengths)) if lengths else 0
    lines = [
        f"PDF: {pdf_path}",
        f"Pages: {len(lengths)}",
        f"Empty (0 chars): {len(empty)}",
        f"Weak (<{args.weak_chars} chars): {len(weak)}",
        f"Avg chars/page: {avg:.1f}",
        f"Median chars/page: {sorted(lengths)[len(lengths)//2] if lengths else 0}",
        "",
        "Empty page numbers:",
        ", ".join(map(str, empty)) or "(none)",
        "",
        "Weak page numbers:",
        ", ".join(map(str, weak)) or "(none)",
        "",
        "Char-length histogram (bucket:count):",
    ]
    buckets = Counter()
    for n in lengths:
        if n == 0:
            buckets["0"] += 1
        elif n < 80:
            buckets["1-79"] += 1
        elif n < 200:
            buckets["80-199"] += 1
        elif n < 500:
            buckets["200-499"] += 1
        else:
            buckets["500+"] += 1
    for key in ["0", "1-79", "80-199", "200-499", "500+"]:
        lines.append(f"  {key}: {buckets[key]}")

    audit_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    hit_lines = [f"PDF: {pdf_path}", ""]
    for topic in TOPICS:
        hits = topic_hits[topic]
        hit_lines.append(f"=== {topic} ({len(hits)} sample hits) ===")
        if not hits:
            hit_lines.append("(no matches)")
        for page_no, snippet in hits:
            hit_lines.append(f"[page {page_no}] {snippet}")
        hit_lines.append("")

    hits_path.write_text("\n".join(hit_lines) + "\n", encoding="utf-8")

    print(f"Wrote {audit_path}")
    print(f"Wrote {hits_path}")
    print(
        f"Summary: {len(lengths)} pages, {len(empty)} empty, "
        f"{len(weak)} weak (<{args.weak_chars})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
