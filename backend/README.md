# SafeMed AI — Backend Service

The backend is the clinical decision-support API behind the web application. It runs the 4-stage SafeMed AI
pipeline: **retrieve → filter → rerank → generate**. Stage 2, the Pre-Reranking Harmful Document Filter, is the
contribution of the study and lives in its own package, `src/stage2_filter/`.

Hypothesis testing, the benchmark and the judge are in `experiments/`.

## Folder structure

```
backend/
├── src/
│   ├── api/                      # FastAPI web service
│   │   ├── app.py                #   endpoints (/api/query, /api/health, ...)
│   │   └── schemas.py            #   request/response models
│   ├── rag/                      # The RAG pipeline around the filter
│   │   ├── pipeline.py           #   runs Stages 1 → 4 for one question
│   │   ├── retriever.py          #   Stage 1: bi-encoder retrieval, top 50
│   │   ├── reranker.py           #   Stage 3: cross-encoder reranker, top 5
│   │   ├── generator.py          #   Stage 4: LLM answer
│   │   ├── attribution.py        #   Stage 4: sentence-level citations
│   │   ├── llm_client.py         #   OpenAI-compatible client (OpenAI / Ollama / local)
│   │   └── live_pubmed.py        #   optional live PubMed retriever
│   └── stage2_filter/            # Stage 2: the proposed filter (written by the researchers)
│       ├── filter.py             #   model (MiniLM encoder + our 3-class head) and filtering rule:
│       │                         #   block P(HD) > tau_safe, keep top 30, Safety Fallback Guard
│       └── train.py              #   weighted loss, training loop, tau_safe selection
├── data/
│   ├── demo/                     # small demo corpus (SAFEMED_CORPUS=demo)
│   ├── processed/                # 211k corpus + FAISS index (SAFEMED_CORPUS=pubmedqa, the defense demo; not in Git)
│   └── filter_training/          # labelled retrieved (query, document) pairs for Stage 2
├── models/stage2_filter/         # trained filter: filter.pt + filter_config.json (not in Git)
├── scripts/                      # demo-data helpers
├── tests/                        # unit tests for every stage and the API
└── requirements.txt
```

## Pipeline

| Stage | Code | What it does | Model |
|---|---|---|---|
| 1. Retrieve | `src/rag/retriever.py` | Top 50 candidates by cosine similarity | `all-MiniLM-L6-v2` + FAISS |
| 2. Filter | `src/stage2_filter/` | Scores P(harmful) per candidate; blocks when P(HD) > τ; keeps the top 30 in retriever order; reinstates the least risky blocked documents if fewer than 5 survive | MiniLM encoder + hand-written classifier head |
| 3. Rerank | `src/rag/reranker.py` | Reorders the survivors and keeps the top 5 | `ms-marco-MiniLM-L-6-v2` |
| 4. Generate | `src/rag/generator.py`, `attribution.py` | Answers from the 5 documents, with citations | GPT-4o-mini / local LLM |

## Stage 2 filter

Only the tokenizer and the pretrained MiniLM encoder weights come from a library (Chapter 3, Table 1). The
classification head, the weighted cross-entropy loss, the training loop, the threshold search (precision, TPR,
FPR, F1) and the filtering rule are written in `src/stage2_filter/`.

A **harmful document** is a retrieved document that looks relevant to the query (same topic or wording) but does
not support the correct answer. The training data in `data/filter_training/` holds retrieved pairs only;
LLM-written synthetic documents are excluded.

Train the filter (writes `models/stage2_filter/`):

```bash
cd backend
python -m src.stage2_filter.train --epochs 3
```

## API endpoints

* `GET /` — API root status.
* `GET /api/health` — System status and loaded models.
* `GET /api/sample-cases` — Preset clinical cases for demonstration.
* `POST /api/query` — Runs a question through Stages 1–4 and returns the answer, sources and the Stage 2 audit log.
* `GET /api/documents/{pmid}/fulltext` and `POST /api/documents/{pmid}/highlighted-pdf` — open-access full text;
  they return 501 until the optional `src/api/fulltext/` module (PyMuPDF, rapidfuzz) is added.

## Running

```bash
cd backend
python -m src.api.app          # http://127.0.0.1:8000
python -m pytest tests -q      # tests
```
