# SafeMed AI: Experiments

Terminal-only research suite for the thesis: it runs the control and treatment pipelines on the 500 PubMedQA test
queries, judges the answers blind, and produces every statistic in Chapter 3. No web UI is started.

```powershell
python -m experiments --help
```

## Where each research question is answered

| Research question | Measure | Code | Test |
|---|---|---|---|
| SOP1: filter detection | TPR, FPR, Precision, F1, AUROC, PR-AUC (HD = positive) | `evaluation/metrics.py`, `run_benchmark.filter_detection` | descriptive, 95% query-bootstrap CI |
| H1 (SOP1) | Harmful Density Reduction, ΔHD | `run_benchmark.per_query_outcomes` | paired Wilcoxon (Pratt), median ΔHD > 0 |
| H2 (SOP2) | Ground-Truth Retention Loss, GTRL | same | one-sample Wilcoxon (Pratt) vs δ = 0.05, median < δ |
| H3 (SOP3) | ΔHD@Top-5 | same | paired Wilcoxon (Pratt), median Δ > 0 |
| H4 (SOP4) | Unsupported Claim Rate, UCR | same, judge in `evaluation/judge.py` | one-sample Wilcoxon (Pratt) vs θ = 0.10, median < θ |
| SOP2 a–c, SOP3 a–b | Hallucination Rate, HD-induced rate, Answer Accuracy, HD@Top-5, GD@Top-5 | same | paired Wilcoxon (Pratt), reported as supporting evidence |
| Reliability | Cohen's κ ≥ 0.80 | `evaluation/reliability.py` | LLM labeller vs humans; judge vs humans |

### Operational definitions (per query)

- **ΔHD** = share of harmful documents in the pool the reranker receives: control = first 30 of the 50 retrieved
  candidates, treatment = Stage 2 survivors. D = control − treatment.
- **GTRL** = ground-truth candidates blocked by Stage 2 and not reinstated ÷ ground-truth candidates. Queries with no
  ground-truth candidate are excluded, so N can be below 500.
- **ΔHD@Top-5** = control HD@Top-5 − treatment HD@Top-5 (HD@Top-5 = harmful share of the 5 documents given to the generator).
- **UCR** = unsupported claims ÷ claims in the treatment answer (judged queries only).

## Statistical treatment (`evaluation/statistical_tests.py`)

Every outcome is a per-query value from the same queries, so all tests are signed-rank tests on per-query
differences. McNemar's test, chi-square tests and dichotomisation are not used.

1. Differences over all N queries: D_i = X_i − Y_i (paired) or D_i = X_i − μ0 (one-sample).
2. Rank all N values of |D_i|, average ranks for ties; zero differences take the lowest ranks (Pratt).
3. W+ and W− sum the ranks of positive and negative differences; zeros are dropped only here. W = min(W+, W−).
4. p-value: exact distribution of W+ for N ≤ 50 (computed for the observed tied ranks), otherwise the normal
   approximation with a 0.5 continuity correction per tail (Z reported).

Each test reports N, W (W+, W−), Z, the p-value (one-tailed in the direction the hypothesis states; `--tails two`
for two-tailed), and the mean and median shift with a 95% bootstrap CI of the mean. A hypothesis is supported only
when p < 0.05 and the shift points in the stated direction. No multiplicity correction: H1 is the single
confirmatory endpoint. The test, AUROC, PR-AUC and κ are written by hand and checked against SciPy and
scikit-learn in `tests/test_metrics.py`.

## Running the benchmark

```powershell
# one-time data preparation (pooled pqa_artificial corpus, seed-42 splits, FAISS index)
python -m experiments build-corpus
python -m experiments build-index

# the Stage 2 filter (code in backend/src/stage2_filter, weights in backend/models/stage2_filter)
python -m experiments train-filter

# 500 test queries: generate both conditions -> blinded judging -> reliability -> analysis
python -m experiments benchmark --output-dir experiments/results/benchmark
python -m experiments benchmark --phase generate      # or run one phase at a time (resumable)

# statistics only, from a finished run (no models are loaded)
python -m experiments stats --output-dir experiments/results/benchmark
python -m experiments report --results experiments/results/benchmark/evaluation_results.json
```

Both conditions start from the same 50 retrieved candidates per query (leave-self-out). The control is
`rag/baseline.py` (Vanilla RAG: retrieve → rerank top 30 → generate); the treatment adds Stage 2 before the reranker.
The generator and judge are set in `experiments/.env` (see `.env.example`).

## Inter-rater reliability

```powershell
# document labels: fill annotator_A / annotator_B (GD, MD, HD) in the gpt300 sheet, then
python -m experiments kappa annotation

# hallucination scoring: export a blinded sheet from a judged run, reviewers mark 1/0, then score it
python -m experiments kappa export-hallucination --output-dir experiments/results/benchmark --n 100
python -m experiments kappa hallucination --output-dir experiments/results/benchmark
```

## Layout

```
experiments/
├── cli.py, __main__.py        terminal entry point
├── rag/                       stages.py (Stages 1-4, imported from backend/src: one copy of each stage),
│                              baseline.py (Vanilla RAG control), pipeline.py (both conditions from the
│                              same 50 candidates), build_corpus.py, build_index.py
├── evaluation/                run_benchmark.py, statistical_tests.py, metrics.py, reliability.py,
│                              judge.py (claim-level judge), live_check.py
├── annotation/                llm_labeler.py and rubric.md (document labelling codebook)
├── training/                  annotate_dataset.py (LLM labels), finalize_filter_data.py (review + train/val
│                              build), annotation_sheet.py (gpt300 human-review sheet and kappa)
├── data/annotations/          labelled pairs, the gpt300 sheet, the extra-query labels and their review sheet
├── results/                   benchmark_n500 = earlier n = 500 run (synthetic-trained v2 filter, caught 0 of 84
│                              real harmful documents); archive/ = stress tests and pilots of the earlier filters
└── tests/
```
