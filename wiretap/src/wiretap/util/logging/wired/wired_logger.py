import logging
from collections.abc import Mapping

from wiretap.util.format_data import WIRED


class WiredLogger(logging.LoggerAdapter):
    """Enables brace-style interpolation for every logging call through this adapter."""

    def process(self, msg, kwargs):
        kwargs["extra"] = WIRED | (self.extra or {}) | (kwargs.get("extra") or {})
        return msg, kwargs


def wire_logger(name: str | None = None, extra: Mapping[str, object] | None = None) -> WiredLogger:
    """Returns a wired adapter with optional default fields for the named or root logger."""
    return WiredLogger(logging.getLogger(name), {} if extra is None else extra)
