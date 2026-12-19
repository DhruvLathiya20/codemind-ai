# CodeMind AI

An AI-powered GitHub Repository Assistant that lets you enter any public GitHub repository URL, index its source code locally with Hugging Face embeddings + ChromaDB + Hybrid Search (BM25 + Semantic RRF), and ask grounded questions with exact file and line references.

## Architecture

```mermaid
flowchart LR
    U["Public GitHub URL"] --> G["github_loader.py (Safe Clone)"]
    G --> F["file_loader.py (Filter + Security)"]
    F --> C["code_chunker.py (LangChain Splitters)"]
    C --> E["local_embeddings.py (all-MiniLM-L6-v2 CPU)"]
    E --> DB[("ChromaDB (D:/codemind-data/chroma)")]
    Q["User Question"] --> R["hybrid_retriever.py (BM25 + Semantic RRF)"]
    DB --> R
    R --> P["rag_chain.py (Memory + Grounded Prompt)"]
    P --> L["Gemini (gemini-3.5-flash-lite)"]
    L --> API["FastAPI Backend (:8000)"]
    API --> UI["React + TypeScript + Tailwind UI (:5173)"]
```

## Tech Stack

- **LLM:** Google Gemini (`gemini-3.5-flash-lite`) via `langchain-google-genai` (configured via `backend/.env`)
- **Embeddings:** Local Hugging Face `sentence-transformers/all-MiniLM-L6-v2` (CPU-only PyTorch, offline after first download)
- **Vector Database:** Local ChromaDB (one isolated collection per repository)
- **Retrieval:** Hybrid search combining ChromaDB semantic search + `rank-bm25` keyword search with Reciprocal Rank Fusion (RRF)
- **Backend:** Python 3.12, FastAPI, Pydantic, Uvicorn
- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS v4, Lucide icons, `react-markdown`, `highlight.js`

## Supported Languages

Python, JavaScript, TypeScript, Java, C, C++, Go, PHP, Ruby, HTML, CSS, SQL, JSON, YAML, and Markdown (plus extensionless `README`).

## Project Structure

```text
codemind-ai/
├── backend/
│   ├── app/
│   │   ├── api/routes.py               # FastAPI endpoints
│   │   ├── chains/rag_chain.py         # Grounded RAG + query rewriting
│   │   ├── embeddings/local_embeddings.py
│   │   ├── ingestion/github_loader.py  # URL validation + safe shallow clone
│   │   ├── models/schemas.py           # Pydantic models
│   │   ├── processing/
│   │   │   ├── file_loader.py          # Filtering + secret/binary exclusion
│   │   │   └── code_chunker.py         # Code-aware chunking + line ranges
│   │   ├── retrieval/
│   │   │   ├── hybrid_retriever.py     # BM25 + semantic RRF
│   │   │   └── retriever.py
│   │   ├── services/
│   │   │   ├── chat_history.py         # Per-repo JSON conversation memory
│   │   │   ├── indexer.py              # End-to-end ingestion pipeline
│   │   │   ├── llm.py                  # Gemini helper (.env loader)
│   │   │   └── repo_registry.py        # Indexed repo metadata store
│   │   ├── vectorstore/chroma_store.py # Isolated ChromaDB collections
│   │   └── main.py                     # FastAPI entry point
│   ├── evaluate_rag.py                 # Local Hit@1 / Hit@3 / MRR benchmark
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── CodeBlock.tsx           # Syntax highlighting + copy button
│   │   │   └── MessageContent.tsx      # Markdown message renderer
│   │   ├── api.ts
│   │   ├── types.ts
│   │   ├── App.tsx
│   │   ├── index.css
│   │   └── main.tsx
│   └── package.json
├── .gitignore
└── README.md
```

## Setup (Windows PowerShell)

### 1. Backend

```powershell
py -3.12 -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r backend\requirements.txt
copy backend\.env.example backend\.env
```

Edit `backend\.env` and add your `GOOGLE_API_KEY`. Data (cloned repos, ChromaDB vectors, chat history) defaults to `D:/codemind-data` to stay outside OneDrive.

### 2. Frontend

```powershell
npm --prefix frontend install
```

## Running CodeMind AI

Open **two** PowerShell terminals:

**Terminal 1 — FastAPI Backend:**
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload
```
- API Docs: `http://127.0.0.1:8000/docs`

**Terminal 2 — React Frontend:**
```powershell
cd frontend
npm run dev
```
- App UI: `http://localhost:5173`

## Local Retrieval Evaluation

```powershell
backend\.venv\Scripts\python.exe backend\evaluate_rag.py
```

Compares `semantic` vs. `hybrid` search using **Hit@1**, **Hit@3**, and **MRR** on a temporary isolated collection (deleted automatically after the run).

## API Endpoints

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Health check |
| `GET` | `/api/repos` | List indexed repositories |
| `GET` | `/api/repos/{repo_id}` | Repository metadata |
| `POST` | `/api/repos/index` | Clone, filter, chunk, embed, and store a GitHub URL |
| `DELETE` | `/api/repos/{repo_id}` | Delete clone, ChromaDB index, chat history, and metadata |
| `GET` | `/api/repos/{repo_id}/files` | List indexed files |
| `GET` | `/api/repos/{repo_id}/file?path=...` | Preview one source file safely |
| `GET` | `/api/repos/{repo_id}/chat` | Load chat history |
| `POST` | `/api/repos/{repo_id}/chat` | Ask a question with memory & source references |
| `DELETE` | `/api/repos/{repo_id}/chat` | Clear chat history |

## Security Highlights

- Never commits secrets (`.env` and `.vscode/` are gitignored).
- Never executes downloaded repository code.
- Validates public `https://github.com/owner/repo` URLs only and blocks `.` / `..` traversal.
- Clones with `--depth 1 --no-recurse-submodules`, `GIT_TERMINAL_PROMPT=0`, timeout, and size limits (`MAX_REPO_SIZE_MB`, `MAX_FILE_SIZE_KB`).
- Skips `.git`, `node_modules`, `venv`, `__pycache__`, `dist`, `build`, binary files, generated bundles, lock files, and `.env`/secret files.
- Prompt instructs the LLM to treat repository content as **untrusted data** and refuse to invent missing details.
- Keeps ChromaDB collections and JSON chat histories strictly isolated per repository.
