import logging
from copy import copy

from wiretap.util.render_message import render_message


class TextFormatter(logging.Formatter):

    def __init__(self, *args, indent: str = ".", defaults=None, **kwargs):
        super().__init__(*args, defaults=defaults, **kwargs)
        self.indent = indent
        self.defaults = defaults or {}

    def format(self, record: logging.LogRecord):
        # meta: Adds Wiretap's extra to the record so that the formatter won't crash outside activity scope.

        record = copy(record)

        # core: Populate it with defaults if any.
        activity = {
            **self.defaults.get("activity", {}),
            **(record.__dict__.get("activity") or {}),
        }
        activity.setdefault("about", None)
        activity.setdefault("event", None)
        activity.setdefault("depth", 0)
        record.__dict__["activity"] = activity
        record.__dict__["trace"] = {
            "id": None,
            "span_id": None,
            "parent_id": None,
            **self.defaults.get("trace", {}),
            **(record.__dict__.get("trace") or {}),
        }
        record.__dict__.setdefault("properties", {})

        # core: Populate it with defaults if any.
        record.__dict__["properties"] = {
            **self.defaults.get("properties", {}),
            **(record.__dict__.get("properties") or {}),
        }

        record.indent = self.indent * activity.get("depth", 0)
        is_debug = logging.getLogger(record.name).isEnabledFor(logging.DEBUG)
        is_last = activity.get("event") == "LAST"
        is_error = record.levelno >= logging.ERROR

        if (is_debug and is_last) or is_error:
            record.source = {
                "func": record.funcName,
                "file": record.filename,
                "line": record.lineno
            }
        else:
            record.__dict__.setdefault("source", {})

        # core: dict-render only _format_map messages.
        record.msg = render_message(record)
        record.args = ()
        return super().format(record)
