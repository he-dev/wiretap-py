from __future__ import annotations

import contextlib
from collections.abc import Mapping
from contextvars import ContextVar
from typing import Any, ClassVar, Iterator, Optional, cast

from wiretap.data.stopwatch import Stopwatch
from wiretap.data.trace_w3c import TraceW3C
from wiretap.util.format_data import USE_FORMAT_MAP
from wiretap.util.merge_extra import merge_extra


class ActivityScope:
    """
    This class represents a single activity.
    """

    _stack: ClassVar[ContextVar[Optional["ActivityScope"]]] = ContextVar("current_activity", default=None)

    def __init__(
            self,
            about: str,
            state: tuple[Mapping[str, Any], ...],
            trace_id: str | None,
            parent: Optional["ActivityScope"] = None,
            parent_id: str | None = None,
    ):
        """
        Initializes a new ActivityScope instance.

        Args:
            about: The name of the activity.
            state: The input mappings collected when the scope begins.
            trace_id: The trace ID for the activity.
            parent: The parent activity.
            parent_id: External parent span ID, taking precedence over the local parent span ID.
        """
        self.about = about
        self.parent = parent
        self.depth: int = parent.depth + 1 if parent else 0
        resolved_trace_id = trace_id
        resolved_parent_id = parent_id
        if parent:
            if resolved_trace_id is None:
                resolved_trace_id = parent.trace.id
            if resolved_parent_id is None:
                resolved_parent_id = parent.trace.span_id
        self.trace: TraceW3C = TraceW3C.create(trace_id=resolved_trace_id, parent_id=resolved_parent_id)
        # core: Keeps outer inputs first so inner scopes can override them without a parent walk for each record.
        self.state: tuple[Mapping[str, Any], ...] = parent.state + state if parent else state
        self._stopwatch: Stopwatch = Stopwatch()

    def __call__(self, *args: Mapping[str, Any], **kwargs) -> dict[str, Any]:
        return self.extra(*args, **kwargs)

    @property
    def elapsed_ms(self) -> int:
        return self._stopwatch.elapsed.duration_ms

    def extra(self, *args: Mapping[str, Any], **kwargs) -> dict[str, Any]:
        """
        Creates extra with values from all scopes and events.
        """
        for arg in args:
            match arg:
                case {"properties": Mapping() as properties} if not properties:
                    raise ValueError(f"Positional arg \"{arg}\" is empty.")

        defaults = {
            USE_FORMAT_MAP: True,
            "activity": {
                "about": self.about,
                "depth": self.depth,
            },
            "properties": {},
            "trace": self.trace.to_dict(),
        }

        extra = merge_extra(defaults, *self.state, *args, {"properties": kwargs})

        # core: Use the "last" event to choose the timing type.
        activity = cast(Mapping[str, object], extra["activity"])
        timing_key = "duration_ms" if activity.get("event") == "last" else "elapsed_ms"
        extra["activity"] = {**activity, timing_key: self.elapsed_ms}

        return extra

    def __iter__(self) -> Iterator["ActivityScope"]:
        current: Optional["ActivityScope"] = self
        while current:
            yield current
            current = current.parent

    # core: Restore the previous activity even when activity handling raises.
    @classmethod
    @contextlib.contextmanager
    def push(
            cls: type[ActivityScope],
            about: str,
            state: tuple[Mapping[str, Any], ...],
            trace_id: str | None = None,
            parent_id: str | None = None,
    ) -> Iterator["ActivityScope"]:
        """
        Creates and pushes a child of the current activity onto the stack.
        """

        activity = cls(
            about=about,
            state=state,
            trace_id=trace_id,
            parent=cls.get_current(),
            parent_id=parent_id,
        )
        token = cls._stack.set(activity)
        try:
            yield activity
        finally:
            cls._stack.reset(token)

    # note: There is no builtin @classproperty! :-\
    @classmethod
    def get_current(cls) -> Optional["ActivityScope"]:
        return cls._stack.get()
