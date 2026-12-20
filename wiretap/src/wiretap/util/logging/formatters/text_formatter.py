import logging
from copy import copy

from wiretap.util.render_message import render_message


class TextFormatter(logging.Formatter):

    def __init__(self, *args, indent: str = ".", **kwargs):
        super().__init__(*args, **kwargs)
        self.indent = indent

    def format(self, record: logging.LogRecord):
        # meta: Keeping text rendering local so later handlers still receive the original message and arguments.
        record = copy(record)
        fields = vars(record)

        # note: Indent is used only by this text-formatter so the WiredHandler does not populate it.
        fields["indent"] = self.indent * fields["activity"]["depth"]

        record.msg = render_message(record)
        record.args = ()
        return super().format(record)
