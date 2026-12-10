"""Composable filters for log records."""

from __future__ import annotations

import re
from collections.abc import Callable
from functools import reduce
from logging import LogRecord
from operator import or_
from typing import TypeVar

from wiretap.data.extra import Extra
from wiretap.data.where import Where
from wiretap.util.lookup_value import lookup_value

# meta: Ties the values passed to where_in() to the type its "where" callable accepts. Mainly for MyPy checks.
_Value = TypeVar("_Value")


def where_in(where: Callable[[_Value], Where], *values: _Value) -> Where:
    """Matches any of the conditions built from one or more values."""
    # Calls where once per value and combines the resulting filters with |.
    # where_in(where_about, "process", "cleanup") builds
    # where_about("process") | where_about("cleanup").
    return reduce(or_, map(where, values))


def where(key: str, predicate: Callable[[object], bool]) -> Where:
    """Applies a predicate to the value at a dotted key."""

    def matches_field(record: LogRecord) -> bool:
        try:
            value = lookup_value(vars(record), key)
        except KeyError:
            return False
        return predicate(value)

    return Where(matches_field)


def where_exists(key: str) -> Where:
    """Matches records with the given key."""
    return where(key, lambda _: True)


def where_equals(key: str, expected: object) -> Where:
    """Matches a field's exact value."""
    return where(key, lambda value: value == expected)


def where_extra(extra: Extra) -> Where:
    return where_equals(extra.key, extra.value)


def where_matches(key: str, pattern: str | re.Pattern[str]) -> Where:
    regex = re.compile(pattern)
    return where(key, lambda value: isinstance(value, str) and regex.fullmatch(value) is not None)


def where_about(about: str) -> Where:
    return where_equals("activity.about", about)


def where_event(event: str) -> Where:
    return where_equals("activity.event", event)


def where_story(story: str) -> Where:
    return where_equals("activity.story", story)


def where_branch(branch: str) -> Where:
    return where_equals("activity.branch", branch)


def where_exc(exc_type: type[BaseException] = BaseException) -> Where:
    """Matches the given exception class and its subclasses."""
    if not isinstance(exc_type, type) or not issubclass(exc_type, BaseException):
        raise TypeError("Pass an exception class derived from BaseException.")

    def exc_matches(exc_info: object) -> bool:
        if isinstance(exc_info, tuple) and len(exc_info) == 3:
            _recorded_type, exception, _traceback = exc_info
            return isinstance(exception, exc_type)
        return False

    return where("exc_info", exc_matches)


def where_logger(name: str) -> Where:
    return where_equals("name", name)


def where_min(level: int) -> Where:
    return Where(lambda record: record.levelno >= level)
