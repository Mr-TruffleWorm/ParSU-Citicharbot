# ParSU Citicharbot

RAG chatbot for Partido State University Citizen Charter services — admissions, enrollment, IDs, and related campus transactions.

Answers are grounded in the Citizen Charter PDF plus a curated FAQ for common questions. Coverage depends on those sources and retrieval quality; verify critical requirements with official ParSU offices.

## Tech stack

| Layer | Tools |
|-------|--------|
| Frontend | Vue 3, Vite, Tailwind CSS, Lucide |
| Backend | FastAPI, Uvicorn |
| RAG | LangChain, FAISS, FastEmbed, pypdf |
| LLM | NVIDIA NIM (`nvidia/nemotron-3.5-bolt-e4b` by default) |

## Prerequisites

- Python 3.10+
- Node.js 18+
- NVIDIA API key from [build.nvidia.com/settings](https://build.nvidia.com/settings)

## Setup

```powershell
git clone https://github.com/YOUR_USER/ParSU-Citicharbot.git
cd ParSU-Citicharbot

python -m venv env
.\env\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

copy .env.example .env
# Edit .env and set NVIDIA_API_KEY

cd frontend
npm install
cd ..
```

Use a **chat** model in `.env`, not a reranker. Never commit `.env`.

## Run

**Terminal 1 — API**

```powershell
.\env\Scripts\activate
uvicorn backend.main:app --reload --port 8000
```

**Terminal 2 — UI**

```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173`. The UI calls `http://localhost:8000/api/chat`.

## Notes

- First start may download the embedding model and build `faiss_db/`.
- Later starts reuse `models/fastembed_cache/` and `faiss_db/`.
- After changing the PDF, FAQ, or embedding model, delete `faiss_db/` so the index rebuilds.

## Layout

```text
backend/              FastAPI API (`/api/chat`, `/api/health`)
frontend/             Vue 3 + Vite UI
src/
  chat_backend.py     RAG orchestration
  conversation.py     Intent / follow-up helpers
  documents.py        PDF + FAQ loading
  retriever.py        FAISS + FastEmbed
  llm.py              NVIDIA NIM client + chain
  prompts.py          System / short-path prompts
data/                 FAQ + charter PDF
scripts/              PDF OCR / audit helpers
```
