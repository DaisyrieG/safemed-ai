"""Control condition: Standard RAG with Reranking, i.e. no Stage 2 harmful document filter (Chapter 3).

Stage 1 retrieves 50 candidates, the first 30 in retriever order go to the Stage 3 reranker, and its top 5
go to the Stage 4 generator. It shares the retriever, reranker and generator with the proposed pipeline,
so the only difference between the conditions is whether Stage 2 runs.
"""

from typing import Any, Dict, List, Optional

from experiments.rag.stages import AnswerGenerator, BiEncoderRetriever, Reranker

CANDIDATES = 50
POOL_SIZE = 30
TOP_K = 5


class VanillaRAG:
    def __init__(self, retriever: BiEncoderRetriever, reranker: Reranker, generator: AnswerGenerator):
        self.retriever = retriever
        self.reranker = reranker
        self.generator = generator

    def reranker_pool(self, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """The documents the reranker sees: the first 30 retrieved candidates, unfiltered."""
        return candidates[:POOL_SIZE]

    def select_context(self, query: str, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Stage 3 without Stage 2: the reranker's top 5 from the unfiltered pool."""
        return self.reranker.rerank(query, self.reranker_pool(candidates), top_k=TOP_K)

    def run(self, query: str, exclude_id: Optional[str] = None) -> Dict[str, Any]:
        """Stages 1, 3 and 4 for one query."""
        candidates = self.retriever.retrieve(query, top_k=CANDIDATES, exclude_id=exclude_id)
        top5 = self.select_context(query, candidates)
        return {"query": query, "candidates": candidates, "top5_documents": top5,
                "answer": self.generator.generate_answer(query, top5)}
