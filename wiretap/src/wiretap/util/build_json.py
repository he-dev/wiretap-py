import logging
import sys
import traceback
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from logging import LogRecord
from typing import Any

from wiretap.util.render_message import render_message

# util: Type alias for convenience.
Entry = dict[str, Any]


# meta: Using ABC because we're creating objects dynamically.
class BuildJSON(ABC):
    """Allows modifying the structure of the JSON entry."""

    root_keys: tuple[str, ...] = ()

    @abstractmethod
    def __call__(self, record: LogRecord, entry: Entry) -> Entry: ...


class AddTimestamp(BuildJSON):
    root_keys = ("timestamp",)

    def __init__(self, tz: str = "utc"):
        super().__init__()
        match tz.casefold().strip():
            case "utc":
                self.tz = datetime.now(timezone.utc).tzinfo  # timezone.utc
            case "local" | "lt":
                self.tz = datetime.now(timezone.utc).astimezone().tzinfo
            case _:
                raise ValueError(f"Invalid timezone: {tz}. Only [utc|local] are supported.")

    def __call__(self, record: logging.LogRecord, entry: Entry) -> Entry:
        return entry | {
            "timestamp": datetime.fromtimestamp(record.created, tz=self.tz)
        }


class AddMessage(BuildJSON):
    root_keys = ("message", "logger", "level")

    def __call__(self, record: logging.LogRecord, entry: Entry) -> Entry:
        return entry | {
            "message": render_message(record),
            "logger": record.name,
            "level": record.levelname.lower(),
        }


class AddActivity(BuildJSON):
    root_keys = ("activity",)

    def __call__(self, record: logging.LogRecord, entry: Entry) -> Entry:
        return entry | {"activity": vars(record)["activity"]}


class AddSource(BuildJSON):
    root_keys = ("source",)

    def __call__(self, record: LogRecord, entry: Entry) -> Entry:
        return entry | {"source": vars(record)["source"]}


class AddProperties(BuildJSON):
    def __init__(self, key: str | None = "properties"):
        self.key = key
        self.root_keys = (key,) if key is not None else ("properties",)

    def __call__(self, record: logging.LogRecord, entry: Entry) -> Entry:
        properties = vars(record)["properties"]
        if self.key is not None:
            return entry | {self.key: properties}

        # core: Promote properties to root if they do not conflict with reserved root keys.
        # core: Properties values that conflict with reserved root keys stay in properties as fallback.
        root_keys = set(entry) | {self.key}
        entry["properties"] = {}
        for key, value in properties.items():
            if key in root_keys:
                entry["properties"][key] = value
            else:
                entry[key] = value

        if entry["properties"]:
            entry["properties"]["beep_code"] = "rooted-properties-must-be-unique"

        return entry


class AddTrace(BuildJSON):
    root_keys = ("trace",)

    def __call__(self, record: logging.LogRecord, entry: Entry) -> Entry:
        # The JSON schema omits trace when the record has only the default null IDs.
        trace = vars(record)["trace"]
        return entry | {"trace": trace if any(value is not None for value in trace.values()) else None}


class AddException(BuildJSON):
    root_keys = ("exception",)

    def __call__(self, record: logging.LogRecord, entry: Entry) -> Entry:
        if record.exc_info and all(record.exc_info):
            exc_cls, exc, exc_tb = record.exc_info
            # note: format_exception returns a list of lines. Join it a single sing or otherwise an array will be logged.
            return entry | {"exception": {
                "message": str(exc),
                "type": exc_cls.__name__,  # type: ignore
                "stack_trace": "".join(traceback.format_exception(exc_cls, exc, exc_tb))
            }}

        return entry


# note: Experimental
class RemoveNoneOrEmpty(BuildJSON):
    """Removes root-level None values and empty strings/containers, leaving nested values untouched."""

    def __call__(self, record: logging.LogRecord, entry: Entry) -> Entry:
        filtered: Entry = {}
        for key, value in entry.items():
            if value is None:
                continue
            # core: Empty containers are omitted, but numeric zero and False are meaningful values.
            if isinstance(value, (str, bytes, dict, list, tuple, set, frozenset)) and len(value) == 0:
                continue
            filtered[key] = value
        return filtered
