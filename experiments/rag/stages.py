"""The pipeline stages, imported from the backend so the benchmark runs exactly the code the web app runs.

Stage 1 (retriever), Stage 2 (the researchers' filter), Stage 3 (reranker), Stage 4 (generator + attribution) and the
shared LLM client all live in backend/src. The experiments only add what the web app does not need: the Vanilla RAG
baseline (baseline.py), both conditions from the same candidates (pipeline.py) and the corpus / index builders.
"""

import os
import sys

_BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "backend"))
if _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)

from src.rag.attribution import attribute_answer  # noqa: E402,F401
from src.rag.generator import AnswerGenerator, GeneratorUnavailableError  # noqa: E402,F401
from src.rag.live_pubmed import LivePubMedRetriever  # noqa: E402,F401
from src.rag.llm_client import chat_completion, make_client  # noqa: E402,F401
from src.rag.reranker import Reranker  # noqa: E402,F401
from src.rag.retriever import DEFAULT_MODEL, BiEncoderRetriever, index_path_for  # noqa: E402,F401
from src.stage2_filter.filter import FilterResult, HarmfulDocumentFilter  # noqa: E402,F401
