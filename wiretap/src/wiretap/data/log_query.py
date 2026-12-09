import logging
import re
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import TypeAlias

from wiretap.data.extra import Extra
from wiretap.util.lookup_value import lookup_value

ExtraKey: TypeAlias = str
ExtraMatch: TypeAlias = Callable[[object], bool]
ExtraPredicate: TypeAlias = tuple[ExtraKey, ExtraMatch]


def exists(key: str) -> ExtraPredicate:
    return key, lambda _: True


def equals(key: str, expected: object) -> ExtraPredicate:
    return key, lambda value: value == expected


def one_of(key: str, *expected: object) -> ExtraPredicate:
    return key, lambda value: value in expected


def when(key: str, predicate: Callable[[object], bool]) -> ExtraPredicate:
    return key, predicate


def matches(key: str, pattern: str | re.Pattern[str]) -> ExtraPredicate:
    """Matches string values against the entire regular expression."""
    regex = re.compile(pattern)
    return key, lambda value: isinstance(value, str) and regex.fullmatch(value) is not None


def exact_of(*extras: Extra) -> ExtraPredicate:
    """Matches any of the extras with the same key."""
    if not extras:
        raise ValueError("exact_of() requires at least one extra.")

    if len({extra.key for extra in extras}) > 1:
        raise ValueError("All extras passed to exact_of() must have the same key.")

    return one_of(extras[0].key, *(extra.value for extra in extras))


@dataclass(frozen=True, eq=False)
class LogQuery:
    _records: tuple[logging.LogRecord, ...]

    def __init__(self, records: Iterable[logging.LogRecord]) -> None:
        object.__setattr__(self, "_records", tuple(records))

    def where_record(self, predicate: Callable[[logging.LogRecord], bool]) -> "LogQuery":
        """Match records for which the callback returns true."""
        return LogQuery(record for record in self if predicate(record))

    def where_logger(self, names: str | tuple[str, ...]) -> "LogQuery":
        logger_names = (names,) if isinstance(names, str) else names
        return self.where(one_of("name", *logger_names))

    def where_min(self, level: int) -> "LogQuery":
        """Matches records at or above the given logging level."""
        return self.where_record(lambda record: record.levelno >= level)

    def where(self, *predicates: ExtraPredicate) -> "LogQuery":
        """
        Matches records for which every field predicate passes.
        Use with exists, equals, one_of, when, matches, or exact_of.
        """
        matching_records = []
        for record in self:
            record_flat = vars(record)
            for key, predicate in predicates:
                try:
                    value = lookup_value(record_flat, key)
                except KeyError:
                    # core: Missing keys mean that predicate is False.
                    break
                # core: All predicates must match, so if any one fails, break.
                if not predicate(value):
                    break
            # core: All predicates match, so append the record.
            else:
                matching_records.append(record)

        return LogQuery(matching_records)

    def where_exception(self, exception_type: type[BaseException] | None = None) -> "LogQuery":
        """Matches records carrying an exception of the given type, or any type by default."""
        expected_type = BaseException if exception_type is None else exception_type
        return self.where_record(lambda record: isinstance(record.exc_info[1], expected_type) if record.exc_info else False)

    def single(self) -> logging.LogRecord:
        count = len(self._records)
        if count != 1:
            raise ValueError(f"Expected exactly one log record, found {count}.")
        return self._records[0]

    def __iter__(self) -> Iterator[logging.LogRecord]:
        return iter(self._records)
