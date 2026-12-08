import logging
import re
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import TypeAlias

from wiretap.util.lookup_value import lookup_value


ActivityPredicate: TypeAlias = object | Mapping[str, object]
ExtraPredicate: TypeAlias = tuple[str, Callable[[object], bool]]


def exists(key: str) -> ExtraPredicate:
    return key, lambda _: True


def equals(key: str, expected: object) -> ExtraPredicate:
    return key, lambda value: value == expected


def one_of(key: str, *expected: object) -> ExtraPredicate:
    return key, lambda value: value in expected


def when(key: str, predicate: Callable[[object], bool]) -> ExtraPredicate:
    return key, predicate


def matches(key: str, pattern: str | re.Pattern[str]) -> ExtraPredicate:
    """Match string values against the entire regular expression."""
    regex = re.compile(pattern)
    return key, lambda value: isinstance(value, str) and regex.fullmatch(value) is not None


def _selector_values(key: str, selectors: tuple[ActivityPredicate, ...]) -> Iterator[object]:
    for selector in selectors:
        match selector:
            case Mapping():
                yield lookup_value(selector, key)
            case _:
                yield selector


@dataclass(frozen=True, eq=False)
class LogQuery:
    _records: tuple[logging.LogRecord, ...]

    def __init__(self, records: Iterable[logging.LogRecord]) -> None:
        object.__setattr__(self, "_records", tuple(records))

    def where(self, predicate: Callable[[logging.LogRecord], bool]) -> "LogQuery":
        return LogQuery(record for record in self if predicate(record))

    def where_logger(self, names: str | tuple[str, ...]) -> "LogQuery":
        logger_names = (names,) if isinstance(names, str) else names
        return self.where_extra(one_of("name", *logger_names))

    def where_min(self, level: int) -> "LogQuery":
        pass

    def where_event(self, *events: ActivityPredicate) -> "LogQuery":
        """Matches any of the given event values, taking values from metadata mappings when supplied."""
        key = "activity.event"
        return self.where_extra(one_of(key, *_selector_values(key, events)))

    def where_about(self, *about: str) -> "LogQuery":
        return self.where_extra(one_of("activity.about", *about))

    def where_story(self, *stories: ActivityPredicate) -> "LogQuery":
        """Matches any of the given story values, taking values from metadata mappings when supplied."""
        key = "activity.story"
        return self.where_extra(one_of(key, *_selector_values(key, stories)))

    def where_branch(self, *branches: ActivityPredicate) -> "LogQuery":
        """Matches any of the given branch values, taking values from metadata mappings when supplied."""
        key = "activity.branch"
        return self.where_extra(one_of(key, *_selector_values(key, branches)))

    def where_exception(self, exception_type: type[BaseException] | None = None) -> "LogQuery":
        pass

    def where_extra(self, *predicates: ExtraPredicate) -> "LogQuery":
        """Matches records for which every extra predicate passes."""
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
