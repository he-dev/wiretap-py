from __future__ import annotations

import contextlib
import logging
import logging.config
from collections.abc import Callable, Mapping
from typing import Any, Iterator

from wiretap.data.activity_scope import ActivityScope
from wiretap.util.logging.observable_handler import ObservableHandler


def configure(config: dict):
    """
    Configures standard Python logging.
    """
    logging.config.dictConfig(config)


@contextlib.contextmanager
def begin_scope(
        about: str,
        *args: Mapping[str, Any],
        trace_id: str | None = None,
        parent_id: str | None = None,
        **kwargs,
) -> Iterator[ActivityScope]:
    """
    Begins a new activity.
    """
    for arg in args:
        match arg:
            case {"properties": Mapping() as properties} if not properties:
                raise ValueError(f"Positional arg \"{arg}\" is empty.")

    state = (*args, {"properties": kwargs}) if kwargs else args
    with ActivityScope.push(
            about=about,
            state=state,
            trace_id=trace_id,
            parent_id=parent_id,
    ) as activity_scope:
        yield activity_scope


@contextlib.contextmanager
def subscribe(callback: Callable[[logging.LogRecord], None]) -> Iterator[None]:
    """Forwards records reaching the root logger from any task or thread until the scope exits."""
    root = logging.getLogger()
    handler = ObservableHandler(callback)
    root.addHandler(handler)
    try:
        yield
    finally:
        root.removeHandler(handler)
        handler.close()
