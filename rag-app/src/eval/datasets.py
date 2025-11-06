from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List


@dataclass
class EvalExample:
    question: str
    answer: str
    context: str


def load_eval_dataset(path: str) -> List[EvalExample]:
    examples: List[EvalExample] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        examples.append(EvalExample(question=parts[0], answer=parts[1], context=parts[2]))
    return examples
