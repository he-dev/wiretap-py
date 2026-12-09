from collections.abc import Iterator, Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Extra(Mapping[str, object]):
    """Implements Mapping so logging can read the nested fields directly from `extra=`.

    >>> import logging
    >>> last = Extra("activity.event", "last")
    >>> logging.getLogger(__name__).info("Done", extra=last)
    """

    key: str
    value: object

    def to_extra(self) -> dict[str, object]:
        """Render the dotted key as a nested dict for logging.

        >>> Extra("activity.event", "last").to_extra()
        {'activity': {'event': 'last'}}
        """
        *outer_keys, final_key = self.key.split(".")
        extra: dict[str, object] = {final_key: self.value}
        for outer_key in reversed(outer_keys):
            extra = {outer_key: extra}
        return extra

    def __getitem__(self, key: str) -> object:
        return self.to_extra()[key]

    def __iter__(self) -> Iterator[str]:
        yield self.key.partition(".")[0]

    def __len__(self) -> int:
        return 1
