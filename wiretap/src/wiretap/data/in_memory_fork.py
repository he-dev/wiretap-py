from collections.abc import Callable
from logging import LogRecord

from wiretap.data.where import Where


class InMemoryFork:
    """Collects log records that pass an optional filter."""

    def __init__(self, where: Where | Callable[[LogRecord], bool] | None = None) -> None:
        self._where = where
        self.records: list[LogRecord] = []

    def __call__(self, record: LogRecord) -> None:
        if self._where is None or self._where(record):
            self.records.append(record)

    def __and__(self, where: Where) -> Where:
        """Matches records held by the recorder that pass the filter."""
        return Where(lambda record: record in self.records and where(record))
