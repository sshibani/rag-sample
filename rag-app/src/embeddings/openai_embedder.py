from __future__ import annotations

from typing import List

from openai import OpenAI

from config.settings import get_settings
from embeddings.base import Embeddings


class OpenAIEmbedder(Embeddings):
    def __init__(self, *, model: str | None = None) -> None:
        settings = get_settings()
        self.model = model or settings.embedding_model
        api_key = settings.openai_api_key
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is required for OpenAI embeddings.")
        self.client = OpenAI(api_key=api_key)
        self._dim: int | None = None

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        response = self.client.embeddings.create(model=self.model, input=texts)
        vectors = [item.embedding for item in response.data]
        if vectors and self._dim is None:
            self._dim = len(vectors[0])
        return vectors

    def dim(self) -> int:
        if self._dim is None:
            raise RuntimeError("Embedding dimension unknown; call embed_texts first.")
        return self._dim
