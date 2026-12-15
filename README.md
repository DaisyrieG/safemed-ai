# SafeMed AI

**Pre-Reranking Cross-Encoder Filtering for Biomedical Retrieval-Augmented Generation (RAG)**

SafeMed AI is a modular biomedical RAG system that inserts a fine-tuned **BiomedBERT cross-encoder safety filter (Stage 2)** *between* dense retrieval and reranking. The filter scores each candidate abstract's probability of being topically distracting or misleading ($P(\text{HD})$) and removes risky candidates before they reach the relevance reranker and LLM generator.

> **Disclaimer:** SafeMed AI is a research prototype developed for academic evaluation (PUP CCIS BSCS Thesis, Group 7). Generated outputs are not clinically validated and must not be used for medical decisions.

---

## System Architecture

```text
Query
  │
  ▼
[Stage 1] Dense Retriever       all-MiniLM-L6-v2 + FAISS IndexFlatIP (211,269 PubMedQA abstracts) → Top-50
  │
  ▼
[Stage 2] Pre-Reranking Filter  Fine-tuned BiomedBERT cross-encoder (τ = 0.32; fallback guard ≥ 5 docs) → Top-30 safe
  │
  ▼
[Stage 3] Relevance Reranker    ms-marco-MiniLM-L-6-v2 cross-encoder → Top-5 context documents
  │
  ▼
[Stage 4] Generator & Citations GPT-4o-mini (temperature = 0, grounded prompt) → Answer + sentence citations
  │
  ▼
[Stage 5] Evaluation (Offline)  GPT-4o ClaimJudge (atomic claim verification & HD attribution; experiments only)
```

The repository separates **production serving** from **offline experimentation**:

| Directory | Purpose |
| :--- | :--- |
| `backend/` | FastAPI REST service, 4-stage RAG pipeline (`src/rag/`), Stage 2 filter (`src/stage2_filter/`), and backend tests. |
| `frontend/` | React 19 + TypeScript + Vite clinical workspace and experiment comparison UI. |
| `experiments/` | Self-contained research & benchmark suite (`python -m experiments`), annotation/judge modules, v3 benchmark logs, and 54 unit tests. |
| `results/` | Active v3 statistical summaries (`*.json`) and 300 DPI evaluation figures (`results/figures/*_v3.png`) served by the API. |
| `third_party/pubmedqa/` | Upstream PubMedQA evaluation utilities and dataset license/metadata. |

---

## Repository Structure

```text
.
├── run.py                                  # Unified launcher (starts FastAPI + Vite dev server)
├── README.md
├── pyrightconfig.json
├── backend/
│   ├── .env.example                        # Template for API keys, models, and corpus settings
│   ├── requirements.txt                    # Backend-only Python dependencies
│   ├── src/
│   │   ├── api/                            # FastAPI app (app.py), schemas, UI adapter
│   │   ├── rag/                            # Pipeline, FAISS retriever, reranker, generator, live PubMed
│   │   └── stage2_filter/                  # Pre-reranking cross-encoder model, inference & training
│   ├── data/
│   │   ├── demo/                           # Built-in 1,000-abstract demo corpus (works out of the box)
│   │   ├── processed/                      # 211,269-abstract FAISS index & JSON corpus (gitignored)
│   │   └── filter_training/                # Labeled training/validation splits for Stage 2
│   ├── models/                             # Trained Stage 2 checkpoints, e.g. filter_v3_biomed/ (gitignored)
│   └── tests/                              # Backend & API unit tests
├── frontend/
│   ├── package.json                        # React 19, Vite 8, Tailwind CSS 4, TanStack Query
│   ├── src/
│   │   ├── components/                     # Workspace, comparison, document detail & safety panels
│   │   ├── pages/                          # Clinical Workspace & Experiment View
│   │   └── lib/                            # Typed API client & formatting helpers
│   └── vite.config.ts
├── experiments/
│   ├── cli.py                              # Unified CLI entry point (`python -m experiments`)
│   ├── run_benchmark_500.py                # 500-query benchmark orchestrator (invoked by UI or CLI)
│   ├── requirements.txt                    # Full backend + experiment Python dependencies
│   ├── annotation/                         # Codebook v3 rubric, LLM labeler, human reviewer sheets
│   ├── evaluation/                         # Benchmark runner, ClaimJudge, metrics, matrices & CSV export
│   ├── rag/                                # Paired Control vs. Treatment experiment runner
│   ├── training/                           # Dataset annotation & train/val materialization
│   ├── results/benchmark_n500_v3/          # Saved 500-query Codebook v3 benchmark outputs & CSVs
│   └── tests/                              # 54 unit tests for metrics, parity, annotation & v3 pipeline
├── results/
│   ├── figures/                            # Active *_v3.png confusion & McNemar plots served by API
│   └── *.json                              # Active v3 rescore, seed stability & statistical summaries
└── third_party/pubmedqa/                   # PubMedQA evaluation reference & license
```

---

## Prerequisites

- **Python** 3.11+ (tested on Python 3.14; virtual environment recommended)
- **Node.js** 18+ and **npm** (for the React/Vite frontend)
- **OpenAI API key** (or any OpenAI-compatible local endpoint such as LM Studio)

---

## Quickstart

### 1. Set Up Python Environment

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1        # macOS/Linux: source .venv/bin/activate
pip install -r experiments/requirements.txt
```

*(If you only need the web API without the experiment suite, install `backend/requirements.txt` instead.)*

### 2. Configure Environment Variables

Copy `backend/.env.example` to `backend/.env` and set your API key and corpus/model paths:

```powershell
Copy-Item backend\.env.example backend\.env
```

Key variables in `backend/.env`:

| Variable | Default / Example | Description |
| :--- | :--- | :--- |
| `OPENAI_API_KEY` | `sk-...` | Required for Stage 4 generation (`gpt-4o-mini`) and Stage 5 judging (`gpt-4o`). |
| `SAFEMED_LLM_MODEL` | `gpt-4o-mini` | Stage 4 answer generator model. Set `SAFEMED_LLM_BASE_URL` to use a local server. |
| `SAFEMED_CORPUS` | `demo` \| `pubmedqa` \| `live_pubmed` | `demo` uses the bundled 1,000-abstract corpus; `pubmedqa` uses the 211,269-abstract FAISS index; `live_pubmed` queries NCBI PubMed in real time. |
| `SAFEMED_FILTER_MODEL` | `backend/models/filter_v3_biomed` | Path to the trained Stage 2 cross-encoder checkpoint (`filter.pt` + `filter_config.json`). |
| `SAFEMED_DOMAIN_CHECK` | `1` | Enables (`1`) or disables (`0`) biomedical query pre-screening in the API. |

> **Gitignored Large Artifacts:** Trained Stage 2 weights (`*.pt`, ~438 MB) and the full 211,269-abstract FAISS index (`backend/data/processed/pqaa_corpus.faiss` + `pqaa_corpus.json`) are excluded from Git.
> - **Fastest way to test immediately:** Set `SAFEMED_CORPUS=demo` (or `live_pubmed`) in `backend/.env`.
> - **Full 211k PubMedQA setup:** Place the prebuilt index in `backend/data/processed/` and trained weights in `backend/models/filter_v3_biomed/`, or rebuild them with `python -m experiments build-corpus`, `python -m experiments build-index`, and `python -m experiments train-filter`.

### 3. Run the Application

**Option A — Unified Launcher (Recommended):**

```powershell
python run.py
```

`run.py` loads `backend/.env`, installs `frontend/node_modules` if missing, starts the backend on `http://127.0.0.1:8000` and frontend on `http://localhost:8443`, waits for `/api/health`, and opens the browser.

**Option B — Separate Terminals:**

```powershell
# Terminal 1: Backend API
cd backend
uvicorn src.api.app:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2: Frontend UI
cd frontend
npm install
npm run dev
```

- **Web App:** `http://localhost:8443`
- **Interactive API Docs (Swagger):** `http://127.0.0.1:8000/docs`

---

## Core API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service readiness, active corpus, and loaded filter model status. |
| `POST` | `/api/query` | Runs a clinical query through SafeMed AI (optional control comparison & audit trail). |
| `GET` | `/api/sample-cases` | Returns curated PubMedQA sample clinical queries for quick testing. |
| `GET` | `/api/experiment/summary` | Returns live N = 500 Codebook v3 benchmark metrics and figure URLs. |
| `GET` | `/api/experiment/figures/{filename}` | Serves evaluation plots from `results/figures/`. |
| `POST` | `/api/benchmark/run` | Launches `experiments/run_benchmark_500.py` asynchronously in an isolated process group. |
| `GET` | `/api/documents/{pmid}/fulltext` | Checks open-access full-text availability for a cited PubMed article. |

---

## Running Experiments & CLI Tools

All offline evaluation workflows run through `python -m experiments` from the repository root:

```powershell
# Run a single query through both Control (Standard RAG) and Treatment (SafeMed AI)
python -m experiments check -q "Does daily aspirin reduce colorectal cancer risk?"

# Run the 500-query benchmark in resumable phases
python -m experiments benchmark --phase generate
python -m experiments benchmark --phase judge
python -m experiments benchmark --phase analyze

# Print statistical summary report from saved v3 results
python -m experiments report --results experiments/results/benchmark_n500_v3/evaluation_results.json

# Train Stage 2 filter or rebuild the 211k FAISS index
python -m experiments train-filter --epochs 3 --seed 42
python -m experiments build-corpus
python -m experiments build-index
```

---

## Running Tests

```powershell
# Run experiment, metric, parity, annotation, and v3 pipeline tests (54 tests)
python -m pytest experiments/tests/ -v

# Run backend API and pipeline tests
python -m pytest backend/tests/ -v

# Build the frontend production bundle to verify TypeScript & Vite
cd frontend
npm run build
```

---

## Troubleshooting

- **Backend fails to find `filter.pt`:** Check `SAFEMED_FILTER_MODEL` in `backend/.env` and verify the folder contains both `filter.pt` and `filter_config.json`.
- **FAISS index missing (`pqaa_corpus.faiss`):** Switch `SAFEMED_CORPUS=demo` in `backend/.env` for an immediate local run, or place `pqaa_corpus.faiss` + `pqaa_corpus.json` in `backend/data/processed/`.
- **Port conflict on `8000` or `8443`:** Stop any leftover `uvicorn` / `node` processes or override the port when starting manually.
- **Wrong Python environment:** Run commands through `.venv\Scripts\python.exe` (which `run.py` selects automatically).
