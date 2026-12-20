from __future__ import annotations

import contextlib
import logging
from collections.abc import Callable
from typing import Iterator, TypeVar

from wiretap.util.logging.handlers import ObservableHandler

_Callback = TypeVar("_Callback", bound=Callable[[logging.LogRecord], None])


@contextlib.contextmanager
def subscribe(callback: _Callback) -> Iterator[_Callback]:
    """Yields the original callback and forwards root logger records to it until the context exits."""
    root = logging.getLogger()
    handler = ObservableHandler(callback)
    root.addHandler(handler)
    try:
        yield callback
    finally:
        root.removeHandler(handler)
        handler.close()
