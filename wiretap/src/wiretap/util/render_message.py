import logging

from wiretap.util.format_data import USE_FORMAT_MAP, FormatData


def render_message(record: logging.LogRecord) -> str | None:
    message = record.getMessage()
    if not record.__dict__.get(USE_FORMAT_MAP, False):
        return message

    if record.msg is None:
        return None

    return message.format_map(FormatData(record.__dict__))
