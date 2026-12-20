from typing import Final

from wiretap.data.activity_status import ENDED
from wiretap.data.extra import Extra


def event(value: str) -> Extra:
    """Creates an extra field for ``activity.event``."""
    return Extra.from_path("activity.event", value)


INIT: Final = event("init")
TICK: Final = event("tick")
VETO: Final = event("veto") | ENDED
HALT: Final = event("halt") | ENDED
FAIL: Final = event("fail") | ENDED
OKAY: Final = event("okay") | ENDED
