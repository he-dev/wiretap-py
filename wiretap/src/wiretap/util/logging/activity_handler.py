import logging
from collections.abc import Mapping

from wiretap.data.activity_event import LAST
from wiretap.data.activity_scope import ActivityScope
from wiretap.util.merge_extra import merge_extra


class ActivityHandler(logging.Handler):
    """Adds defaults and the current activity to the record shared by subsequent handlers.

    Register this handler first on the root logger, before any output or queue handler.
    """

    def __init__(self, level: int | str = logging.NOTSET, *, defaults: Mapping[str, object] | None = None) -> None:
        super().__init__(level)
        self.defaults = defaults or {}

    def emit(self, record: logging.LogRecord) -> None:
        # Each record needs its own dictionaries, including records outside a scope.
        defaults = {
            "activity": {"about": None, "depth": 0, "event": None},
            "properties": {},
            "trace": {"id": None, "span_id": None, "parent_id": None},
        }

        fields = vars(record)
        # A null container means no overrides. Null values inside a container are valid.
        for key in defaults:
            if key in fields and fields[key] is None:
                del fields[key]

        # Python has already added extra to the record. Merge it last so explicit
        # event properties take precedence over inherited scope properties.
        # https://docs.python.org/3/library/logging.html#logging.Logger.debug
        scope = ActivityScope.get_current()
        if scope is None:
            fields.update(merge_extra(defaults, self.defaults, fields))
            return

        current = {
            "activity": {"about": scope.about, "depth": scope.depth},
            "trace": scope.trace.to_dict(),
        }
        fields.update(merge_extra(defaults, self.defaults, current, *scope.state, fields))

        # The event determines which measurement to publish. The scope owns the clock.
        activity = fields["activity"]
        if isinstance(activity, Mapping):
            timing_key = "duration_ms" if activity.get("event") == LAST.value else "elapsed_ms"
            fields["activity"] = {**activity, timing_key: scope.elapsed_ms}
