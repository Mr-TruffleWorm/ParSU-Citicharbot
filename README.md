# ParSU Citicharbot

RAG chatbot for Citizen Charter services — admissions, enrollment, IDs, and related campus transactions.

Ask in plain language; answers are grounded in the university Citizen Charter (PDF + curated FAQ).

## Features

- Chat UI built with Vue 3, Vite, and Tailwind CSS
- FastAPI backend for `/api/chat`
- Retrieval-Augmented Generation (RAG) over Citizen Charter content
- FAISS vector index with FastEmbed embeddings
- NVIDIA NIM chat models (OpenAI-compatible API)
- Follow-up context from recent messages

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
- NVIDIA API
## Setup

### 1. Clone and Python env

```powershell
git clone https://github.com/YOUR_USER/ParSU-Citicharbot.git
cd ParSU-Citicharbot

python -m venv env
.\env\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt