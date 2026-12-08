from typing import Final


def event(value: str) -> dict:
    """Returns an event value as activity metadata."""
    return {"activity": {"event": value}}


FIRST: Final[dict] = event("first")
LAST: Final[dict] = event("last")
BEEP: Final[dict] = event("beep")
TICK: Final[dict] = event("tick")
