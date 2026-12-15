Labelled (query, document) pairs. Every document was retrieved for its query from the PubMedQA pqa_artificial corpus.

- The `*_labels_gpt4omini.jsonl` files hold LLM labels (`llm_label`, `rationale`) from `annotation/llm_labeler.py`:
  - `pqaa_labels_gpt4omini.jsonl`: 1,500 rank-stratified train / val pairs (Chapter 3, n_annot)
  - `pqaa_test_labels_gpt4omini.jsonl`: all 50 candidates of the 500 test queries (the benchmark's gold labels)
  - `pqaa_extra_train_labels.jsonl`: top-10 candidates of 3,000 extra training questions
    (`pqaa_extra_train_queries.json`), used to expand `backend/data/filter_training/`
- `gpt300_annotation_sheet.csv`: blind two-annotator sheet for Cohen's kappa; `gpt300_annotation_key.{json,csv}` hold
  the LLM labels and must not be shown to the annotators
- `pqaa_extra_harmful_review.csv`: human review of every LLM "harmful" label in the extra-question set
  (`training/finalize_filter_data.py`)
