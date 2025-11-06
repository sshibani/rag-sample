from __future__ import annotations

import difflib
from typing import Iterable, List


def overlap_score(prediction: str, reference: str) -> float:
    seq = difflib.SequenceMatcher(a=prediction.lower(), b=reference.lower())
    return seq.ratio()


def mean_overlap(predictions: Iterable[str], references: Iterable[str]) -> float:
    scores: List[float] = [
        overlap_score(pred, ref) for pred, ref in zip(predictions, references)
    ]
    return sum(scores) / len(scores) if scores else 0.0
