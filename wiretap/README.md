# wiretap-py

Wiretap adds activity, trace and property fields to standard Python log records.

## Configuration

Register `wired` first on the root logger, before any output or queue handler.
Leave its level at `NOTSET` so it receives every record that reaches the root.
Handlers on child loggers run before root handlers. Records from branches with
propagation disabled never reach the root.

```python
import logging

from wiretap import BASELINE, FIRST, LAST, begin_scope, configure, subscribe

configure({
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "wired": {
            "class": "wiretap.util.logging.ActivityHandler",
            "defaults": {"activity": {"story": "stranger"}},
        },
        "console": {"class": "logging.StreamHandler"},
    },
    "root": {"handlers": ["wired", "console"], "level": "INFO"},
})

logger = logging.getLogger(__name__)
records = []

with subscribe(records.append):
    with begin_scope("import", BASELINE, workflow_id=42):
        logger.info("Starting", extra=FIRST)
        logger.info("Processing %s rows", 12)
        logger.info("Finished", extra=LAST)

assert records[1].properties["workflow_id"] == 42
```

`ActivityHandler` supplies `activity`, `properties` and `trace` to downstream formatters
and subscribers, including for records logged outside a scope. The built-in defaults
are a depth of zero, null activity name and event, empty properties and null trace IDs.
Configure shared defaults on `wired`. Wiretap's text and JSON formatters expect this
handler to run first.

Configured values override built-in defaults. Nested scopes inherit parent properties.
Inner scopes override outer scopes, and explicit record fields take precedence.
Within a scope the handler measures `duration_ms` for `LAST` and `elapsed_ms` otherwise.

Ordinary logging calls keep Python's message syntax. `wire()` combines explicit
event fields and enables brace interpolation in text and JSON formatters.
It works with or without an activity. `ActivityHandler` reads the scope active
when the record is logged, even if the caller prepared `extra` earlier.

```python
from wiretap import LAST, begin_scope, wire

extra = wire(LAST, rows=3)
with begin_scope("load", workflow_id=42):
    logger.info("Loaded {properties[rows]} rows for {properties[workflow_id]}", extra=extra)
```

## Subscriptions

`subscribe(callback)` attaches a temporary root handler until the block exits.
It replaces `subscribe(logger, callback)`. Remove the old configured `observable`
handler. Each subscription sees records from all tasks and threads that reach it.
Keep callbacks from logging back through the same handler.

Use a record filter to select one operation when subscriptions overlap.

```python
from wiretap.data.record_buffer import RecordBuffer
from wiretap.data.where_record import where_equals

captured = RecordBuffer(where_equals("properties.operation_id", "A"))
with subscribe(captured), begin_scope("download", operation_id="A"):
    logging.getLogger("http.client").info("Connected")
```
