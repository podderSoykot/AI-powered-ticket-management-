"""Wall-clock timing helpers for performance logging (async-safe)."""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from typing import Any

log = logging.getLogger("app.perf")


@contextmanager
def timed_section(label: str, **extra: Any) -> Iterator[None]:
    t0 = time.perf_counter()
    try:
        yield
    finally:
        _emit(label, t0, extra)


@asynccontextmanager
async def async_timed_section(label: str, **extra: Any) -> AsyncIterator[None]:
    t0 = time.perf_counter()
    try:
        yield
    finally:
        _emit(label, t0, extra)


def _emit(label: str, t0: float, extra: dict[str, Any]) -> None:
    elapsed_ms = (time.perf_counter() - t0) * 1000
    if extra:
        parts = " ".join(f"{k}={_fmt(v)}" for k, v in extra.items())
        log.info("perf label=%s elapsed_ms=%.2f %s", label, elapsed_ms, parts)
    else:
        log.info("perf label=%s elapsed_ms=%.2f", label, elapsed_ms)


def _fmt(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:.2f}"
    return str(v)
