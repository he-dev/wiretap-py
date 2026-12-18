from __future__ import annotations

import contextlib
from collections.abc import Mapping
from typing import Any, Iterator

from wiretap.data.activity_scope import ActivityScope
from wiretap.data.extra import Extra


@contextlib.contextmanager
def begin_scope(
        about: str,
        *args: Mapping[str, Any],
        trace_id: str | None = None,
        parent_id: str | None = None,
        **kwargs,
) -> Iterator[ActivityScope]:
    """
    Begins a new activity.
    """
    state = Extra()
    for arg in args:
        state |= arg
    if kwargs:
        state |= Extra(properties=kwargs)
    with ActivityScope.push(
            about=about,
            state=state,
            trace_id=trace_id,
            parent_id=parent_id,
    ) as activity_scope:
        yield activity_scope
