# Manuscript Sync Summary

**For the proponents filling the bracketed placeholders in Chapter 3 and Appendix A, and for the panel
checking the code against the Tool Revision Matrix.**

Generated 29 November 2026 from the working tree at commit `fd8f68c` (2026-10-08) plus the uncommitted
changes listed in Section 7. Every value below was read from code or from a results file on disk; nothing
is estimated. Values that do not exist yet are marked **PENDING** rather than filled with a placeholder.

---

## 1. Dataset sizes (Chapter 3, Research Design)

| Placeholder | Value | Source |
|---|---|---|
| `[N_train]` | **1,000** queries | `backend/data/processed/pqaa_splits.json` → `train` |
| `[N_val]` | **250** queries | same file → `val` |
| `[N_test]` | **500** queries | same file → `test` |
| Split seed | **42** | same file → `seed` |
| Corpus size | **211,269** abstracts | `backend/data/processed/pqaa_corpus.json` |
| Corpus source | `pqa_artificial` (`backend/data/raw/ori_pqaa.json`) | same file → `source` |

**Filter training pairs** (`backend/data/filter_training/`), current version:

| File | Pairs | GD | MD | HD |
|---|---|---|---|---|
| `train.jsonl` | 27,750 | 3,025 | 24,427 | **298** |
| `val.jsonl` | 5,000 | 565 | 4,389 | **46** |

The superseded first version is kept as `train_v1.jsonl` (2,250 pairs, 21 HD) and `val_v1.jsonl`
(500 pairs, 8 HD). The `safemed_filter_v2` model in `backend/models/` was trained on a different set again
(2,781 pairs, of which **531 of its 552 HD pairs were LLM-written synthetic text**, per
`Filter_training_data` in `results/statistical_report.json`). State in Chapter 3 which of these three sets
trained the filter being reported; they are not interchangeable.

## 2. Annotation and human validation

| Placeholder | Value | Source |
|---|---|---|
| `[n_annot]` | **300** (query, document) pairs | `experiments/data/annotations/gpt300_annotation_sheet.csv` |
| Stratification | 183 MD / 88 GD / 29 HD, seed 42 | `gpt300_annotation_key.csv` |
| `[n_human]` | **0** — **PENDING** | both annotator columns empty in all 300 rows |
| `[n_val_answers]` | **0** — **PENDING** | no `human_hallucination_labels.jsonl`; the 100-per-condition check in Chapter 3 has not been run |
| Document-label kappa (LLM vs human) | **PENDING** | `validation_and_reliability.document_annotation_llm_vs_human.status = not_available` |
| Judge-vs-human kappa | **PENDING** | `validation_and_reliability.judge_vs_human.status = not_available` |

Do not report either kappa until these are collected. See `documents/Annotation_Protocol.md` for the
procedure and `documents/Human_Validation_Status.md` for what is and is not usable.

**Reliability checks that have been run** (`results/statistical_report.json`):

| Check | n | Result |
|---|---|---|
| Judge re-scoring consistency | 40 answers | flag agreement **0.95**, kappa **0.8992**, mean abs UCR difference **0.0507** |
| Generator stability at temperature 0 | 20 queries | identical text **0.20**, decision agreement **0.90**, flag agreement **0.85**, kappa **0.6939** |
| Filter seed stability (validation) | seeds 42/43/44 | TPR **0.854 ± 0.063**, FPR **0.0298 ± 0.0071**, selected seed **43** |

The generator flag agreement of 0.85 matters for Chapters 4 and 5: regeneration at temperature 0 flips the
answer-level hallucination flag about 15% of the time.

## 3. Models and fixed settings

| Placeholder | Value | File |
|---|---|---|
| Stage 1 retriever | `sentence-transformers/all-MiniLM-L6-v2`, FAISS, top-50 | `backend/src/rag/retriever.py:9` |
| Stage 2 base checkpoint | `cross-encoder/ms-marco-MiniLM-L-6-v2` | `backend/src/stage2_filter/filter.py:26` |
| Stage 2 head | `nn.Linear(384, 3)` over the `[CLS]` vector, dropout 0.1, max_length 256 | `filter.py:44-50` |
| Stage 3 reranker | `cross-encoder/ms-marco-MiniLM-L-6-v2`, keep top-5 | `backend/src/rag/reranker.py:5` |
| Stage 4 generator | `gpt-4o-mini`, temperature **0** | `backend/src/rag/generator.py:13` |
| Generator word limit | **150 words** for the explanation | `generator.py` rule 2 |
| Judge model | `gpt-4o` | `experiments/evaluation/judge.py:10` |
| Labelling model | `gpt-4o-mini`, temperature 0 | `experiments/annotation/llm_labeler.py:24` |
| Candidate pool | 50 retrieved → 30 to the reranker → 5 to the generator | `experiments/rag/baseline.py:12-14` |
| Fallback guard | reinstate lowest P(HD) until **5** remain, tagged `reinstated` | `filter.py:30, 98-119` |

**Generator snapshot: PENDING.** The code pins the alias `gpt-4o-mini`, not a dated snapshot such as
`gpt-4o-mini-2024-07-18`, and the frozen run recorded only the alias
(`provenance.generator_model = gpt-4o-mini`). Either set `SAFEMED_LLM_MODEL` to a dated identifier and
record it, or state in Chapter 3 that the alias was used and give the run date (run started **2026-10-07**).

## 4. Threshold tau (Matrix, Chapter 3 item 2)

Tau is **not** hardcoded in the evaluation path: `HarmfulDocumentFilter` reads `tau_safe` from
`filter_config.json` (`filter.py:145-151`) and `run_benchmark.py` prints the value it loaded.

| Model folder | tau | Validation HD metrics | Used by |
|---|---|---|---|
| `backend/models/stage2_filter` (active default) | **0.34** | precision 0.0435, TPR 0.1087, F1 **0.0621** | the tool and `experiments/` |
| `backend/models/safemed_filter_v2` | **0.80** | precision 0.8718, recall 0.9107, F1 **0.8908**, AUROC 0.9438 | the frozen `results/statistical_report.json` |

Tuning rule, as implemented: sweep tau on the **validation partition only**, keep the tau with the highest
harmful-class F1, ties to the higher tau, then freeze it into `filter_config.json` before any test query is
scored (`backend/src/stage2_filter/train.py`, `choose_tau` and `main`).

The sweep range was `0.05..0.95`; it is now **`0.01..0.99`** to match what the Matrix states (changed in
this pass). Re-running `train.py` is required for the stored tau to reflect the wider sweep.

The two rows above differ by a factor of two in tau and by more than ten in validation F1, because they were
trained on different label sets. Chapter 3 must name which one it is describing.

## 5. Completed benchmark metrics

### 5a. Frozen run — `safemed_filter_v2`, tau = 0.80 (`results/statistical_report.json`)

Run started 2026-10-07; 500 test queries generated, **200** judged in both conditions, 400 answers judged;
alpha = 0.05, 10,000 bootstrap resamples, 10,000 permutation flips, seed 42, no multiplicity correction.

**RQ1, filter detection** (25,000 candidates, 84 labelled HD):

| Metric | Value | 95% CI |
|---|---|---|
| TP / FP / FN / TN | 0 / 20 / 84 / 24,896 | — |
| TPR | **0.0000** | [0.0000, 0.0000] |
| FPR | 0.0008 | [0.0004, 0.0013] |
| Precision | **0.0000** | [0.0000, 0.0000] |
| F1 | **0.0000** | [0.0000, 0.0000] |
| AUROC | 0.6140 | [0.5305, 0.6940] |
| PR-AUC | 0.0134 | [0.0072, 0.0246] |

P(HD) summary: mean 0.1143 for HD, 0.0551 for non-HD; **max HD = 0.75 against tau = 0.80**, so no harmful
document could be blocked at that threshold. Zero fallback reinstatements occurred in the whole run.

**RQ2, binary outcomes (n = 200, McNemar):**

| Outcome | Control | Treatment | b | c | Method | p | Difference (95% CI) |
|---|---|---|---|---|---|---|---|
| H1 Hallucination Rate | 0.465 | 0.485 | 23 | 27 | chi-square w/ continuity, 0.18 | **0.671** | −0.020 [−0.09, 0.05] |
| H2 HD-induced Hallucination Rate | 0.010 | 0.010 | 0 | 0 | no discordant pairs | **1.000** | 0.000 [0.00, 0.00] |
| H2 Answer Accuracy | 0.295 | 0.295 | 1 | 1 | exact binomial | **1.000** | 0.000 [−0.015, 0.015] |

**RQ3:** H3 HD@Top-5 control 0.0096 vs treatment 0.0096 (identical). H4 Hit@5 — see 5b.

**All four hypotheses: not supported** (`Hypotheses_summary`).

### 5b. Confirmatory re-analysis — `stage2_filter`, tau = 0.34 (`results/rescore_statistics.json`)

Same 500 test queries and the same 25,000 recorded candidates; Stages 2 and 3 re-run with the retrained
filter. No new generation, so H1 and H2 are not re-estimated.

| RQ1 metric | tau = 0.80 model | tau = 0.34 model |
|---|---|---|
| TPR | 0.0000 | **0.0714** (6 of 84) |
| FPR | 0.0008 | 0.0130 |
| Precision | 0.0000 | **0.0182** |
| F1 | 0.0000 | **0.0290** |
| AUROC | 0.6140 | **0.7779** |
| PR-AUC | 0.0134 | 0.0150 |
| Candidates removed | 20 | 330 |
| Ground-truth documents removed | 8 | **50** |

P(HD) separation: harmful documents reach at most **0.4165** while non-harmful reach **0.5207**, so the
highest-scoring non-harmful document outranks every harmful one.

| Hypothesis | Test | Result |
|---|---|---|
| H3 HD@Top-5 | Shapiro-Wilk W = 0.0468, p = 4.7e-44 → 10,000-flip sign-flip permutation | control 0.0096 vs treatment 0.0080, mean difference 0.0016, **p = 0.2568**, not significant |
| H4 Hit@5 | McNemar, b = 3, c = 0, exact binomial | control 0.476 vs treatment 0.470, **p = 0.25**, not significant |

## 6. Statistical procedures now implemented

`experiments/evaluation/statistical_tests.py` provides, matching the revised Chapter 3:

| Function | Used for |
|---|---|
| `mcnemar_paired` | H1 Hallucination Rate, H2a HD-induced rate, H2b Answer Accuracy, H4 Hit@5 |
| `paired_difference_test` | H3 HD@Top-5 and the secondary Unsupported-Claim Rate |
| `shapiro_wilk`, `paired_t_test`, `sign_flip_permutation` | the components of the rule above |
| `bootstrap_ci_mean`, `bootstrap_ci_proportion_difference` | every 95% CI, 10,000 resamples |

McNemar uses the exact two-sided binomial when b + c < 25 and chi-square with continuity correction
otherwise. `paired_difference_test` runs Shapiro-Wilk on the paired differences, then a paired t-test with
Cohen's d_z if p >= 0.05, else a 10,000-flip sign-flip permutation test. Wilcoxon signed-rank remains in the
file only so earlier runs reproduce, and is no longer called by any hypothesis.

CLI defaults are now `--n-bootstrap 10000` and `--n-permutations 10000`.

## 7. Changes made in this pass

| File | Change |
|---|---|
| `experiments/evaluation/statistical_tests.py` | added McNemar, Shapiro-Wilk, paired t with d_z, sign-flip permutation, proportion-difference bootstrap; docstring no longer claims McNemar is unused |
| `experiments/evaluation/run_benchmark.py` | H1-H4 remapped to the revised Chapter 3 outcomes and tests; `decide_prespecified` added; summary text and printer rewritten; bootstrap default 2,000 → 10,000; `--n-permutations` added |
| `backend/src/rag/generator.py` | prompt now permits only `Decision: yes` / `Decision: no` |
| `backend/src/api/app.py`, `backend/src/api/schemas.py`, `experiments/evaluation/live_check.py` | decision parsers and schema accept yes/no only |
| `frontend/src/lib/display.ts` | decision regex yes/no only; the amber `maybe` badge removed |
| `experiments/rag/pipeline.py`, `experiments/rag/baseline.py` | control condition renamed **Standard RAG with Reranking** |
| `backend/src/stage2_filter/train.py` | tau sweep widened to 0.01-0.99; docstring states validation-only and freeze-before-test |
| `frontend/src/components/workspace/SourcesPanel.tsx` | shows the Stage 1 retrieval score beside the reranker score (Tool item 5) |
| `frontend/src/components/workspace/SafetyPanel.tsx` | pool size and reinstatement count read from the response; purpose note for the filter added (Tool item 2) |
| `frontend/src/lib/api.ts`, `DocumentDetailModal.tsx` | typed the new fields; fixed a pre-existing `category` type error |
| `experiments/tests/test_benchmark.py` | two tests rewritten for the new hypothesis set |

Verification: `python -m pytest experiments/tests -q` → **39 passed**; `tsc --noEmit` → **clean**.

## 8. Environment

Python **3.14.7**, Windows 11 (10.0.26200).

| Package | Version | Package | Version |
|---|---|---|---|
| torch | 2.14.0+cpu | numpy | 2.5.3 |
| transformers | 5.17.0 | scipy | 1.18.1 |
| sentence-transformers | 6.1.0 | scikit-learn | 1.9.1 |
| faiss | 1.15.1 | openai | 3.19.0 |
| pandas | 3.0.6 | pydantic | 2.13.5 |
| fastapi | 0.141.1 | | |

## 9. Still outstanding

1. **Human validation** — `[n_human]` and `[n_val_answers]` are zero; neither kappa can be reported.
2. **Generator snapshot** — pin a dated `gpt-4o-mini-YYYY-MM-DD` or state that the alias was used.
3. **Which filter is the thesis** — tau = 0.34 and tau = 0.80 are different models trained on different
   labels. Chapter 3's training-data description and Chapter 4's numbers must name the same one.
4. **Top-30 cap** — see the note below; the code and the submitted Matrix text disagree.
5. **Tool items 1 and 6** — the hallucination-first claims view and the experiment/SOP view are not in the
   frontend. `atomic_claims` reaches the UI as plain strings with no judge labels, and `Workspace.tsx` has
   no experiment view. These are the two Matrix items still unimplemented.
6. **Re-run the benchmark** — every number in Section 5 predates the changes in Section 7. Chapter 4 should
   be regenerated from a fresh run once items 3 and 4 are settled.

> **Discrepancy to resolve before submission.** The Revision Matrix (p. 2) records the action taken as
> *"The Top-30 cap after the filter was removed ... each condition now passes its full pool to the
> reranker."* The code caps **both** conditions at 30 (`baseline.py` POOL_SIZE and `reranker_pool`;
> `filter.py` `cutoff_k` and `filter`), which is also parity-preserving but is not what the Matrix says.
> Either change the code to pass the full pool in both conditions, or correct the Matrix text. Do not leave
> them disagreeing.
>
> The Matrix also records under Tool item 6 that the experiment view shows *"Wilcoxon results"*. The revised
> Chapter 3 does not use Wilcoxon. That sentence needs updating to McNemar and the paired t / permutation
> tests.
