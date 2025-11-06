from __future__ import annotations

import os
from typing import List

import requests

from llm.base import LLM


class MistralLLM(LLM):
    """Simple REST wrapper for Mistral API."""

    def __init__(self, *, model: str = "mistral-small-latest", temperature: float = 0.1) -> None:
        self.api_key = os.getenv("MISTRAL_API_KEY")
        if not self.api_key:
            raise RuntimeError("MISTRAL_API_KEY is required for Mistral usage.")
        self.model = model
        self.temperature = temperature
        self.url = "https://api.mistral.ai/v1/chat/completions"

    def generate(self, messages: List[dict[str, str]]) -> str:
        response = requests.post(
            self.url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "temperature": self.temperature,
                "messages": messages,
            },
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]
