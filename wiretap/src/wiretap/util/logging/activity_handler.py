import logging
from collections.abc import Mapping

from wiretap.data.activity_scope import ActivityScope
from wiretap.data.activity_status import ENDED
from wiretap.data.extra import Extra
from wiretap.data.where import Where
from wiretap.data.where_record import where


class ActivityHandler(logging.Handler):
    """Adds defaults and the current activity to the record shared by subsequent handlers.

    Register this handler first on the root logger, before any output or queue handler.
    """

    def __init__(
            self,
            level: int | str = logging.NOTSET,
            *,
            defaults: Mapping[str, object] | None = None,
            with_source: bool | Mapping[str, list[str]] = False,
    ) -> None:
        super().__init__(level)
        self.defaults = Extra(defaults or {})

        # core: Compose the where-expression for including the source property.
        match with_source:
            case bool(enabled):
                self.with_source = Where(lambda _: enabled)
            case {"on_event": list(events)} if len(with_source) == 1 and all(isinstance(e, str) for e in events):
                self.with_source = where("activity.event", frozenset(events).__contains__)
            case _:
                raise ValueError("with_source expects a boolean or an on_event list of event names.")

    def emit(self, record: logging.LogRecord) -> None:
        # core: Each record needs its own dictionaries, including records outside a scope.
        defaults = Extra({
            "activity": {"about": None, "depth": 0, "event": None},
            "properties": {},
            "trace": {"id": None, "span_id": None, "parent_id": None},
        })

        fields = vars(record)

        # note: Null defaults means no overrides. Null values are valid.
        for key in defaults:
            if key in fields and fields[key] is None:
                del fields[key]

        scope = ActivityScope.get_current()

        if scope is None:
            fields.update(defaults | self.defaults | fields)
        else:
            current = {
                "activity": {"about": scope.about, "depth": scope.depth},
                "trace": scope.trace.to_dict(),
            }
            fields.update(defaults | self.defaults | current | scope.state | fields)

            activity = fields["activity"]
            if isinstance(activity, Mapping):
                timing_key = "duration_ms" if activity.get("status") == ENDED["activity"]["status"] else "elapsed_ms"
                fields["activity"] = {**activity, timing_key: scope.elapsed_ms}

        if self.with_source(record):
            fields["source"] = {
                "func": record.funcName,
                "file": record.filename,
                "line": record.lineno,
            }
        else:
            fields.setdefault("source", {})
