from typing import Final

from wiretap.data.extra import Extra


def branch(value: str) -> dict[str, dict[str, str]]:
    """Returns a toast value as activity metadata."""
    return {"activity": {"branch": value}}


UNSET: Final[Extra] = Extra("activity.branch", "unset")
