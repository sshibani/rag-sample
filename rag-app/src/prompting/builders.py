from __future__ import annotations

from typing import Iterable, List

from retrieval.retriever import RetrievedChunk


def build_messages(question: str, chunks: Iterable[RetrievedChunk]) -> List[dict[str, str]]:
    context_lines = []
    for chunk in chunks:
        label = f"{chunk['metadata'].get('doc_id', 'doc')}:{chunk['metadata'].get('chunk_index', '0')}"
        context_lines.append(f"[{label}] {chunk['text']}")
    context = "\n\n".join(context_lines) if context_lines else "No context retrieved."

    system_prompt = (
        "You are a helpful assistant that answers questions using the provided context. "
        "Use only the context below. If the answer is unknown, say you do not know. "
        "Cite supporting chunks in square brackets."
    )

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Context:\n{context}\n\nQuestion:\n{question}\nAnswer with citations."},
    ]
