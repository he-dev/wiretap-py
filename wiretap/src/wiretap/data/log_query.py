import logging
import re
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import TypeAlias, cast

from wiretap.data.extra import Extra
from wiretap.util.lookup_value import lookup_value

ExtraKey: TypeAlias = str
ExtraMatch: TypeAlias = Callable[[object], bool]
ExtraPredicate: TypeAlias = tuple[ExtraKey, ExtraMatch]
ExcTypes: TypeAlias = type[BaseException] | tuple[type[BaseException], ...]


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


def exc_predicate(exc_types: ExcTypes) -> ExtraPredicate:
    """Matches the exception instance in a log record's exc_info."""
    return when(
        "exc_info",
        lambda exc_info: isinstance(exc_info, tuple) and len(exc_info) == 3 and isinstance(exc_info[1], exc_types),
    )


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

    def where(self, *predicates: ExtraPredicate | Extra | tuple[Extra, ...] | ExcTypes) -> "LogQuery":
        """
        Matches records for which every field predicate passes.
        An extra matches its value exactly. A tuple of extras matches any of its values for the same key.
        An exception class or tuple of classes matches recorded exceptions, including subclasses.
        """
        conditions: list[ExtraPredicate] = []

        # core: Turn extra predicates into conditions.
        for condition in predicates:
            match condition:
                case (str(key), predicate) if callable(predicate):
                    conditions.append((key, cast(ExtraMatch, predicate)))
                case Extra(key=key, value=expected):
                    conditions.append(equals(key, expected))
                case (Extra() as first, *rest) if all(isinstance(extra, Extra) for extra in rest):
                    extras = (first, *rest)
                    if len({extra.key for extra in extras}) > 1:
                        raise ValueError("All extras in an OR group must have the same key.")
                    conditions.append(one_of(first.key, *(extra.value for extra in extras)))
                case type() as exc_type if issubclass(exc_type, BaseException):
                    conditions.append(exc_predicate(exc_type))
                case (type(), *_) as exc_types if all(
                    isinstance(exc_type, type) and issubclass(exc_type, BaseException)
                    for exc_type in exc_types
                ):
                    conditions.append(exc_predicate(cast(ExcTypes, exc_types)))
                case ():
                    # core: Ignore empty predicates.
                    pass
                case _:
                    raise TypeError(f"Unsupported predicate: {type(condition)}.")

        matching_records = []
        for record in self:
            record_flat = vars(record)
            for key, predicate in conditions:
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

    def single(self) -> logging.LogRecord:
        count = len(self._records)
        if count != 1:
            raise ValueError(f"Expected exactly one log record, found {count}.")
        return self._records[0]

    def __iter__(self) -> Iterator[logging.LogRecord]:
        return iter(self._records)
