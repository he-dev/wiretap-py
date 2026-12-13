from typing import Final

from wiretap.data.extra import Extra


def event(value: str) -> Extra:
    """Creates ``activity.event`` ``Extra``."""
    return Extra("activity.event", value)


FIRST: Final[Extra] = event("first")
LAST: Final[Extra] = event("last")
BEEP: Final[Extra] = event("beep")
TICK: Final[Extra] = event("tick")
