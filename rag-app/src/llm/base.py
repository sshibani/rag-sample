from __future__ import annotations

from typing import List, Protocol


class LLM(Protocol):
    def generate(self, messages: List[dict[str, str]]) -> str:
        ...
