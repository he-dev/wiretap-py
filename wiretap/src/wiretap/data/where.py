from __future__ import annotations

from collections.abc import Callable, Iterable
from logging import LogRecord


class Where:
    """A callable record filter that can be composed with & or |."""

    def __init__(self, predicate: Callable[[LogRecord], bool]) -> None:
        self._predicate = predicate

    def __call__(self, record: LogRecord) -> bool:
        return self._predicate(record)

    def apply(self, records: Iterable[LogRecord]) -> list[LogRecord]:
        """Returns the records that match this where."""
        return list(filter(self, records))

    def __and__(self, other: Where) -> Where:
        return Where(lambda record: self(record) and other(record))

    def __or__(self, other: Where) -> Where:
        return Where(lambda record: self(record) or other(record))
