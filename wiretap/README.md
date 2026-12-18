# wiretap-py

Wiretap adds activity, trace and property fields to standard Python log records.

## Configuration

Register `wired` first on the root logger, before any output or queue handler.
Leave its level at `NOTSET` so it receives every record that reaches the root.
Handlers on child loggers run before root handlers. Records from branches with
propagation disabled never reach the root.

```python
import logging

from wiretap import BASELINE, INIT, OKAY, begin_scope, configure, subscribe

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
        logger.info("Starting", extra=INIT)
        logger.info("Processing %s rows", 12)
        logger.info("Finished", extra=OKAY)

assert records[1].properties["workflow_id"] == 42
```

`ActivityHandler` supplies `activity`, `properties` and `trace` to downstream formatters
and subscribers, including for records logged outside a scope. The built-in defaults
are a depth of zero, null activity name and event, empty properties and null trace IDs.
Configure shared defaults on `wired`. Wiretap's text and JSON formatters expect this
handler to run first.

### Source information

Set `with_source` on the activity handler to include the logging function,
filename and line number for selected event codes.

```yaml
handlers:
  wired:
    class: wiretap.util.logging.ActivityHandler
    with_source:
      on_event: [fail, halt]
```

Use `with_source: true` for every record. Omit the option to disable automatic
source capture. The event list controls only source details. All records still
reach the configured handlers and subscribers.

Text templates can use `{source}`. In JSON pipelines, replace the previous
`AddSource` configuration with `wiretap.util.AddSource` and place
`wiretap.util.RemoveNoneOrEmpty` later to omit empty source dictionaries.

### Activity fields

Configured values override built-in defaults. Nested scopes inherit parent properties.
Inner scopes override outer scopes, and explicit record fields take precedence.

`INIT` sets `activity.event` to `init` and leaves the status unset.
`VETO`, `HALT`, `FAIL` and `OKAY` set the corresponding lowercase event code
and `activity.status` to `ended`. Within a scope, the handler measures
`duration_ms` when the status is `ended` and `elapsed_ms` otherwise.
Custom events can opt in with `event("cancelled") | ENDED`.

`Extra` is a dictionary. The `|` operator merges nested mappings recursively
when either operand is an `Extra`. Later values win. Use `|=` to update an
`Extra` in place. Use `|` with shared constants such as `OKAY` to leave them intact.

```python
from wiretap import Extra, INTERNAL, OKAY, extra
from wiretap.data.where_record import where_extra

customer = extra("customer.id", 42)
assert customer == Extra.from_path("properties.customer.id", 42)
fields = OKAY | INTERNAL | customer
logger.info("Finished", extra=fields)
matches = where_extra(fields)
```

`where_extra(fields)` takes one mapping, matches its fields recursively and allows additional
fields in the record. Use `where_extra(ENDED)` to select all ended records.

The top-level names `VETO`, `FAIL` and `OKAY` now represent events.
Use `toast("veto")`, `toast("fail")` or `toast("okay")` for the previous toast values.

Ordinary logging calls keep Python's message syntax. `wire()` combines explicit
event fields and enables brace interpolation in text and JSON formatters
with or without an activity. Pass shared mappings and keyword properties to
`begin_scope()`. Keep `wire()` on individual logging calls because a wired
mapping in the scope enables interpolation for every record in that scope.
`ActivityHandler` reads the scope active when the record is logged, even if
the caller prepared `extra` earlier.

```python
from wiretap import OKAY, begin_scope, wire

prepared = wire(OKAY, rows=3)
with begin_scope("load", workflow_id=42):
    logger.info("Loaded {properties[rows]} rows for {properties[workflow_id]}", extra=prepared)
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
