# SafeMed AI: A Pre-Reranking Cross-Encoder Filter for Reducing Harmful Document Exposure in Biomedical RAG

> **Group 7 Thesis Codebase & Prototype**  
> Polytechnic University of the Philippines — College of Computer and Information Sciences  
> Bachelor of Science in Computer Science (June 2026)  
> **Authors**: Erika P. Biso, Althea May T. Busilacan, Daisyrie I. Gente, Christelle Joy A. Samson  

SafeMed AI is a modular biomedical retrieval-augmented generation (RAG) system with a pre-reranking safety filter. A fine-tuned cross-encoder (Stage 2) screens retrieved candidates for harmful, misleading, or contradictory documents **before** reranking, protecting clinicians and patients from evidence-induced hallucinations.

The generated answers are research-prototype output, not clinically validated, and must not be used for medical decisions.

---

## Architectural Separation

The codebase is organized into decoupled layers:
1. **`backend/`**: A production-style REST API service powering the clinical web interface. It runs the single-path SafeMed AI pipeline (retrieve → filter → rerank → generate), returning verified clinical consensus, inline citations, and an audit log of screened/blocked passages.
2. **`frontend/`**: Modern React/Vite interface designed for healthcare professionals, focusing on clinical decisions, verified sources, and safety screening transparency.
3. **`experiments/`**: An independent, self-contained research and evaluation suite. It includes an independent RAG pipeline with control-arm (Standard RAG) tracking, the Stage 5 LLM ClaimJudge protocol, hypothesis metrics ($H_1$–$H_4$), statistical testing, model training scripts, and a unified terminal CLI (`python -m experiments`).

The proposed Stage 2 filter is in `backend/src/stage2_filter/` (model, training and filtering code written by the researchers); its trained weights are saved to `backend/models/stage2_filter/`.

---

## How It Works

| Stage | What it does | Model |
| --- | --- | --- |
| **1. Retrieve** | Top-50 candidate literature passages by cosine similarity | `sentence-transformers/all-MiniLM-L6-v2` + FAISS |
| **2. Filter** | Scores $P(\text{HD})$; blocks passages exceeding decision boundary $\tau$; Safety Fallback Guard guarantees $\ge 5$ docs | Fine-tuned 3-class cross-encoder |
| **3. Rerank** | Reranks safe candidates to Top 5 by clinical relevance | `cross-encoder/ms-marco-MiniLM-L-6-v2` |
| **4. Generate & Attribute** | Synthesizes clinical consensus with decision badge and sentence-level citation links | GPT-4o-mini / Local LLM |
| **5. Judge (Experiments)** | Decomposes claims into atomic facts; verifies against reference evidence; attributes hallucinations | GPT-4o ClaimJudge |

---

## Repository Structure

```
Thesis/
├── backend/                         # Web API service for frontend (see backend/README.md)
│   ├── src/
│   │   ├── api/                     # FastAPI app, endpoints, schemas
│   │   ├── rag/                     # Pipeline + Stages 1, 3, 4 (retriever, reranker, generator)
│   │   └── stage2_filter/           # Stage 2: the proposed filter (model, training, filtering)
│   ├── data/
│   │   ├── demo/                    # Small demo corpus (SAFEMED_CORPUS=demo)
│   │   ├── processed/               # 211k pqa_artificial corpus + FAISS index + splits (not in Git)
│   │   └── filter_training/         # Labelled retrieved pairs for training Stage 2
│   ├── models/stage2_filter/        # Trained filter weights (not in Git)
│   ├── tests/                       # Unit tests for every stage and the API
│   └── requirements.txt
├── frontend/                        # Healthcare-focused web UI (React + Vite)
│   ├── src/
│   │   ├── components/              # Layout, sources panel, safety panel
│   │   ├── pages/                   # Clinical Workspace
│   │   └── lib/                     # API client & display utilities
│   └── package.json
├── experiments/                     # Research & benchmark suite (Terminal CLI)
│   ├── rag/                         # Vanilla RAG baseline + both conditions (stages imported from backend)
│   ├── evaluation/                  # Benchmark runner, metrics, judge, statistics, kappa
│   ├── training/                    # LLM labelling, harmful-label review, train/val build, annotation sheet
│   ├── data/annotations/            # Labelled pairs and human-review sheets
│   ├── results/                     # benchmark_n500 (v1), benchmark_n500_v3 (v3), kappa, archive/
│   ├── tests/                       # Benchmark and metric test suite
│   ├── cli.py                       # Unified command-line interface
│   └── requirements.txt
├── results/                         # Statistical reports, Chapter 4 tables, and 300 DPI figures/
├── scripts/                         # Evaluation, statistician CSV export, and Word/ZIP build scripts
├── third_party/pubmedqa/            # PubMedQA evaluation dataset
└── documents/                       # Organized thesis manuscript & research documentation
    ├── PDF/                         # Final PDF documents (Main Proposal Chapters 1–3)
    ├── WORD/                        # Editable finalized .docx deliverables (Ch. 4–5, Experimental Paper, Script, 100 Q&As, Appendix A)
    ├── PRESENTATION/                # 18-slide widescreen PowerPoint defense deck (.pptx) w/ Presenter Notes
    ├── MARKDOWN/                    # Active Markdown sources (Chapters 4–5, Appendix A, Codebook v3, audits)
    ├── TEXT/                        # Plain-text package & statistician guides
    ├── annotation/                  # Blind human reviewer sheets (300-pair Cohen's kappa)
    ├── figures/                     # System architecture & UML diagrams
    ├── statistician_package/        # 6 raw v3 verification CSVs + Statistician_Submission_Package.zip
    └── SafeMedAI_ColabPro_v3_Train_and_Rescore.ipynb
```

---

## Quickstart: Running the Web Application
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r experiments/requirements.txt   # backend + experiment dependencies (backend only: backend/requirements.txt)
```
Put the API key and model names in `backend/.env` (copy `backend/.env.example`). The experiments read
`experiments/.env` first and fall back to `backend/.env`. The trained Stage 2 filter (`backend/models/stage2_filter/`)
is not in Git: train it (`python -m experiments train-filter`) or copy the folder from a teammate.

### 1. Unified Launcher (Recommended)

Run both the backend and frontend with a single command:
```powershell
python run.py
```
This automatically loads `.env`, starts the FastAPI API on `http://127.0.0.1:8000`, launches the React frontend on `http://localhost:8443`, checks service readiness, and opens your browser.

### 2. Manual Startup (Separate Terminals)

**Terminal 1 (Backend API):**
```powershell
cd backend
python -m src.api.app
# Runs on http://127.0.0.1:8000 (API docs at /docs)
```

**Terminal 2 (Frontend Interface):**
```powershell
cd frontend
npm run dev
# Runs on http://localhost:8443
```

---

## Research CLI: Running Experiments & Benchmarks

Everything runs from the terminal (no web UI). See `experiments/README.md` for which output answers which SOP.

```powershell
# One query through both conditions (Vanilla RAG and RAG + filter), scored by the judge
python -m experiments check -q "Does daily aspirin reduce colorectal cancer risk?"

# The 500-query benchmark, in phases (each resumes where it stopped)
python -m experiments benchmark --phase generate
python -m experiments benchmark --phase judge      # stops if the estimated OpenAI cost exceeds --max-judge-cost
python -m experiments benchmark --phase analyze

# Results: SOP1 metrics and the Wilcoxon signed-rank tests (Pratt) for H1-H4
python -m experiments report

# Inter-rater reliability (Cohen's kappa, criterion 0.80)
python -m experiments kappa annotation --prefix gpt300

# Stage 2 filter training (backend/src/stage2_filter/train.py) and corpus / index rebuild
python -m experiments train-filter --epochs 3 --seed 42
python -m experiments build-corpus
python -m experiments build-index
```

---

## Running Automated Tests

```powershell
# Backend: API, pipeline stages and the Stage 2 filter
python -m pytest backend/tests/ -v

# Experiments: baseline, benchmark phases, statistics, kappa and training-data build
python -m pytest experiments/tests/ -v
```
