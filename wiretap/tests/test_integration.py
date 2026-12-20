import asyncio
import logging
from collections.abc import Iterator

import pytest

from wiretap import (
    BASELINE, ENDED, FAIL, HALT, INIT, INTERNAL, OKAY, VETO,
    WIRED, Extra, begin_scope, branch, event, extra, wire_logger, status, subscribe,
)
from wiretap.data.activity_about import about
from wiretap.data.record_buffer import RecordBuffer
from wiretap.data.where_record import where_equals, where_exc, where_extra, where_in
from wiretap.util.logging.wired import WiredHandler
from wiretap.util.render_message import render_message


@pytest.fixture
def logger(caplog: pytest.LogCaptureFixture) -> Iterator[logging.Logger]:
    caplog.set_level(logging.DEBUG, logger=__name__)
    logger = logging.getLogger(__name__)
    wired_handler = WiredHandler()
    # pytest's root handlers format the record before a newly appended root handler runs.
    logger.addHandler(wired_handler)
    try:
        yield logger
    finally:
        logger.removeHandler(wired_handler)
        wired_handler.close()


def test_attaches_source_only_to_selected_events_without_filtering_records(caplog: pytest.LogCaptureFixture) -> None:
    logger = logging.getLogger(__name__)
    caplog.set_level(logging.INFO, logger=logger.name)
    root = logging.getLogger()
    handler = WiredHandler(with_source={"on_event": ["fail", "halt"]})
    root.addHandler(handler)
    captured = RecordBuffer()
    try:
        with subscribe(captured):
            logger.info("Halted", extra=HALT)
            with begin_scope("process"):
                logger.info("Failed", extra=FAIL)
                logger.info("Done", extra=OKAY)
                logger.error("Unclassified error", exc_info=ValueError("error"))
    finally:
        root.removeHandler(handler)
        handler.close()

    halted, failed, done, error = captured
    for record in (halted, failed):
        assert record.source == {"func": record.funcName, "file": record.filename, "line": record.lineno}
    assert done.source == error.source == {}


def test_restores_record_defaults_after_leaving_an_activity(logger: logging.Logger) -> None:
    captured = RecordBuffer()
    with subscribe(captured):
        with begin_scope("download", BASELINE, customer_id=42) as scope:
            logger.info('Response: {"status": %s}', 200)
            logger.info("Finished", OKAY)
        logger.info("Outside")

    plain, finished, outside = captured
    assert plain.activity["about"] == "download"
    assert plain.source == {}
    assert plain.activity["story"] == "baseline"
    assert "status" not in plain.activity
    assert plain.activity["elapsed_ms"] >= 0
    assert plain.properties == {"customer_id": 42}
    assert plain.trace == scope.trace.to_dict()
    assert render_message(plain) == 'Response: {"status": 200}'
    assert finished.activity["duration_ms"] >= plain.activity["elapsed_ms"]
    assert "elapsed_ms" not in finished.activity
    assert outside.activity == {"about": None, "depth": 0, "event": None}
    assert outside.trace == {"id": None, "span_id": None, "parent_id": None}
    assert outside.properties == {}


@pytest.mark.parametrize(("ending", "code"), [(VETO, "veto"), (HALT, "halt"), (FAIL, "fail"), (OKAY, "okay")])
def test_marks_ended_events_with_status_and_duration(logger: logging.Logger, ending: Extra, code: str) -> None:
    captured = RecordBuffer(where_extra(ENDED))
    with subscribe(captured), begin_scope("import"):
        logger.info("Starting", INIT)
        logger.info("Finished", extra=ending)

    [record] = captured
    assert record.activity["event"] == code
    assert record.activity["status"] == "ended"
    assert record.activity["duration_ms"] >= 0
    assert "elapsed_ms" not in record.activity


def test_selects_duration_by_status_independently_of_the_event_code(logger: logging.Logger) -> None:
    captured = RecordBuffer()
    with subscribe(captured), begin_scope("import"):
        logger.info("Starting", INIT)
        logger.info("Step succeeded", event("okay"), status("in-progress"))
        logger.info("Cancelled", event("cancelled"), ENDED)

    started, progress, cancelled = captured
    assert started.activity["event"] == "init"
    assert "status" not in started.activity
    assert progress.activity["elapsed_ms"] >= 0
    assert "duration_ms" not in progress.activity
    assert cancelled.activity["duration_ms"] >= progress.activity["elapsed_ms"]
    assert "elapsed_ms" not in cancelled.activity


def test_supplies_defaults_for_null_containers_without_replacing_null_properties(logger: logging.Logger) -> None:
    captured = RecordBuffer()
    with subscribe(captured):
        logger.info("Plain", extra={"activity": None, "trace": None, "properties": None})
        with begin_scope("import", customer_id=42):
            logger.info("Anonymous", extra=extra("customer_id", None))

    plain, anonymous = captured
    assert plain.activity == {"about": None, "depth": 0, "event": None}
    assert plain.trace == {"id": None, "span_id": None, "parent_id": None}
    assert plain.properties == {}
    assert anonymous.properties == {"customer_id": None}


def test_applies_configured_defaults_before_scope_and_record_overrides(caplog: pytest.LogCaptureFixture) -> None:
    logger = logging.getLogger(__name__)
    caplog.set_level(logging.INFO, logger=logger.name)
    handler = WiredHandler(defaults={
        "activity": {"story": "stranger"},
        "properties": {"app": "demo", "source": "default"},
    })
    captured = RecordBuffer()
    logger.addHandler(handler)
    try:
        with subscribe(captured):
            logger.info("Outside")
            with begin_scope("import", BASELINE, source="scope"):
                logger.info("Inside")
                logger.info("Override", extra=extra("source", "record"))
    finally:
        logger.removeHandler(handler)
        handler.close()

    outside, inside, override = captured
    assert outside.activity["story"] == "stranger"
    assert inside.activity["story"] == "baseline"
    assert outside.properties == {"app": "demo", "source": "default"}
    assert inside.properties == {"app": "demo", "source": "scope"}
    assert override.properties == {"app": "demo", "source": "record"}


def test_preserves_explicit_properties_and_restores_parent_scope(logger: logging.Logger) -> None:
    captured = RecordBuffer()
    with subscribe(captured), begin_scope("request", extra("http.method", "GET")) as parent:
        with begin_scope("retry", extra("http.status", 503)):
            logger.info("Recovered", extra=extra("http.status", 200))
        logger.info("Done")

    retry, done = captured
    assert retry.properties == {"http": {"method": "GET", "status": 200}}
    assert retry.trace["parent_id"] == parent.trace.span_id
    assert done.properties == {"http": {"method": "GET"}}
    assert done.trace == parent.trace.to_dict()


def test_filters_concurrent_downloads_by_operation_id(logger: logging.Logger) -> None:
    async def run() -> None:
        started = asyncio.Event()
        finished = asyncio.Event()
        http = logger.getChild("http.client")
        first = RecordBuffer(where_equals("properties.operation_id", "A"))
        second = RecordBuffer(where_equals("properties.operation_id", "B"))

        async def download() -> None:
            with begin_scope("download", operation_id="B"), subscribe(second):
                started.set()
                await finished.wait()
                http.info("Second download")

        with begin_scope("batch") as batch, subscribe(first):
            task = asyncio.create_task(download())
            await started.wait()
            with begin_scope("download", operation_id="A"):
                http.info("First download")
            finished.set()
            await task

        assert [record.getMessage() for record in first] == ["First download"]
        assert [record.getMessage() for record in second] == ["Second download"]
        assert all(record.trace["id"] == batch.trace.id for record in [*first, *second])

    asyncio.run(run())


def test_scope_can_nest(logger: logging.Logger) -> None:
    captured = RecordBuffer()

    with subscribe(captured):
        with begin_scope("outer", BASELINE, foo="bar"):
            logger.debug("Outer activity started.", INIT, INTERNAL)
            with begin_scope("inner"):
                logger.info("Inner activity started.", INIT)
                logger.info("Inner activity finished.", OKAY, branch("complete"))

    assert len(captured) == 3
    outer_start = (
            where_extra(about("outer") | INIT | INTERNAL)
            & where_equals("levelno", logging.DEBUG)
    )
    outer_events = outer_start.apply(captured)
    assert len(outer_events) == 1  # note: Makes it explicit.
    [outer_event] = outer_events

    inner_events = where_extra(about("inner") | BASELINE) & where_in(where_extra, INIT, OKAY)
    progress, finished = inner_events.apply(captured)

    assert outer_event.activity["depth"] == 0
    assert outer_event.trace["parent_id"] is None
    assert outer_event.properties == {"foo": "bar"}

    assert progress.activity["event"] == "init"
    assert progress.activity["elapsed_ms"] >= 0
    assert finished.activity["event"] == "okay"
    assert finished.activity["branch"] == "complete"
    assert finished.activity["depth"] == 1
    assert finished.activity["duration_ms"] >= progress.activity["elapsed_ms"]
    assert finished.properties == {"foo": "bar"}
    assert progress.trace == finished.trace
    assert finished.trace["id"] == outer_event.trace["id"]
    assert finished.trace["parent_id"] == outer_event.trace["span_id"]
    assert finished.trace["span_id"] != outer_event.trace["span_id"]


def test_scope_can_override_nested_properties(logger: logging.Logger) -> None:
    captured = RecordBuffer()

    with subscribe(captured):
        with begin_scope("outer", extra("request.id", 42), extra("request.method", "GET"), source="outer"):
            with begin_scope("inner", extra("request.method", "POST"), source="inner"):
                logger.info(
                    "Request completed.",
                    extra("request.status", 200),
                    extra("source", "positional"),
                    extra={"channel": "audit", "properties": {"source": "record"}},
                )

    [record] = captured
    assert record.properties == {
        "request": {"id": 42, "method": "POST", "status": 200},
        "source": "record",
    }
    assert record.channel == "audit"


def test_uses_the_activity_current_at_log_time_for_prepared_extra(logger: logging.Logger) -> None:
    captured = RecordBuffer()
    prepared = INIT | extra("rows", 3)
    assert prepared["activity"] == {"event": "init"}
    assert prepared["properties"] == {"rows": 3}
    assert "trace" not in prepared

    with subscribe(captured), begin_scope("outer", customer_id=42):
        with begin_scope("inner", customer_id=7) as inner:
            logger.info("Customer {properties[customer_id]}", prepared, WIRED)

    [record] = captured
    assert record.trace == inner.trace.to_dict()
    assert record.activity["about"] == "inner"
    assert record.properties == {"customer_id": 7, "rows": 3}
    assert render_message(record) == "Customer 7"


def test_uses_measured_timing_even_when_extra_overrides_record_metadata(logger: logging.Logger) -> None:
    trace_id = "a" * 32
    record_trace_id = "b" * 32
    captured = RecordBuffer()

    with subscribe(captured), begin_scope("process", trace_id=trace_id) as scope:
        logger.info("Progress", extra={"activity": {"elapsed_ms": -1}})
        logger.info(
            "Finished",
            OKAY,
            about("display name"),
            extra={"activity": {"duration_ms": -1}, "trace": {"id": record_trace_id}},
        )
        assert scope.about == "process"
        assert scope.trace.id == trace_id

    progress, finished = captured
    assert finished.activity["about"] == "display name"
    assert 0 <= progress.activity["elapsed_ms"] <= finished.activity["duration_ms"]
    assert finished.trace["id"] == record_trace_id


def test_preserves_properties_when_empty_mappings_follow_them(logger: logging.Logger) -> None:
    captured = RecordBuffer()
    with subscribe(captured), begin_scope("process", extra("id", 42), {"properties": {}}):
        logger.info("Progress", extra("rows", 3), Extra(properties={}))

    [record] = captured
    assert record.properties == {"id": 42, "rows": 3}


def test_interpolates_inherited_properties_only_on_wired_records(logger: logging.Logger) -> None:
    captured = RecordBuffer()
    with subscribe(captured), begin_scope("process", BASELINE, customer_id=42):
        logger.info("Customer {properties[customer_id]}", INIT)
        logger.info("Customer {properties[customer_id]}", WIRED)

    plain, wired = captured
    assert plain.activity["event"] == "init"
    assert plain.activity["story"] == "baseline"
    assert plain.properties == {"customer_id": 42}
    assert render_message(plain) == "Customer {properties[customer_id]}"
    assert render_message(wired) == "Customer 42"


def test_enables_interpolation_only_for_calls_through_the_wired_adapter(logger: logging.Logger) -> None:
    wired = wire_logger(logger.name)
    captured = RecordBuffer()
    with subscribe(captured), begin_scope("load", customer_id=42):
        wired.info("Customer {properties[customer_id]}")
        wired.info("Read %s rows from {properties[table]}", 3, extra={"properties": {"table": "orders"}})
        logger.info("Customer {properties[customer_id]}")

    inherited, explicit, plain = captured
    assert render_message(inherited) == "Customer 42"
    assert render_message(explicit) == "Read 3 rows from orders"
    assert render_message(plain) == "Customer {properties[customer_id]}"


def test_preserves_percent_arguments_and_merges_positional_extras_in_order(logger: logging.Logger) -> None:
    captured = RecordBuffer()
    with subscribe(captured):
        logger.info("Read %s of %s from {properties[table]}", 3, extra("table", "old"), 5, extra("table", "orders"))
        logger.info("Read %(rows)s rows", {"rows": 3}, OKAY)
        logger.info("Read %(rows)s rows", {"rows": 5})

    mixed, named, plain = captured
    assert mixed.args == (3, 5)
    assert mixed.properties["table"] == "orders"
    assert render_message(mixed) == "Read 3 of 5 from {properties[table]}"
    assert named.activity["event"] == "okay"
    assert render_message(named) == "Read 3 rows"
    assert render_message(plain) == "Read 5 rows"


def test_enables_interpolation_for_keyword_extras_only_with_wired(logger: logging.Logger) -> None:
    captured = RecordBuffer()
    fields = extra("rows", 3)
    with subscribe(captured):
        logger.info("Read {properties[rows]} rows", extra=fields)
        logger.info("Read {properties[rows]} rows", extra=WIRED | fields)

    plain, wired = captured
    assert render_message(plain) == "Read {properties[rows]} rows"
    assert render_message(wired) == "Read 3 rows"


def test_requires_every_event_field_and_additional_filter(logger: logging.Logger) -> None:
    captured = RecordBuffer(where_extra({}))
    with subscribe(captured), begin_scope("process", INTERNAL):
        logger.info("Missing status", event("okay"))
        logger.info("Different event", FAIL)
        logger.info("Different story", OKAY, BASELINE)
        logger.info("Match", OKAY)

    assert len(captured) == 4
    [match] = where_extra(OKAY | INTERNAL).apply(captured)
    assert match.getMessage() == "Match"


def test_filters_composed_fields_as_a_nested_subset(logger: logging.Logger) -> None:
    fields = OKAY | extra("customer.id", 42)
    captured = RecordBuffer(where_extra(fields))
    with subscribe(captured), begin_scope("process", INTERNAL):
        logger.info("Other customer", extra=OKAY | extra("customer.id", 7))
        logger.info("Missing status", extra=event("okay") | extra("customer.id", 42))
        logger.info("Match", extra=fields | extra("customer.name", "Alice"))

    [match] = captured
    assert match.getMessage() == "Match"
    assert match.properties["customer"] == {"id": 42, "name": "Alice"}


def test_stops_capturing_when_the_subscribed_block_raises(logger: logging.Logger) -> None:
    captured = RecordBuffer()
    with pytest.raises(ValueError), subscribe(captured):
        logger.info("Starting")
        raise ValueError("Invalid input")

    logger.info("Recovered")
    assert [record.getMessage() for record in captured] == ["Starting"]


def test_failed_activity_logs_only_the_callers_exception(logger: logging.Logger) -> None:
    captured = RecordBuffer()
    error = ValueError("could not process items")

    with subscribe(captured), pytest.raises(ValueError) as raised:
        with begin_scope("process", BASELINE, item_count=42):
            try:
                raise error
            except ValueError:
                logger.exception("Could not process items.")
                raise

    assert raised.value is error
    [failure] = captured
    matches_failure = where_extra(about("process") | BASELINE) & where_exc(ValueError)
    assert matches_failure(failure)
    assert failure.levelno == logging.ERROR
    assert failure.exc_info is not None and failure.exc_info[1] is error
    assert failure.properties == {"item_count": 42}


def test_where_can_match_exceptions(logger: logging.Logger) -> None:
    captured = RecordBuffer()
    with subscribe(captured):
        logger.error("Value error.", exc_info=ValueError("invalid"))
        logger.error("Key error.", exc_info=KeyError("missing"))
        logger.error("Runtime error.", exc_info=RuntimeError("failed"))
        logger.error("Ordinary error.")
        logger.exception("No active exception.")

    value, key, runtime, *_ = captured
    assert where_exc(LookupError).apply(captured) == [key]
    assert (where_exc(LookupError) | where_exc(ValueError)).apply(captured) == [value, key]
    assert where_exc().apply(captured) == [value, key, runtime]


def test_fork_captures_only_records_logged_inside_it(logger: logging.Logger) -> None:
    observed = RecordBuffer()
    forked = RecordBuffer()
    inside = extra("test.case", "inside")

    with subscribe(observed):
        logger.info("Before fork entry.", extra=extra("test.case", "before"))
        with subscribe(forked):
            logger.info("Inside the fork.", extra=inside)
        logger.info("After fork exit.", extra=extra("test.case", "after"))

    assert [record.properties["test"]["case"] for record in observed] == ["before", "inside", "after"]
    _, middle, _ = observed
    assert list(forked) == [middle]
    assert where_extra(inside).apply(observed) == list(forked)


def test_fork_can_apply_where(logger: logging.Logger) -> None:
    process = about("process")
    captured = RecordBuffer(where_extra(process))

    with subscribe(captured):
        logger.info("Started.", extra=process | extra("test.case", "started"))
        logger.error(
            "Unrelated failure.",
            extra=about("cleanup") | extra("test.case", "unrelated"),
            exc_info=ValueError("cleanup failed"),
        )
        logger.error(
            "Failed.",
            extra=process | extra("test.case", "failed"),
            exc_info=ValueError("process failed"),
        )

    failures = (captured & where_exc(ValueError)).apply(captured)
    assert [record.properties["test"]["case"] for record in captured] == ["started", "failed"]
    _, failed = captured
    assert failures == [failed]


def test_captures_logs_from_a_task_started_before_subscription(logger: logging.Logger) -> None:
    captured = RecordBuffer()

    async def run() -> None:
        started = asyncio.Event()
        proceed = asyncio.Event()

        async def worker() -> None:
            started.set()
            await proceed.wait()
            logger.info("Worker")

        task = asyncio.create_task(worker())
        await started.wait()
        with subscribe(captured):
            logger.info("Subscriber")
            proceed.set()
            await task
        logger.info("After subscription")

    asyncio.run(run())
    assert [record.getMessage() for record in captured] == ["Subscriber", "Worker"]


def test_keeps_outer_subscription_active_when_worker_outlives_inner_subscription(logger: logging.Logger) -> None:
    observed = RecordBuffer()
    forked = RecordBuffer()

    async def run() -> None:
        ready = asyncio.Event()

        async def worker() -> None:
            await ready.wait()
            logger.info("Worker")

        with subscribe(observed):
            with subscribe(forked):
                task = asyncio.create_task(worker())
            ready.set()
            await task
            logger.info("Parent")

    asyncio.run(run())
    assert not forked
    assert [record.getMessage() for record in observed] == ["Worker", "Parent"]
