from __future__ import annotations

from typing import Any, Dict, List, Optional, TypedDict

from config.settings import get_settings
from embeddings.base import Embeddings
from vectorstore.qdrant_store import QdrantVectorStore


class RetrievedChunk(TypedDict):
    id: str
    text: str
    score: float
    metadata: Dict[str, Any]


class Retriever:
    def __init__(
        self,
        embeddings: Embeddings,
        vector_store: QdrantVectorStore,
        *,
        top_k: int | None = None,
    ) -> None:
        settings = get_settings()
        self.embeddings = embeddings
        self.vector_store = vector_store
        self.top_k = top_k or settings.default_top_k

    def retrieve(
        self,
        query: str,
        *,
        filters: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None,
    ) -> List[RetrievedChunk]:
        query_vector = self.embeddings.embed_texts([query])[0]
        top_limit = limit or self.top_k
        results = self.vector_store.search(query_vector, top_k=top_limit, filters=filters)
        chunks: List[RetrievedChunk] = []
        for match in results:
            payload = match.payload or {}
            chunks.append(
                RetrievedChunk(
                    id=str(match.id),
                    text=payload.get("text", ""),
                    score=match.score or 0.0,
                    metadata={k: v for k, v in payload.items() if k != "text"},
                )
            )
        return chunks
