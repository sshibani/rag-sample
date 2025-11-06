from __future__ import annotations

from typing import List

from openai import OpenAI

from config.settings import get_settings
from llm.base import LLM


class OpenAILLM(LLM):
    def __init__(self, *, model: str | None = None, temperature: float | None = None) -> None:
        settings = get_settings()
        api_key = settings.openai_api_key
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is required for OpenAI LLM usage.")
        self.client = OpenAI(api_key=api_key)
        self.model = model or settings.llm_model
        self.temperature = temperature if temperature is not None else settings.llm_temperature

    def generate(self, messages: List[dict[str, str]]) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=self.temperature,
        )
        return response.choices[0].message.content or ""
