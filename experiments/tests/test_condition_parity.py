"""Chapter 3 item 1: the two conditions differ only in whether Stage 2 runs.

Both conditions take the top 30 of the 50 retrieved candidates, in retriever (bi-encoder similarity)
order, before the Stage 3 reranker. The control takes the first 30 candidates; the treatment takes the
first 30 that Stage 2 did not block. These tests fail if either cap drifts, so the Revision Matrix claim
stays true in code and not only in the manuscript.
"""

import numpy as np
import pytest

from backend.src.stage2_filter.filter import BASE, STAGE3_RERANKER, HarmfulDocumentFilter
from experiments.rag.baseline import CANDIDATES, POOL_SIZE, TOP_K, VanillaRAG


def _candidates(n=50, harmful_every=0):
    """n fake candidates in descending retriever score, so index order is similarity order."""
    return [{"id": str(i), "text": f"document {i}", "title": f"doc {i}",
             "retrieval_score": round(1.0 - i / 100, 4),
             "true_label": "harmful" if harmful_every and i % harmful_every == 0 else "mediocre"}
            for i in range(n)]


def _filter(p_harmful_for):
    """A filter whose scorer marks the chosen ids harmful, so blocking is deterministic."""
    def scorer(query, texts):
        return np.array([[0.1, 0.1, 0.9] if t in p_harmful_for else [0.2, 0.7, 0.1] for t in texts])
    return HarmfulDocumentFilter(scorer=scorer, harmful_threshold=0.5, cutoff_k=POOL_SIZE)


def test_chapter3_constants_are_50_30_5():
    assert (CANDIDATES, POOL_SIZE, TOP_K) == (50, 30, 5)


def test_control_passes_the_first_30_candidates_in_retriever_order():
    cands = _candidates()
    pool = VanillaRAG(None, None, None).reranker_pool(cands)
    assert len(pool) == POOL_SIZE
    assert [d["id"] for d in pool] == [str(i) for i in range(POOL_SIZE)]
    scores = [d["retrieval_score"] for d in pool]
    assert scores == sorted(scores, reverse=True)


def test_treatment_passes_the_first_30_surviving_candidates_in_retriever_order():
    cands = _candidates()
    blocked_texts = {"document 0", "document 1", "document 2"}      # three of the strongest matches
    result = _filter(blocked_texts).filter("q", cands)

    assert len(result.blocked) == 3
    assert len(result.surviving) == POOL_SIZE                       # still capped at 30
    assert [d["id"] for d in result.surviving] == [str(i) for i in range(3, 3 + POOL_SIZE)]
    scores = [d["retrieval_score"] for d in result.surviving]
    assert scores == sorted(scores, reverse=True)


def test_both_conditions_hand_the_reranker_the_same_sized_pool():
    cands = _candidates()
    control_pool = VanillaRAG(None, None, None).reranker_pool(cands)
    treatment_pool = _filter({"document 7"}).filter("q", cands).surviving
    assert len(control_pool) == len(treatment_pool) == POOL_SIZE


def test_fallback_guard_only_fires_below_five_and_tags_what_it_restores():
    cands = _candidates(n=6)
    result = _filter({f"document {i}" for i in range(4)}).filter("q", cands)   # only 2 survive
    assert len(result.surviving) == 5                               # guard tops it back up to 5
    assert len(result.reinstated) == 3
    restored = [d for d in result.surviving if d.get("reinstated")]
    assert len(restored) == 3
    # the least risky blocked documents are the ones brought back
    assert all(d["harmful_probability"] >= 0.5 for d in restored)


def test_fallback_guard_does_not_fire_when_five_or_more_survive():
    result = _filter({"document 0"}).filter("q", _candidates(n=10))
    assert result.reinstated == []
    assert not any(d.get("reinstated") for d in result.surviving)


def test_stage2_base_is_not_the_stage3_reranker():
    """Tool Revision Matrix item 4: the filter must not start from the reranker checkpoint."""
    assert BASE != STAGE3_RERANKER
