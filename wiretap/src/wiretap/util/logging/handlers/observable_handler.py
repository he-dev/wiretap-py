import logging
from collections.abc import Callable


class ObservableHandler(logging.Handler):
    """Forwards every record reaching this handler to one subscriber."""

    def __init__(self, callback: Callable[[logging.LogRecord], None]) -> None:
        super().__init__()
        self._callback = callback

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._callback(record)
        except Exception:
            self.handleError(record)
