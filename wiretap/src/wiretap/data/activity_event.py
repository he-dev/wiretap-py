from typing import Final

from wiretap.data.extra import Extra


def event(value: str) -> dict:
    """Returns an event value as activity metadata."""
    return {"activity": {"event": value}}


FIRST: Final[Extra] = Extra("activity.event", "first")
LAST: Final[Extra] = Extra("activity.event", "last")
BEEP: Final[Extra] = Extra("activity.event", "beep")
TICK: Final[Extra] = Extra("activity.event", "tick")
