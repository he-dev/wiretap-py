from logging import LogRecord

from wiretap.data.activity_about import about
from wiretap.data.activity_status import ENDED
from wiretap.data.intel import Intel
from wiretap.data.where_record import where_extra, where_logger


class ActivityIntel(Intel):
    """Groups durations by event for ended records matching the logger and activity names."""

    def __init__(self, logger_name: str, activity_name: str) -> None:
        super().__init__()
        self._where = where_logger(logger_name) & where_extra(about(activity_name) | ENDED)

    def __call__(self, record: LogRecord) -> None:
        if not self._where(record):
            return

        activity = vars(record)["activity"]

        # note: WiredHandler guarantees that the event key exists, even when its value is None.
        event = activity["event"]
        if event is None:
            raise ValueError("An ended activity requires an event for classification.")

        duration_ms = activity["duration_ms"]
        self.count_item(event, duration_ms)
