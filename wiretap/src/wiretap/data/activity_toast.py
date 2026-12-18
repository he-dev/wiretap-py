from typing import Final

from wiretap.data.extra import Extra


def toast(value: str) -> Extra:
    """Creates ``activity.toast`` ``Extra``."""
    return Extra.from_path("activity.toast", value)


NEXT: Final[Extra] = toast("next")
VETO: Final[Extra] = toast("veto")
OKAY: Final[Extra] = toast("okay")
INFO: Final[Extra] = toast("info")
FAIL: Final[Extra] = toast("fail")
