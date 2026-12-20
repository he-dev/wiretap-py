from typing import Final

from wiretap.data.extra import Extra


USE_FORMAT_MAP: Final = "_format_map"
"""
Log record key that enables brace/dict interpolation against the record's fields inside message templates like: ``"Hello, {name}!"``
"""


WIRED: Final = Extra({USE_FORMAT_MAP: True})
"""
Enables brace-style interpolation of log record fields in message templates.

Enables interpolation for a single call on a standard logger. Other positional
``Extra`` arguments supply fields without enabling interpolation.
``WiredLogger`` enables interpolation automatically.

Requires ``WiredHandler`` to be registered before any handler that formats
or queues the record.

Example:
    with begin_scope("download", customer_id=42):
        logger.info("Customer {properties[customer_id]}", WIRED)
"""


class Missing:
    def __init__(self, path):
        self.path = path

    def __getitem__(self, key):
        return Missing(f"{self.path}[{key}]")

    def __format__(self, spec):
        suffix = f":{spec}" if spec else ""
        return f"{{{self.path}{suffix}}}"


class FormatData(dict):
    def __missing__(self, key):
        return Missing(key)

    def __getitem__(self, key):
        value = super().__getitem__(key)
        if isinstance(value, dict):
            return FormatData(value)
        return value
