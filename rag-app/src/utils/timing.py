from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Iterator, Optional

from .logging import get_logger


@contextmanager
def time_block(label: str, *, logger_name: Optional[str] = None) -> Iterator[None]:
    logger = get_logger(logger_name or "rag")
    start = time.perf_counter()
    try:
        yield
    finally:
        duration = time.perf_counter() - start
        logger.info("%s completed in %.2fs", label, duration)
