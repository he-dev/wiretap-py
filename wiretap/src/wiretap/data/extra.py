from collections.abc import Iterator, Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Extra(Mapping[str, object]):
    """Implements Mapping so logging can read the nested fields directly from `extra=`.

    >>> import logging
    >>> last = Extra("activity.event", "last")
    >>> dict(last)
    {'activity': {'event': 'last'}}
    >>> logging.getLogger(__name__).info("Done", extra=last)
    """

    key: str
    value: object

    def __getitem__(self, key: str) -> object:
        outer_key, *inner_keys = self.key.split(".")
        if key != outer_key:
            raise KeyError(key)

        value = self.value
        for inner_key in reversed(inner_keys):
            value = {inner_key: value}
        return value

    def __iter__(self) -> Iterator[str]:
        yield self.key.partition(".")[0]

    # core: Always returns 1 because there is always a single key.
    def __len__(self) -> int:
        return 1
