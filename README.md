# ParSU Citicharbot

RAG chatbot for Partido State University Citizen Charter services and transactions.

## Setup

Create and activate a virtual environment:

```powershell
python -m venv env
.\env\Scripts\activate
```

Install dependencies (lean set: Streamlit + LangChain RAG + FAISS + NVIDIA OpenAI client + pypdf):

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Create a `.env` file in the project root (copy from `.env.example`):

```env
NVIDIA_API_KEY=nvapi-your-key-here
NVIDIA_MODEL=nvidia/nemotron-3.5-bolt-e4b
```

Get an API key from [build.nvidia.com/settings](https://build.nvidia.com/settings).  
Default LLM: `nvidia/nemotron-3.5-bolt-e4b` (fast chat model).  
Do **not** use rerank models like `nemotron-3.5-rerank-8b` — those only score documents, they cannot chat.

If you change the embedding model, delete `faiss_db/` once so the index rebuilds.

## Performance / caching

These are downloaded or built **once**, then reused:

| Artifact | Path | Purpose |
|----------|------|---------|
| Embedding model | `models/fastembed_cache/` | ONNX embedder (~70MB) |
| Vector index | `faiss_db/` | FAISS + chunk cache |
| App backend | `@st.cache_resource` | Init once per server process |

First start can take a while (download + index build). Later starts should skip the download if `models/fastembed_cache/` exists.

Chat latency is mostly the **NVIDIA API** (network + model queue), not local RAG.

## Run

```powershell
python -m streamlit run app.py
```
