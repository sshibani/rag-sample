"""BM25 sparse retrieval for hybrid search."""

from __future__ import annotations

import pickle
from pathlib import Path
from typing import Any, Dict, List, Optional

from rank_bm25 import BM25Okapi

from retrieval.retriever import RetrievedChunk
from utils.logging import get_logger
from vectorstore.qdrant_store import QdrantVectorStore

LOGGER = get_logger("sparse")


class BM25Retriever:
    """BM25 sparse retriever for lexical matching."""

    def __init__(
        self,
        *,
        vector_store: Optional[QdrantVectorStore] = None,
        corpus: Optional[List[Dict[str, Any]]] = None,
        index_path: Optional[str] = None,
    ) -> None:
        """
        Initialize BM25 retriever.

        Args:
            vector_store: Qdrant vector store to load corpus from
            corpus: Pre-loaded corpus (list of dicts with 'id', 'text', 'metadata')
            index_path: Path to load/save BM25 index
        """
        self.vector_store = vector_store
        self.corpus: List[Dict[str, Any]] = corpus or []
        self.index_path = index_path
        self.bm25: Optional[BM25Okapi] = None
        self.tokenized_corpus: List[List[str]] = []

    def build_index(
        self,
        *,
        collection_name: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Build BM25 index from corpus or Qdrant collection.

        If corpus is already provided, builds from corpus.
        Otherwise, fetches from Qdrant collection.

        Args:
            collection_name: Qdrant collection to index (if no corpus)
            filters: Optional filters to apply when fetching documents
        """
        # If corpus already exists, just build index from it
        if self.corpus:
            LOGGER.info("Building BM25 index from provided corpus...")
            # Tokenize corpus
            self.tokenized_corpus = [self._tokenize(doc["text"]) for doc in self.corpus]

            # Build BM25 index
            self.bm25 = BM25Okapi(self.tokenized_corpus)

            LOGGER.info("BM25 index built with %d documents", len(self.corpus))
            return

        # Otherwise, fetch from Qdrant
        if not self.vector_store:
            raise ValueError("vector_store required to build index from Qdrant")

        LOGGER.info("Building BM25 index from Qdrant collection...")

        # Fetch all documents from Qdrant
        # Note: This is a simplified version. In production, you'd want to
        # paginate through large collections
        try:
            points = self.vector_store.scroll_all_points(
                collection_name=collection_name,
                filters=filters,
                with_vectors=False,  # We only need text and metadata
            )
        except Exception as exc:
            LOGGER.error("Failed to fetch documents from Qdrant: %s", exc)
            raise

        # Build corpus
        self.corpus = []
        for point in points:
            payload = point.payload or {}
            doc = {
                "id": str(point.id),
                "text": payload.get("text", ""),
                "metadata": {k: v for k, v in payload.items() if k != "text"},
            }
            self.corpus.append(doc)

        # Tokenize corpus
        self.tokenized_corpus = [self._tokenize(doc["text"]) for doc in self.corpus]

        # Build BM25 index
        self.bm25 = BM25Okapi(self.tokenized_corpus)

        LOGGER.info("BM25 index built with %d documents", len(self.corpus))

    def _tokenize(self, text: str) -> List[str]:
        """
        Simple tokenization: lowercase + split on whitespace.

        Args:
            text: Text to tokenize

        Returns:
            List of tokens
        """
        return text.lower().split()

    def search(
        self,
        query: str,
        *,
        top_k: int = 50,
        min_score: float = 0.0,
    ) -> List[RetrievedChunk]:
        """
        Search using BM25.

        Args:
            query: Query text
            top_k: Number of results to return
            min_score: Minimum BM25 score threshold

        Returns:
            List of retrieved chunks with BM25 scores
        """
        if not self.bm25 or not self.corpus:
            LOGGER.warning("BM25 index not built. Building from vector store...")
            if self.vector_store:
                self.build_index()
            else:
                raise ValueError("BM25 index not built and no vector_store provided")

        # Tokenize query
        query_tokens = self._tokenize(query)

        # Get BM25 scores
        scores = self.bm25.get_scores(query_tokens)

        # Create scored results
        scored_results = [
            (idx, float(score))
            for idx, score in enumerate(scores)
            if score >= min_score
        ]

        # Sort by score descending
        scored_results.sort(key=lambda x: x[1], reverse=True)

        # Take top k
        scored_results = scored_results[:top_k]

        # Build result chunks
        chunks: List[RetrievedChunk] = []
        for idx, score in scored_results:
            doc = self.corpus[idx]
            chunks.append(
                RetrievedChunk(
                    id=doc["id"],
                    text=doc["text"],
                    score=score,
                    metadata=doc["metadata"],
                )
            )

        LOGGER.debug("BM25 search returned %d results", len(chunks))
        return chunks

    def save_index(self, path: Optional[str] = None) -> None:
        """
        Save BM25 index to disk.

        Args:
            path: Path to save index (uses self.index_path if not provided)
        """
        save_path = Path(path or self.index_path or ".cache/bm25_index.pkl")
        save_path.parent.mkdir(parents=True, exist_ok=True)

        with open(save_path, "wb") as f:
            pickle.dump(
                {
                    "bm25": self.bm25,
                    "corpus": self.corpus,
                    "tokenized_corpus": self.tokenized_corpus,
                },
                f,
            )

        LOGGER.info("BM25 index saved to %s", save_path)

    def load_index(self, path: Optional[str] = None) -> None:
        """
        Load BM25 index from disk.

        Args:
            path: Path to load index from (uses self.index_path if not provided)
        """
        load_path = Path(path or self.index_path or ".cache/bm25_index.pkl")

        if not load_path.exists():
            raise FileNotFoundError(f"BM25 index not found at {load_path}")

        with open(load_path, "rb") as f:
            data = pickle.load(f)
            self.bm25 = data["bm25"]
            self.corpus = data["corpus"]
            self.tokenized_corpus = data["tokenized_corpus"]

        LOGGER.info("BM25 index loaded from %s (%d documents)", load_path, len(self.corpus))


__all__ = ["BM25Retriever"]
