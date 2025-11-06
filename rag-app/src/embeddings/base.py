from __future__ import annotations

from typing import List, Protocol


class Embeddings(Protocol):
    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        ...

    def dim(self) -> int:
        ...
