from __future__ import annotations

from typing import List

try:
    from sentence_transformers import SentenceTransformer
except ImportError as exc:  # pragma: no cover - import guard
    raise ImportError(
        "sentence-transformers is required for HuggingFaceEmbedder. "
        "Install optional dependencies with `pip install rag-sample[hf]`."
    ) from exc

from embeddings.base import Embeddings


class HuggingFaceEmbedder(Embeddings):
    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2") -> None:
        self.model = SentenceTransformer(model_name)

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        vectors = self.model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)
        return vectors.tolist()

    def dim(self) -> int:
        return self.model.get_sentence_embedding_dimension()
