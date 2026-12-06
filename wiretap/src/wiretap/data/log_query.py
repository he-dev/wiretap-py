import logging
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass

from wiretap.data.activity_event import ActivityEvent
from wiretap.util.lookup_value import lookup_value


_ExtraPredicate = tuple[str, Callable[[object], bool]]


@dataclass(frozen=True, eq=False)
class LogQuery:
    _records: tuple[logging.LogRecord, ...]

    def __init__(self, records: Iterable[logging.LogRecord]) -> None:
        object.__setattr__(self, "_records", tuple(records))

    def where(self, predicate: Callable[[logging.LogRecord], bool]) -> "LogQuery":
        return LogQuery(record for record in self if predicate(record))

    def where_logger(self, names: str | tuple[str, ...]) -> "LogQuery":
        logger_names = (names,) if isinstance(names, str) else names
        return self.where(lambda record: record.name in logger_names)

    def where_min(self, level: int) -> "LogQuery":
        pass

    def where_event(self, *events: ActivityEvent) -> "LogQuery":
        event_names = tuple(item.name for item in events)
        return self.where_extra(("activity.event", lambda value: value in event_names))

    def where_about(self, *about: str) -> "LogQuery":
        return self.where_extra(("activity.about", lambda value: value in about))

    def where_story(self, *stories: str) -> "LogQuery":
        return self.where_extra(("activity.story", lambda value: value in stories))

    def where_toast(self, *toasts: str) -> "LogQuery":
        return self.where_extra(("activity.toast", lambda value: value in toasts))

    def where_exception(self, exception_type: type[BaseException] | None = None) -> "LogQuery":
        pass

    def where_extra(self, *predicates: str | _ExtraPredicate) -> "LogQuery":
        predicates = tuple[_ExtraPredicate, ...](
            (predicate, lambda _: True) if isinstance(predicate, str) else predicate
            for predicate in predicates
        )

        matching_records = []
        for record in self:
            fields = vars(record)
            for key, predicate in predicates:
                try:
                    value = lookup_value(fields, key)
                except KeyError:
                    break
                # core: All predicates must match, so if any one fails, break.
                if not predicate(value):
                    break
            # core: All predicates match, so append the record.
            else:
                matching_records.append(record)

        return LogQuery(matching_records)

    def single(self) -> logging.LogRecord:
        count = len(self._records)
        if count != 1:
            raise ValueError(f"Expected exactly one log record, found {count}.")
        return self._records[0]

    def __iter__(self) -> Iterator[logging.LogRecord]:
        return iter(self._records)
