"""Context-local forks for standard Python logging."""

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass
class _Subscription:
    callback: Callable[[logging.LogRecord], None] | None


class ObservableHandler(logging.Handler):
    """Deliver records to callbacks registered in the current context.

    Attach this handler to a logger, then use ``subscribe`` to open a fork.
    Callbacks run synchronously, innermost first. Treat the record as
    read-only and keep callback logging off this handler's route.
    Logging from a context that inherited a closed fork raises ``RuntimeError``.
    """

    def __init__(self, level: int | str = logging.NOTSET) -> None:
        super().__init__(level)
        # meta: Using tuple to guarantee immutability. This way, we can't accidentally modify the subscriptions for child scopes.
        self._subscriptions: ContextVar[tuple[_Subscription, ...]] = ContextVar("fork_logging_subscriptions", default=())

    @contextmanager
    def subscribe(self, callback: Callable[[logging.LogRecord], None]) -> Iterator[None]:
        """Delivers records to ``callback`` until the scope exits."""
        subscription = _Subscription(callback)
        token = self._subscriptions.set((subscription, *self._subscriptions.get()))
        try:
            yield
        finally:
            # core: Unregister this fork and restore the previous subscriptions.
            subscription.callback = None
            self._subscriptions.reset(token)

    def emit(self, record: logging.LogRecord) -> None:
        for subscription in self._subscriptions.get():
            callback = subscription.callback
            if callback is None:
                raise RuntimeError(f"The fork scope has ended, but something is still logging from {record.pathname}:{record.lineno}")
            try:
                callback(record)
            except Exception:
                self.handleError(record)
