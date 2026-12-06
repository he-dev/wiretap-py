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
        fields = vars(record)  # util: Shortens "record.__dict__".

        # core: Apply built-in defaults, configured defaults, then the record's values.
        fields["activity"] = {
            "about": None,
            "event": None,
            "depth": 0,
            **self.defaults.get("activity", {}),
            **(fields.get("activity") or {}),
        }
        fields["trace"] = {
            "id": None,
            "span_id": None,
            "parent_id": None,
            **self.defaults.get("trace", {}),
            **(fields.get("trace") or {}),
        }
        fields["properties"] = {
            **self.defaults.get("properties", {}),
            **(fields.get("properties") or {}),
        }

        activity = fields["activity"]
        fields["indent"] = self.indent * activity["depth"]
        is_debug = logging.getLogger(record.name).isEnabledFor(logging.DEBUG)
        is_last = activity["event"] == "LAST"
        is_error = record.levelno >= logging.ERROR

        if (is_debug and is_last) or is_error:
            fields["source"] = {
                "func": record.funcName,
                "file": record.filename,
                "line": record.lineno
            }
        else:
            fields["source"] = fields.get("source", {})

        record.msg = render_message(record)
        record.args = ()
        return super().format(record)
