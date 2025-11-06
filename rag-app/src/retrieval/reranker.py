from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from typing import List, Protocol, Sequence

from config.settings import Settings


LOGGER = logging.getLogger("reranker")


class RerankError(RuntimeError):
    """Raised when reranking fails."""


class RerankTimeout(RerankError):
    """Raised when reranking exceeds the configured timeout."""


class Reranker(Protocol):
    provider: str

    def score(self, query: str, passages: Sequence[str]) -> List[float]:
        ...


class NoneReranker:
    provider = "none"

    def score(self, query: str, passages: Sequence[str]) -> List[float]:  # noqa: ARG002
        return [0.0] * len(passages)


class BgeReranker:
    provider = "bge"

    def __init__(self, *, model_name: str = "BAAI/bge-reranker-base") -> None:
        try:
            from sentence_transformers import CrossEncoder  # type: ignore
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RerankError(
                "BGE reranker requires the 'sentence-transformers' extra. Install with `pip install rag-sample[hf]`."
            ) from exc
        self._model = CrossEncoder(model_name)

    def score(self, query: str, passages: Sequence[str]) -> List[float]:
        pairs = [[query, passage] for passage in passages]
        scores = self._model.predict(pairs)  # type: ignore[attr-defined]
        return [float(score) for score in scores]


class CohereReranker:
    provider = "cohere"

    def __init__(self, api_key: str, *, model: str = "rerank-english-v3.0") -> None:
        if not api_key:
            raise RerankError("COHERE_API_KEY must be provided for Cohere reranking.")
        try:
            import cohere  # type: ignore
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RerankError("Cohere reranker requires the 'cohere' package.") from exc
        self._client = cohere.Client(api_key)
        self._model = model

    def score(self, query: str, passages: Sequence[str]) -> List[float]:
        response = self._client.rerank(
            model=self._model,
            query=query,
            documents=list(passages),
            top_n=len(passages),
        )
        scores = [0.0] * len(passages)
        for result in response.results:
            scores[result.index] = float(result.relevance_score)
        return scores


def build_reranker(settings: Settings) -> Reranker:
    provider = settings.rerank_provider
    if provider == "none":
        return NoneReranker()
    if provider == "bge":
        return BgeReranker()
    if provider == "cohere":
        return CohereReranker(settings.cohere_api_key or "")
    if provider in {"jina", "voyage", "llm"}:
        raise NotImplementedError(f"Rerank provider '{provider}' is not implemented yet.")
    raise RerankError(f"Unknown rerank provider '{provider}'.")


def truncate_passage(text: str, max_chars: int) -> str:
    if max_chars <= 0:
        return text
    return text if len(text) <= max_chars else text[:max_chars]


def score_with_timeout(
    reranker: Reranker,
    query: str,
    passages: Sequence[str],
    *,
    timeout_seconds: float,
) -> List[float]:
    def _score_batch() -> List[float]:
        return reranker.score(query, passages)

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(_score_batch)
        try:
            return future.result(timeout=timeout_seconds)
        except FutureTimeoutError as exc:
            future.cancel()
            raise RerankTimeout(f"Reranking timed out after {timeout_seconds:.2f}s") from exc


__all__ = [
    "BgeReranker",
    "CohereReranker",
    "NoneReranker",
    "RerankError",
    "RerankTimeout",
    "Reranker",
    "build_reranker",
    "score_with_timeout",
    "truncate_passage",
]
