# 🔎 Self-Correcting RAG (with Web-Search Fallback)

A Retrieval-Augmented Generation system that **knows when it doesn't know**.

Instead of blindly answering from whatever chunks come back from the vector
store, this agent **grades its own retrieval** on every question. If the PDF
knowledge base doesn't actually contain the answer, it automatically falls
back to a **live web search** (via Tavily), and produces a final answer that
cites **both** the PDF and the web source it used.

This is a minimal implementation of the "Corrective-RAG / Self-RAG" pattern:
`retrieve -> grade -> (fallback) -> generate`, instead of the naive
`retrieve -> generate`.

---

## Why this is more than a PDF chatbot

| Basic RAG chatbot | This project |
|---|---|
| Always trusts retrieved chunks | Grades relevance with a confidence score before answering |
| Fails silently / hallucinates on out-of-scope questions | Detects the gap and dynamically changes its plan |
| Single source of truth | Blends PDF + live web results, cited separately |
| No visibility into "why" | UI shows the grader's reasoning and confidence score |

---

## Architecture

```
                         ┌─────────────────────┐
                         │   Streamlit UI       │
                         │ (upload PDF, chat)   │
                         └──────────┬───────────┘
                                    │ HTTP
                                    ▼
                         ┌─────────────────────┐
                         │   FastAPI backend    │
                         │  /upload   /ask       │
                         └──────────┬───────────┘
                                    │
                 ┌──────────────────┼───────────────────┐
                 ▼                                       ▼
        ┌─────────────────┐                    ┌───────────────────┐
        │  1. RETRIEVE     │                    │                   │
        │  Chroma vector   │                    │                   │
        │  store (top-k)   │                    │                   │
        └────────┬─────────┘                    │   Self-Correction │
                 │                              │   Orchestrator     │
                 ▼                              │  (self_correction.py)
        ┌─────────────────┐                    │                   │
        │  2. GRADE        │───── low score ───▶│  3. WEB FALLBACK  │
        │  LLM scores      │                    │  Tavily search    │
        │  relevance 0-1   │                    └─────────┬─────────┘
        └────────┬─────────┘                              │
                 │ high score                              │
                 └───────────────────┬──────────────────────┘
                                     ▼
                          ┌─────────────────────┐
                          │  4. SYNTHESIZE       │
                          │  LLM writes final     │
                          │  answer with citations│
                          └─────────────────────┘
```

**The key decision point** is step 2. The grader LLM call returns:
```json
{"score": 0.35, "reasoning": "The PDF discusses Q1 revenue but the question asks about Q3, which isn't covered."}
```
If `score < RELEVANCE_THRESHOLD` (default `0.6`), the agent performs a real
web search and blends both contexts into the final answer instead of forcing
an answer out of insufficient context.

---

## Folder Structure

```
self-correcting-rag/
├── backend/
│   ├── main.py                 # FastAPI app: /upload, /ask, /health
│   ├── config.py                # Loads all settings from .env
│   ├── models/
│   │   └── schemas.py            # Pydantic request/response models
│   └── rag/
│       ├── llm.py                 # Provider-agnostic LLM + embeddings factory
│       ├── ingest.py               # PDF -> chunks -> Chroma vector store
│       ├── web_search.py            # Tavily web-search fallback wrapper
│       └── self_correction.py       # Core: retrieve -> grade -> fallback -> synthesize
├── frontend/
│   └── streamlit_app.py          # Chat UI (upload PDF + ask questions)
├── data/uploads/                  # Uploaded PDFs land here
├── vectorstore/                    # Persisted Chroma DB (auto-created)
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## Step-by-Step Setup

### 1. Clone / open the project folder
```bash
cd self-correcting-rag
```

### 2. Create a virtual environment
```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure environment variables
```bash
cp .env.example .env
```
Edit `.env` and fill in:
- `ANTHROPIC_API_KEY` (or `OPENAI_API_KEY` if you set `LLM_PROVIDER=openai`)
- `TAVILY_API_KEY` — get a free key at https://tavily.com (this powers the
  web-search fallback; you can swap in SerpAPI by editing
  `backend/rag/web_search.py` if you prefer)

Leave `EMBEDDING_PROVIDER=local` to run embeddings for free on CPU via
`sentence-transformers` — no API key needed for that part.

### 5. Start the backend (FastAPI)
```bash
uvicorn backend.main:app --reload --port 8000
```
Check it's alive: open http://localhost:8000/health — you should see
`{"status": "ok", ...}`. Interactive API docs live at
http://localhost:8000/docs.

### 6. Start the frontend (Streamlit) — in a second terminal
```bash
streamlit run frontend/streamlit_app.py
```
This opens at http://localhost:8501.

### 7. Try it out
1. Upload a PDF in the sidebar and click **Index this PDF**.
2. Ask a question that's clearly answered in the PDF → you'll see
   **"📄 Answered from PDF only"** with a high confidence score.
3. Ask something the PDF has nothing to do with (e.g. "What's the weather
   in Tokyo right now?") → watch it flip to **"🌐 Web fallback used"**,
   and the citations will include a live URL alongside any partially
   relevant PDF excerpt.

---

## Key Design Decisions

- **Provider-agnostic LLM layer** (`backend/rag/llm.py`): switch between
  Anthropic and OpenAI by changing one `.env` variable — nothing else in
  the codebase changes.
- **Local embeddings by default**: uses `sentence-transformers` so you can
  demo the whole PDF-ingestion pipeline with zero API cost; swap to OpenAI
  embeddings later for production-quality retrieval.
- **Structured grading output**: the grader is prompted to return strict
  JSON (`{"score": ..., "reasoning": ...}`), parsed defensively — if
  parsing ever fails, the agent **fails safe toward the web fallback**
  rather than risking a hallucinated answer.
- **Separate citation types**: every source in the API response is tagged
  `"pdf"` or `"web"` so the UI (or any downstream consumer) can render them
  distinctly and the user always knows where a fact came from.

## Extending This Project

- Swap Tavily for **SerpAPI** by rewriting `backend/rag/web_search.py` with
  the same `web_search(query) -> List[Dict]` signature — nothing else
  needs to change.
- Add **multi-PDF support** by tagging each upload with a `collection`
  name and passing `request.collection` through to a per-collection Chroma
  store.
- Add **conversation memory** by threading prior turns into the synthesis
  prompt in `self_correction.py`.
- Swap the grader for a smaller/cheaper model (e.g. Haiku) since grading
  is a simpler task than final synthesis — set this via a second
  `LLM_PROVIDER`/model pair dedicated to grading.

## Tech Stack

- **Backend:** FastAPI, LangChain, ChromaDB
- **Frontend:** Streamlit
- **LLM:** Claude (Anthropic) or GPT (OpenAI) — configurable
- **Embeddings:** sentence-transformers (local) or OpenAI (configurable)
- **Web search:** Tavily API
- **100% Python** — no JS build step required.
