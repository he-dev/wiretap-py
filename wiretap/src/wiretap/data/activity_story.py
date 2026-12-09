from typing import Final

from wiretap.data.extra import Extra


def story(value: str) -> dict:
    """Returns a story value as activity metadata."""
    return {"activity": {"story": value}}


BASELINE: Final[Extra] = Extra("activity.story", "baseline")
INTERNAL: Final[Extra] = Extra("activity.story", "internal")
METADATA: Final[Extra] = Extra("activity.story", "metadata")
STRANGER: Final[Extra] = Extra("activity.story", "stranger")
