Labelled (query, document) pairs for training the Stage 2 filter (`python -m src.stage2_filter.train`).

- `train.jsonl`: training pairs; `val.jsonl`: validation pairs, used to choose the best epoch and tau_safe.
- `train_v1.jsonl` / `val_v1.jsonl` (created on the first build): the original files, 2,250 and 500 pairs with
  21 and 8 harmful, taken from `experiments/data/annotations/pqaa_filter_{train,val}_v2.jsonl`.

Every document was retrieved for its query from the PubMedQA pqa_artificial corpus; LLM-written synthetic documents
are excluded. `label_source`: `own_context` = the question's own abstract; `llm:gpt-4o-mini` = a retrieved candidate
labelled by the LLM labeller; `human_review (...)` = a harmful label checked by a human reviewer.

The expanded files add the top-10 candidates of extra training questions drawn from the unused pqa_artificial questions
(never the test, validation or original training questions). Those questions are split 85 / 15 by question, so no
question has candidates in both files:

    python experiments/training/annotate_dataset.py --openai --extra-queries 3000 --pace 0 --workers 3
    python experiments/training/finalize_filter_data.py review-sheet   # reviewer checks every LLM "harmful" label
    python experiments/training/finalize_filter_data.py build          # applies the review, writes train / val
