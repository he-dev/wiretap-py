from collections import deque
from collections.abc import Callable, Iterator
from logging import LogRecord

from wiretap.data.capacity import Capacity
from wiretap.data.where import Where


class RecordBuffer:
    """
    Stores matching records in arrival order, dropping the oldest when their number exceeds capacity.
    By default, the buffer is unfiltered and unlimited.
    """

    def __init__(
        self,
        where: Where | Callable[[LogRecord], bool] | None = None,
        *,
        capacity: Capacity = Capacity(),
    ) -> None:
        self._where = where
        self._records: deque[LogRecord] = deque(maxlen=capacity.value)

    def __iter__(self) -> Iterator[LogRecord]:
        return iter(self._records)

    def __len__(self) -> int:
        return len(self._records)

    def __call__(self, record: LogRecord) -> None:
        if self._where is None or self._where(record):
            self._records.append(record)

    def __and__(self, where: Where) -> Where:
        """Matches records held by the buffer that pass the filter."""
        return Where(lambda record: record in self._records and where(record))
