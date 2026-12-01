# BRAIN_MEMORY.md — SafeMedAI working index

Read this before re-scanning scripts or multi-MB JSON. Update at the end of every phase.
Last updated: 2026-11-30. Paper due 2026-12-02. **Defense 2026-12-03.**

---

## (a) File paths and responsibilities

| Path | Responsibility |
|---|---|
| `backend/src/stage2_filter/filter.py` | `SafeMedFilter` cross-encoder, `save_filter`, `load_filter`, `encode`. Holds `BASE`, `STAGE3_RERANKER`, `MAX_LENGTH`, `LABELS`. |
| `backend/src/stage2_filter/train.py` | Fine-tunes the filter, sweeps tau on validation, freezes it. CLI: `--base --epochs --bs --lr --seed --out --limit --allow-stage3-base`. |
| `backend/src/rag/generator.py` | Stage 4 prompt. Binary `Decision: yes` / `Decision: no` only. |
| `backend/src/api/app.py`, `schemas.py` | FastAPI. `/api/experiment/summary|queries|queries/{pubid}`; `AtomicClaim`, `ConditionBreakdown`, `EvaluationBreakdown`. |
| `experiments/rag/baseline.py` | Pipeline constants `CANDIDATES=50, POOL_SIZE=30, TOP_K=5`; `load_pqaa()`. Control = "Standard RAG with Reranking". |
| `experiments/rag/pipeline.py` | Treatment pipeline (SafeMedAI). |
| `experiments/evaluation/run_benchmark.py` | `judge_all`, `JUDGE_COST_PER_ANSWER`, H1/H2a/H2b/H3/H4 mapping, `decide_prespecified()`. |
| `experiments/evaluation/statistical_tests.py` | `mcnemar`, `mcnemar_paired`, `shapiro_wilk`, `paired_t_test`, `sign_flip_permutation`, `bootstrap_ci_proportion_difference`. No Wilcoxon. |
| `experiments/evaluation/resume_judging.py` | Resumable judging. `--status --limit --judgments-file --allow-judge-change --compare-judges --analyze-only`. NOTE: `--judgments-file` takes a BARE FILENAME inside the run dir, not a path. |
| `experiments/rescore_current_filter.py` | Applies a filter to recorded candidates; no network. CLI: `--filter-dir --out`. |
| `experiments/annotation/reviewer_sheets.py` | `split()` / `merge()` for blind reviewer sheets. |
| `experiments/tests/test_condition_parity.py` | Locks 50/30/5 and Stage2/Stage3 base separation. |

## (b) Locked configuration

- Splits (`backend/data/processed/pqaa_splits.json`, seed 42): **train 1000, val 250, test 500**.
- Filter training rows: **27,750** (all retrieved; 0 synthetic). Validation rows: **5,000**.
- Pipeline: `CANDIDATES=50`, `POOL_SIZE=30` (both conditions), `TOP_K=5`. `MAX_LENGTH=256`.
- Stage 1 retriever: `all-MiniLM-L6-v2` + FAISS over 211,269 abstracts.
- Stage 3 reranker: `cross-encoder/ms-marco-MiniLM-L-6-v2`.
- Stage 4 generator: `gpt-4o-mini`, temperature 0, 150-word cap, binary decision.
- HD base rate in test candidates: **0.0034** (84 of 25,000).
- Statistics: McNemar exact binomial when b+c<25 else Yates chi-square; Shapiro-Wilk then paired t with Cohen d_z or 10,000-flip sign-flip permutation; 10,000-resample percentile bootstrap CIs.

### Filter models

| Model dir | Base encoder | hidden | tau | val HD F1 |
|---|---|---|---|---|
| `backend/models/stage2_filter` (old) | `cross-encoder/ms-marco-MiniLM-L-6-v2` | 384 | 0.34 | 0.0621 |
| `backend/models/filter_biomed_seed44` | `BiomedNLP-BiomedBERT-base-uncased-abstract` | 768 | **0.85** | **0.1176** |

3-seed stability (validation): seed 42 tau 0.72 F1 0.0690 recall 0.0435 FPR 0.0020; seed 43 tau 0.36 F1 0.0915 recall 0.1522 FPR 0.0202; seed 44 tau 0.85 F1 0.1176 recall 0.0870 FPR 0.0036. Seed 44 selected by the pre-specified rule (max validation HD F1).
Seed 44 validation confusion: TP 4, FP 18, FN 42, TN 4936; precision 0.1818.

**Known defect, now fixed:** `save_filter` used to write the module default as `base`, not the
checkpoint actually trained with. `load_filter` now prefers `base_encoder`. Old configs still load.

**Finding:** the OLD filter was trained from the Stage 3 reranker checkpoint, which Tool Revision
Matrix item 4 forbids. Seed 44 resolves that.

## (c) Schema contracts

- `benchmark_traces.jsonl` — 500 lines, one per test query, both conditions.
- `judgments*.jsonl` — one line per blinded answer, keyed by `code`; 1000 codes = 500 queries x 2 conditions.
- `blinding_key.json` — `order` (codes) and `key[code] = {pubid, condition}`.
- Judge files are kept SEPARATE per judge and never merged.

## (d) Phase checklist

- [x] Splits frozen; 500-query benchmark run (traces 8 Oct)
- [x] Stage 2 retrained on BiomedBERT, 3 seeds, tau frozen on validation
- [x] seed 44 downloaded and loads locally
- [x] Rescore seed 44 complete (2h05m)
- [x] Judging ALL 500 queries complete (gpt-4o, $6.30). Was: 300 remaining queries — NOT RUNNING. Judge must be gpt-4o (`.env` SAFEMED_JUDGE_MODEL),
      NOT gpt-4o-mini: that is the generator, so it would be self-evaluation. Options: gpt-4o $6.30
      (75 min) or qwen2.5-7b local free (763 answers left, ~22 h).
- [ ] Human reviewer labelling (300 pairs x 2) — NOT STARTED, blocks Tables 15-16
- [ ] Judge-vs-human validation — blocked on the above
- [x] Ch4 section 4.0 added: verified configuration tables 14a/14b
- [x] Ch4 section 4.1.5 rewritten with real 3-seed numbers
- [x] Chapters 4-5 written: documents/Thesis_Chapters_4-5_Final.md
- [ ] scripts/01-04, 06; defense guide; docx exports
- [ ] Cohen's kappa (reviewers) — ONLY remaining gap

## (g) FINAL RESULTS at N=500 (evaluation_results_full.json)

All four hypotheses NOT SUPPORTED.

| | control | treatment | b/c | p |
|---|---|---|---|---|
| H1 Hallucination | 0.480 | 0.512 | 49/65 | 0.1601, CI [-0.0740,+0.0100] |
| H2a HD-induced | 0.020 | 0.020 | 0/0 | 1.0 |
| H2b Accuracy | 0.264 | 0.256 | 6/2 | 0.2891 |
| H3 HD@Top-5 | 0.0096 | 0.0096 | - | 1.0 |
| H4 Hit@5 | 0.476 | 0.470 | 3/0 | 0.25 |
| sec. UCR | 0.1014 | 0.1029 | - | 0.8381 |

THE MECHANISM (use this at defense):
- 489 of 500 queries got an IDENTICAL Top-5 in both conditions
- only 43 of 200 answers were byte-identical -> generator nondeterminism
- generator regenerated at temp 0: text reproduces 20%, flag 85%, kappa 0.6939 (BELOW 0.80)
- noise floor 15 points vs H1 effect 3.2 points -> undetectable at ANY n
- reranker already holds HD at 0.0096 of Top-5 before filtering
- max P(HD) non-harmful 0.5207 > max harmful 0.4165 -> no threshold separates

Three filters: primary tau 0.80 AUROC 0.6140 caught 0; retrained tau 0.34 AUROC 0.7779 caught 6
(330 removed, 50 GD lost); biomedical tau 0.85 AUROC 0.7267 caught 3 (29 removed, 1 GD lost).

## (e) Verified numbers

- Only **20 of 500** queries have a harmful document in the control Top-5. Old filter cleared 3. H3 needs 6.
- Old filter rescore: HD@Top-5 0.0096 -> 0.0080, improved 3 of 500, p = 0.2568. Hit@5 0.4760 -> 0.4700, p = 0.2500.
- McNemar floor: b+c=3 gives minimum two-sided p = 0.25. Need b+c >= 6 for p < 0.05.
- Judge files: `judgments.jsonl` 400 lines (gpt-4o, 200 queries); `judgments_local.jsonl` 214 (qwen2.5-7b, stopped); `judgments_4omini.jsonl` (gpt-4o-mini, in progress, target 1000).
- Judge cost per answer: gpt-4o 0.0105, gpt-4o-mini 0.0006. Budget remaining ~1.61 USD.


## (f) Verified identifiers — paper must match these exactly

| Stage | Identifier | Source of truth |
|---|---|---|
| 1 retriever | `sentence-transformers/all-MiniLM-L6-v2` | `backend/src/rag/retriever.py:9` |
| 2 filter (reported) | `microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract` | `filter_biomed_seed44/filter_config.json` |
| 3 reranker | `cross-encoder/ms-marco-MiniLM-L-6-v2` | `filter.py` STAGE3_RERANKER |
| 4 generator | `gpt-4o-mini`, temp 0.0, 150-word cap, max 200 tokens | `generator.py:13,22,63,69` |
| 5 judge | `gpt-4o` | `judge.py:10` DEFAULT_JUDGE_MODEL + `.env` |

Corpus 211,269 abstracts. 3-seed stability (validation): HD F1 0.0927 (SD 0.0243), recall 0.0942
(SD 0.0547), FPR 0.0086 (SD 0.0101). Seed 44 reported, chosen by pre-specified max-validation-F1 rule.
