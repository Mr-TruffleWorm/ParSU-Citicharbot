# ParSU Citicharbot

ParSU Citicharbot is a local retrieval-augmented chat application for Partido State University Citizen's Charter services. Students and other clients can ask about procedures such as admission, enrollment, student records, library transactions, and clinic services. Answers are drawn from the charter PDF and a curated FAQ, then written by a chat model.

The application is a campus information assistant. It does not replace the Registrar, library, clinic, or any other university office. Confirm requirements, fees, and deadlines with the responsible office before acting on them.

## Overview

The project is for people who need a faster way to look up Citizen's Charter procedures, and for developers who want to run or maintain that assistant locally.

The browser UI keeps one or more conversations on the device. Each question is sent to a FastAPI service, which either answers short conversational turns directly or retrieves relevant charter passages and asks NVIDIA NIM to answer from that context.

Main capabilities:

- Chat grounded in `data/charter_data.pdf` and `data/charter_faq.md`
- Follow-up handling for short replies such as "yes", "what about the steps?", and role clarifications such as "I am a student"
- A Vue interface for multiple local conversations, with Markdown answers and a retry path when a request fails

Coverage depends on the source files and on what the retriever returns. The curated FAQ currently expands these topics: incoming freshman registration, regular, irregular, transferee, returnee, and shifter enrollment, adding or dropping subjects, diploma re-issuance, ICTMO and SIAS notes, borrowing and returning library books, and dental consultation.

## Table of Contents

- [Features](#features)
- [Screenshots](#screenshots)
- [Tech Stack](#tech-stack)
- [System Architecture](#system-architecture)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Environment Variables](#environment-variables)
- [How to Use](#how-to-use)
- [API Reference](#api-reference)
- [Database Design](#database-design)
- [Security](#security)
- [Testing](#testing)
- [Deployment](#deployment)
- [Limitations](#limitations)
- [Contributing](#contributing)
- [License](#license)
- [Author](#author)

## Features

### Chat interface

- Branded chat layout with the university seal, navy and gold theme, and a Public Sans typeface
- Conversation sidebar on desktop, including collapse to a rail, and a slide-over list on narrow screens
- New chat, switch chat, and delete chat, with titles taken from the first question
- Markdown rendering for assistant replies, including lists and links
- Typing indicator, a 60-second client timeout, and a Retry button when a reply fails
- Enter sends a message; Shift+Enter inserts a line break
- Client-side limit of 1,000 characters per question, matching the API

### Conversation handling

- Direct replies for greetings, closings, and short reactions, so those turns do not run retrieval
- Light typo normalization for common enrollment terms before search
- Follow-up expansion that carries the previous topic into the retrieval query
- Extra query hints for freshman registration, ParSUCAT, library borrow and return, and dental services
- Separate handling when the user asks for staff or agency actions, or states that they are a student or university personnel

### Retrieval and answers

- Startup load of the charter PDF and the curated FAQ
- FAQ sections indexed as whole notes; PDF text split into overlapping chunks
- Local FAISS index with FastEmbed embeddings (`BAAI/bge-small-en-v1.5`)
- Automatic index rebuild when the PDF or FAQ file fingerprint changes
- Top 5 retrieved passages, trimmed to about 3,500 characters of context
- System prompt that tells the model to stay with the retrieved context and to avoid invented fees, requirements, offices, and links

### Maintainer utilities

- `scripts/audit_pdf_text.py` reports weak or empty PDF pages and writes audit text under `data/`
- `scripts/ocr_charter.ps1` can OCR a scanned charter with OCRmyPDF, Tesseract, and Ghostscript

Those scripts are optional. Their extra tools are not installed by `requirements.txt`.

## Screenshots

Screenshot files are not in the repository. Add images under `docs/screenshots/`, then replace each HTML comment with the Markdown image on that row.

| Screen | Image |
| --- | --- |
| Desktop chat | <!-- ![Desktop chat](docs/screenshots/chat-desktop.png) --> |
| Narrow-screen conversation list | <!-- ![Narrow-screen conversation list](docs/screenshots/chat-mobile.png) --> |

## Tech Stack

| Category | Technology |
| --- | --- |
| Frontend | Vue 3, Vite 5, Tailwind CSS 3, Lucide icons |
| Frontend rendering | `marked` for Markdown, DOMPurify before `v-html` |
| Backend | FastAPI, Uvicorn, Pydantic |
| Retrieval | LangChain 0.2, FAISS (`faiss-cpu`), FastEmbed, pypdf |
| Language model | NVIDIA NIM through the OpenAI-compatible client; default model `nvidia/nemotron-3.5-bolt-e4b` |
| Browser storage | `localStorage` for conversations and sidebar state |
| Configuration | `python-dotenv`, `.env` |
| Fonts | Public Sans from Google Fonts, loaded by `frontend/index.html` |
| Testing | pytest and FastAPI `TestClient` (not listed in `requirements.txt`) |
| Optional document tools | OCRmyPDF, Tesseract, Ghostscript for `scripts/ocr_charter.ps1` |
| Deployment | None checked in. Local development uses two processes. |

## System Architecture

The UI and API run as separate local processes. Vite proxies `/api` to the API during `npm run dev`. The API builds or loads a FAISS index during startup, then handles one chat generation at a time.

```mermaid
flowchart TD
  ui["Vue 3 chat UI"]
  storage["Browser localStorage"]
  api["FastAPI"]
  backend["PSUChatBackend"]
  route["Intent and follow-up routing"]
  chain["LangChain RAG chain"]
  index["FAISS index in faiss_db"]
  sources["charter_data.pdf and charter_faq.md"]
  embed["FastEmbed BAAI/bge-small-en-v1.5"]
  nim["NVIDIA NIM chat API"]

  ui -->|"POST /api/chat"| api
  ui --- storage
  api --> backend
  backend --> route
  route --> chain
  sources -->|"indexed when fingerprints change"| index
  embed --> index
  chain --> index
  chain --> nim
```

Request path:

1. The browser stores the conversation locally and sends the question plus up to six earlier messages.
2. FastAPI validates the body, copies that history onto the in-memory model client, and calls `generate_response` inside a process-wide lock.
3. Greetings, low-signal text, closings, and some short reactions return without retrieval.
4. Other questions are normalized, expanded when they look like follow-ups, and passed through the retriever and the NVIDIA chat model.
5. The answer is returned as JSON. The browser appends it to the active conversation.

FastAPI also serves interactive API docs at `http://localhost:8000/docs` while the API process is running.

## Project Structure

```text
ParSU-Citicharbot/
├── backend/
│   ├── main.py                 FastAPI app, CORS, /api/health, /api/chat
│   └── tests/test_api.py       API tests with the RAG backend mocked
├── frontend/
│   ├── index.html              Page shell and font link
│   ├── package.json            Vue app scripts and dependencies
│   ├── vite.config.js          Dev server on port 5173 and /api proxy
│   └── src/
│       ├── App.vue             Layout, sidebar, and mobile drawer
│       ├── main.js             App mount and favicon
│       ├── style.css           Tailwind entry and focus styles
│       ├── components/         Sidebar, top bar, message list, composer
│       ├── composables/useChat.js
│       ├── lib/chatStorage.js  localStorage conversations
│       └── assets/parsu-seal.png
├── src/
│   ├── chat_backend.py         Index lifecycle and answer routing
│   ├── conversation.py         Greetings, follow-ups, query shaping
│   ├── documents.py            PDF and FAQ loading, PDF chunking
│   ├── retriever.py            FastEmbed and FAISS
│   ├── llm.py                  NVIDIA client and LangChain chain
│   └── prompts.py              System prompt and short-reply prompts
├── data/
│   ├── charter_data.pdf        PDF loaded at startup
│   ├── charter_faq.md          Curated notes loaded at startup
│   └── charter_searchable.pdf  OCR working file; not loaded automatically
├── scripts/
│   ├── audit_pdf_text.py       Page-text quality audit
│   └── ocr_charter.ps1         Optional scanned-PDF OCR
├── .env.example                Variable names and placeholders
├── requirements.txt            Python dependencies
└── README.md
```

Generated or local-only paths, omitted above, include `env/`, `frontend/node_modules/`, `frontend/dist/`, `faiss_db/`, and `models/fastembed_cache/`. Other PDFs under `data/` are source or backup files. The running app reads `data/charter_data.pdf` and `data/charter_faq.md` unless those paths are changed in code.

## Getting Started

### Prerequisites

- Python 3.10 or later
- Node.js 18 or later and npm
- An NVIDIA API key from [build.nvidia.com/settings](https://build.nvidia.com/settings)
- Network access on first launch so FastEmbed can download `BAAI/bge-small-en-v1.5`

OCR of a scanned charter also needs Tesseract, Ghostscript, and `ocrmypdf`. Skip those if `data/charter_data.pdf` already has a usable text layer.

### Installation

From a terminal:

```powershell
git clone https://github.com/Mr-TruffleWorm/ParSU-Citicharbot.git
cd ParSU-Citicharbot

python -m venv env
.\env\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

copy .env.example .env
```

On macOS or Linux, activate the virtual environment with `source env/bin/activate` and copy the example env file with `cp .env.example .env`.

Install the frontend:

```powershell
cd frontend
npm install
cd ..
```

Edit `.env` and set `NVIDIA_API_KEY`. Use a chat model in `NVIDIA_MODEL`. A reranker model cannot answer questions. Do not commit `.env`.

### Configuration

No database server or migration step is required.

On startup the API checks that `NVIDIA_API_KEY` is set and that `data/charter_data.pdf` exists. It then does one of the following:

- Builds `faiss_db/` from the PDF and FAQ when the index is missing
- Rebuilds that index when the saved SHA-256 manifest no longer matches those files
- Loads the existing index when the manifest still matches

The FAQ is optional at runtime. If `data/charter_faq.md` is missing, indexing continues with the PDF only.

Changing the embedding model does not change the source manifest. After an embedding-model change, delete `faiss_db/` and start the API again.

`GET /api/health` reports whether initialization succeeded. A missing key or a failed index leaves the chat endpoint unable to answer.

### Running the Application

Use two terminals from the repository root.

Terminal 1, API:

```powershell
.\env\Scripts\activate
uvicorn backend.main:app --reload --port 8000
```

Terminal 2, UI:

```powershell
cd frontend
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). The dev server proxies `/api` to `http://127.0.0.1:8000`.

The first API start can take longer while the embedding model downloads and the FAISS index is built. Later starts reuse `models/fastembed_cache/` and `faiss_db/`.

Check the API directly:

```powershell
curl http://127.0.0.1:8000/api/health
```

A ready process returns `"status": "ok"`.

## Environment Variables

Set these in `.env` at the repository root. Values below are placeholders.

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `NVIDIA_API_KEY` | Yes | None | API key sent to `https://integrate.api.nvidia.com/v1`. The API refuses to initialize when this is empty. |
| `NVIDIA_MODEL` | No | `nvidia/nemotron-3.5-bolt-e4b` | Chat model name. Comments in `.env.example` list other NVIDIA chat model ids. Do not set a reranker. |
| `FASTEMBED_CACHE_PATH` | No | `models/fastembed_cache` | Directory for the downloaded embedding model. The app sets this only when it is not already set. |

Example:

```env
NVIDIA_API_KEY=your-nvidia-api-key
NVIDIA_MODEL=nvidia/nemotron-3.5-bolt-e4b
```

## How to Use

1. Start the API and the Vite dev server, then open the UI.
2. Read the greeting. The composer also reminds you to confirm important details with the concerned office.
3. Ask a charter question in plain language, for example a question about freshman requirements, irregular enrollment, a student ID, borrowing a book, or a dental visit.
4. Ask a follow-up in the same conversation. Short prompts such as "what are the steps?" or "I am a student" are interpreted against the previous turn.
5. Use **New chat** when you want a separate topic. Older chats stay in the sidebar in this browser until you delete them.
6. If a reply fails, use **Retry**. The client waits up to 60 seconds before treating the request as failed.

Conversations stay in this browser's `localStorage`. Clearing site data removes them. They are not stored on the API server.

## API Reference

The implemented HTTP surface is two endpoints. Both are unauthenticated and are intended to be called from the local UI. Interactive schemas are available at `/docs` and `/redoc` while Uvicorn is running.

CORS allows `http://localhost:5173` only.

### `GET /api/health`

Reports whether startup finished and the RAG stack is usable.

Authentication: none.

Example response when ready:

```json
{
  "status": "ok",
  "detail": "System initialized successfully!"
}
```

Example response when startup failed:

```json
{
  "status": "error",
  "detail": "NVIDIA API key not found. Set NVIDIA_API_KEY in your .env file."
}
```

The HTTP status remains 200 in both cases. Read the `status` field.

### `POST /api/chat`

Answers one user turn.

Authentication: none.

| Field | Rules |
| --- | --- |
| `question` | Required string, 1 to 1,000 characters |
| `history` | Optional array of up to 10 items |
| `history[].role` | `user` or `assistant` |
| `history[].content` | String |

The Vue client sends the six messages before the latest user message. The server keeps at most the last 10 history items.

Example request:

```json
{
  "question": "How do I enroll?",
  "history": [
    { "role": "user", "content": "Hi" },
    { "role": "assistant", "content": "Hello!" }
  ]
}
```

Example success response:

```json
{
  "ok": true,
  "answer": "Answer text grounded in the retrieved charter passages."
}
```

If generation fails, or the service is not initialized, the HTTP status is still 200 and the body uses a fixed public message:

```json
{
  "ok": false,
  "answer": "Sorry, I couldn't find an answer right now. Please try again."
}
```

Invalid JSON, or a body that fails the field rules above, returns FastAPI's usual 422 validation response.

Chat generation is serialized with a lock in the API process. A second request waits until the current NVIDIA call finishes or times out. The NVIDIA client timeout is 60 seconds.

## Database Design

This project has no relational database, schema, or migration tool.

Two local stores hold application data.

| Store | Location | Contents |
| --- | --- | --- |
| Vector index | `faiss_db/` | `index.faiss`, `index.pkl`, `chunks.pkl`, and `source_manifest.json` |
| Browser conversations | `localStorage` key `parsu-citicharbot-conversations` | Conversation id, title, messages, and `updatedAt` |
| Sidebar preference | `localStorage` key `parsu-citicharbot-sidebar-collapsed` | Whether the desktop sidebar is collapsed |

`source_manifest.json` stores path, size, modification time, and SHA-256 for the PDF and FAQ. Startup compares that manifest with the current files and rebuilds the index when they differ.

PDF pages are split with a chunk size of 600 characters and an overlap of 100. Each Markdown `##` section in the FAQ is stored as its own document and is not split again.

The index is a rebuildable cache. It is listed in `.gitignore`. Deleting `faiss_db/` causes the next successful startup to create it again.

## Security

The controls below are what the current code implements.

- The NVIDIA key is read from the environment. `.env` is gitignored, and `.env.example` contains placeholders only.
- CORS is limited to `http://localhost:5173`.
- Chat input is checked with Pydantic: question length, history length, and the `user` / `assistant` role set.
- Failures inside answer generation are logged on the server and replaced with a generic sentence in the JSON body, so exception text is not returned to the browser.
- Assistant Markdown is parsed with `marked` and sanitized with DOMPurify before it is inserted into the page. Links opened from answers use `target="_blank"` and `rel="noopener noreferrer"`.
- Chat work runs under one lock so request history is applied and consumed one call at a time.

The API does not implement accounts, passwords, roles, CSRF tokens, or request rate limits. Those gaps match a local demo that is not exposed as a multi-user service. See [Limitations](#limitations) before placing it on a public network.

FAISS loads its local index with LangChain pickle deserialization enabled. Treat `faiss_db/` as trusted data produced by this application on the same machine.

## Testing

Automated tests cover the HTTP layer with `PSUChatBackend` mocked. They do not download embeddings, read the charter PDF, or call NVIDIA.

`pytest` and `httpx` are required by the test client and are not pinned in `requirements.txt`. With the virtual environment active, from the repository root:

```powershell
python -m pip install pytest httpx
python -m pytest backend/tests -q
```

`backend/tests/test_api.py` checks:

- a healthy `/api/health` response after a successful mock startup
- an error health payload when initialization fails
- `/api/chat` applying client history and returning the mock answer
- a failed generation returning the generic public error string

There is no frontend test runner and no retrieval-quality suite.

## Deployment

The repository has no Dockerfile, process manager, CI workflow, or hosting configuration. The supported setup is the local API process plus the Vite dev server described in [Running the Application](#running-the-application).

The frontend production bundle is a static site:

```powershell
cd frontend
npm run build
```

Output is written to `frontend/dist`. FastAPI does not serve those files. The `/api` proxy exists only in the Vite dev server config, so opening `frontend/dist` by itself does not reach the chatbot API.

A separate host would need to run Uvicorn, serve the built UI, and forward `/api` to that process. `CORS_ORIGINS` in `backend/main.py` is hardcoded to `http://localhost:5173`, so a browser origin other than that URL is rejected until that list is changed. The API key would also be exposed to anyone who can call the process, because the chat route has no access control.

## Limitations

- Answers can miss or misstate a rule when the PDF text layer is weak, the retrieved chunks are the wrong service, or the 3,500-character context window cuts a passage off.
- The model is instructed not to invent requirements, but this repository does not include an automated check that every reply stays inside the sources.
- The curated FAQ is a subset of the handbook. Services that appear only in the PDF depend on PDF extraction quality.
- Chat history lives in the browser. There is no user account or server-side transcript.
- One API process handles chat requests one at a time and keeps the NVIDIA client in memory. That fits local use. It is not a multi-user deployment design.
- The dev UI must be opened from `http://localhost:5173` for browser calls to pass CORS.
- Embedding and chat both need outbound network access, to download the embedding model and to reach NVIDIA.
- `npm run preview` is available from the frontend package, but this repo does not attach the `/api` proxy to the preview server.
