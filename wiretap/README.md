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
            "class": "wiretap.util.logging.wired.WiredHandler",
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
        logger.info("Starting", INIT)
        logger.info("Processing %s rows", 12)
        logger.info("Finished", OKAY)

assert records[1].properties["workflow_id"] == 42
```

`WiredHandler` supplies `activity`, `properties` and `trace` to downstream formatters
and subscribers, including for records logged outside a scope. The built-in defaults
are a depth of zero, null activity name and event, empty properties and null trace IDs.
Configure shared defaults on `wired`. Wiretap's text and JSON formatters expect this
handler to run first.

### Source information

Set `with_source` on `WiredHandler` to include the logging function,
filename and line number for selected event codes.

```yaml
handlers:
  wired:
    class: wiretap.util.logging.wired.WiredHandler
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

`INIT` marks the start of an activity. `TICK` reports progress and can occur repeatedly.
They set `activity.event` to `init` and `tick` respectively and leave the status unset.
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
logger.info("Finished", fields)
matches = where_extra(fields)
```

`where_extra(fields)` takes one mapping, matches its fields recursively and allows additional
fields in the record. Use `where_extra(ENDED)` to select all ended records.

The top-level names `VETO`, `FAIL` and `OKAY` now represent events.
Use `toast("veto")`, `toast("fail")` or `toast("okay")` for the previous toast values.

### Positional extras and interpolation

Pass `Extra` instances directly to a logging call. `WiredHandler` merges them
from left to right and leaves ordinary arguments for Python's `%` formatting.
Explicit `extra=` fields take precedence over positional fields. On a standard
logger, positional extras alone leave braces untouched. Include `WIRED` to enable
brace interpolation for that call in Wiretap's text and JSON formatters.

```python
from wiretap import OKAY, WIRED, begin_scope, branch, extra

with begin_scope("load", workflow_id=42):
    logger.info("Workflow {properties[workflow_id]}", WIRED)
    logger.info("Loaded %s rows from {properties[table]}", 3, extra("table", "orders"), WIRED)
    logger.info("Finished in {activity[duration_ms]} ms", OKAY, branch("complete"), WIRED)
```

A plain dictionary passed positionally remains a formatting argument. Native
`extra=` adds fields without enabling interpolation unless you include `WIRED`.

```python
logger.info("Loaded rows", extra={"properties": {"rows": 3}})
logger.info("Loaded {properties[rows]} rows", extra=WIRED | {"properties": {"rows": 3}})
```

`WiredHandler` must run before any handler formats or queues the record.
When using positional extras, check handlers attached directly to child loggers
as well. To print an `Extra` as a regular `%s` value, pass `dict(fields)`.

### Wired loggers

`wire_logger(__name__)` wraps the named Python logger in a `WiredLogger`.
Omitting the name wraps the root logger. The adapter enables brace interpolation
for every call through it, including calls with no extra fields.

```python
from wiretap import OKAY, begin_scope, wire_logger

logger = wire_logger(__name__)
with begin_scope("load", workflow_id=42):
    logger.info("Workflow {properties[workflow_id]}")
    logger.info("Loaded %s rows from {properties[table]}", 3, extra={"properties": {"table": "orders"}})
    logger.info("Finished in {activity[duration_ms]} ms", OKAY)
```

Keep `WiredHandler` registered first. Wiretap's text and JSON formatters
expand braces after Python applies `%` formatting. Use `{{` and `}}` for literal
braces in templates. Calls through the underlying Python logger keep their
usual behaviour.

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
