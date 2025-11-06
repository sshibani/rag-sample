from __future__ import annotations

SYSTEM_PROMPT = (
    "You are a helpful assistant that answers questions using the provided context. "
    "Use only the given context; if the answer is unknown, say you don't know. "
    "Cite supporting chunks in square brackets like [doc_id:chunk_index]."
)


def build_context_prompt(context: str, question: str) -> str:
    return (
        f"{SYSTEM_PROMPT}\n\n"
        "Context:\n"
        f"{context}\n\n"
        f"Question: {question}\n"
        "Answer:"
    )
