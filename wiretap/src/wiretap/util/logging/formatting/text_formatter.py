import logging
from copy import copy

from wiretap.util.render_message import render_message


class TextFormatter(logging.Formatter):

    def __init__(self, *args, indent: str = ".", **kwargs):
        super().__init__(*args, **kwargs)
        self.indent = indent

    def format(self, record: logging.LogRecord):
        # Keep text rendering local so later handlers still receive the original message and arguments.
        record = copy(record)
        fields = vars(record)
        activity = fields["activity"]
        fields["indent"] = self.indent * activity["depth"]
        is_debug = logging.getLogger(record.name).isEnabledFor(logging.DEBUG)
        is_last = activity.get("event") == "LAST"
        is_error = record.levelno >= logging.ERROR

        if (is_debug and is_last) or is_error:
            fields["source"] = {
                "func": record.funcName,
                "file": record.filename,
                "line": record.lineno
            }
        else:
            fields.setdefault("source", {})

        record.msg = render_message(record)
        record.args = ()
        return super().format(record)
