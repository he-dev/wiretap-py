from __future__ import annotations

import contextlib
import logging
from collections.abc import Callable
from typing import Iterator

from wiretap.util.logging.observable_handler import ObservableHandler


@contextlib.contextmanager
def subscribe(callback: Callable[[logging.LogRecord], None]) -> Iterator[None]:
    """Registers an ``ObservableHandler`` that forwards records to the ``callback`` until the context exits."""
    root = logging.getLogger()
    handler = ObservableHandler(callback)
    root.addHandler(handler)
    try:
        yield
    finally:
        root.removeHandler(handler)
        handler.close()
