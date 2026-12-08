from __future__ import annotations

import contextlib
import logging
import logging.config
from collections.abc import Callable, Mapping
from typing import Any, Iterator

from wiretap.core.activity_scope import ActivityScope
from wiretap.util.fork_logging import ForkLogging
from wiretap.util.merge_properties import merge_properties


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

    with ActivityScope.push(
            about=about,
            state=merge_properties(*args, **kwargs),
            trace_id=trace_id,
            parent_id=parent_id,
    ) as activity_scope:
        yield activity_scope


def fork(logger: logging.Logger, callback: Callable[[logging.LogRecord], None]) -> contextlib.AbstractContextManager[None]:
    """Subscribe to records reaching the fork handler on this logger's propagation path."""

    # core: Find the first reachable ForkLogging handler on this logger's propagation path.
    current: logging.Logger | None = logger
    while current is not None:
        for handler in current.handlers:
            if isinstance(handler, ForkLogging):
                return handler.into(callback)
        current = current.parent if current.propagate else None

    raise RuntimeError(f"No ForkLogging handler is reachable from logger {logger.name!r}.")
