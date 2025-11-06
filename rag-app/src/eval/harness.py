from __future__ import annotations

from typing import Iterable, List

from eval.datasets import EvalExample
from eval.metrics import mean_overlap
from pipeline.query_pipeline import run_query_pipeline
from utils.logging import get_logger

LOGGER = get_logger("eval")


def evaluate_dataset(examples: Iterable[EvalExample]) -> float:
    predictions: List[str] = []
    references: List[str] = []
    for example in examples:
        LOGGER.info("Evaluating question: %s", example.question)
        result = run_query_pipeline(example.question)
        predictions.append(result["answer"])
        references.append(example.answer)
    score = mean_overlap(predictions, references)
    LOGGER.info("Mean overlap score: %.3f", score)
    return score
