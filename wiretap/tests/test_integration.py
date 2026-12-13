import asyncio
import logging
from collections.abc import Iterator

import pytest

from wiretap import BASELINE, FIRST, INTERNAL, LAST, TICK, begin_scope, branch, subscribe
from wiretap.data.activity_about import about
from wiretap.data.record_buffer import RecordBuffer
from wiretap.data.property import Property
from wiretap.data.where_record import where_about, where_equals, where_exc, where_extra, where_in
from wiretap.util.logging.observable_handler import ObservableHandler
from wiretap.util.merge_extra import merge_extra


@pytest.fixture
def logger() -> Iterator[logging.Logger]:
    logger = logging.Logger(__name__, logging.DEBUG)
    handler = ObservableHandler()
    logger.addHandler(handler)
    try:
        yield logger
    finally:
        logger.removeHandler(handler)
        handler.close()


def test_scope_can_nest(logger: logging.Logger) -> None:
    captured = RecordBuffer()

    with subscribe(logger, captured):
        with begin_scope("outer", BASELINE, foo="bar") as outer:
            logger.debug("Outer activity started.", extra=outer(FIRST, INTERNAL))
            with begin_scope("inner") as inner:
                logger.info("Inner activity in progress.", extra=inner(TICK))
                logger.info("Inner activity finished.", extra=inner(LAST, branch("complete")))

    assert len(captured) == 3
    outer_start = (
            where_about("outer")
            & where_extra(FIRST)
            & where_extra(INTERNAL)
            & where_equals("levelno", logging.DEBUG)
    )
    outer_events = outer_start.apply(captured)
    assert len(outer_events) == 1  # note: Makes it explicit.
    [outer_event] = outer_events

    inner_events = where_about("inner") & where_extra(BASELINE) & where_in(where_extra, TICK, LAST)
    progress, finished = inner_events.apply(captured)

    assert outer_event.activity["depth"] == 0
    assert outer_event.trace["parent_id"] is None
    assert outer_event.properties == {"foo": "bar"}

    assert progress.activity["event"] == TICK.value
    assert progress.activity["elapsed_ms"] >= 0
    assert finished.activity["event"] == LAST.value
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

    with subscribe(logger, captured):
        with begin_scope("outer", Property("request.id", 42), Property("request.method", "GET"), source="outer"):
            with begin_scope("inner", Property("request.method", "POST"), source="inner") as inner:
                logger.info(
                    "Request completed.",
                    extra=inner(
                        Property("request.status", 200),
                        Property("source", "positional"),
                        {"channel": "audit"},
                        source="record",
                    ),
                )

    [record] = captured
    assert record.properties == {
        "request": {"id": 42, "method": "POST", "status": 200},
        "source": "record",
    }
    assert record.channel == "audit"


def test_scope_writes_measured_timing_with_record_metadata_overrides() -> None:
    trace_id = "a" * 32
    record_trace_id = "b" * 32

    with begin_scope("process", trace_id=trace_id) as scope:
        progress = scope({"activity": {"elapsed_ms": -1}})
        extra = scope(
            LAST,
            about("display name"),
            {"activity": {"duration_ms": -1}, "trace": {"id": record_trace_id}},
        )
        assert scope.about == "process"
        assert scope.trace.id == trace_id

    assert extra["activity"]["about"] == "display name"
    assert 0 <= progress["activity"]["elapsed_ms"] <= extra["activity"]["duration_ms"]
    assert extra["trace"]["id"] == record_trace_id


def test_begin_scope_rejects_empty_positional_properties() -> None:
    with pytest.raises(ValueError):
        with begin_scope("process", {"properties": {}}):
            pass


def test_scope_extra_rejects_empty_positional_properties() -> None:
    with begin_scope("process") as scope:
        with pytest.raises(ValueError):
            scope({"properties": {}}, source="record")

        assert scope(Property("options", {}), properties={})["properties"] == {
            "options": {},
            "properties": {},
        }


def test_failed_activity_logs_only_the_callers_exception(logger: logging.Logger) -> None:
    captured = RecordBuffer()
    error = ValueError("could not process items")

    with subscribe(logger, captured), pytest.raises(ValueError) as raised:
        with begin_scope("process", BASELINE, item_count=42) as scope:
            try:
                raise error
            except ValueError:
                logger.exception("Could not process items.", extra=scope())
                raise

    assert raised.value is error
    [failure] = captured
    matches_failure = where_about("process") & where_extra(BASELINE) & where_exc(ValueError)
    assert matches_failure(failure)
    assert failure.levelno == logging.ERROR
    assert failure.exc_info is not None and failure.exc_info[1] is error
    assert failure.properties == {"item_count": 42}


def test_where_can_match_exceptions(logger: logging.Logger) -> None:
    captured = RecordBuffer()
    with subscribe(logger, captured):
        logger.error("Value error.", exc_info=ValueError("invalid"))
        logger.error("Key error.", exc_info=KeyError("missing"))
        logger.error("Runtime error.", exc_info=RuntimeError("failed"))
        logger.error("Ordinary error.")
        logger.exception("No active exception.")

    value, key, runtime, *_ = captured
    assert where_exc(LookupError).apply(captured) == [key]
    assert (where_exc(LookupError) | where_exc(ValueError)).apply(captured) == [value, key]
    assert where_exc().apply(captured) == [value, key, runtime]


@pytest.mark.parametrize("exc_type", [str, 42])
def test_where_exc_rejects_non_exception_classes(exc_type: object) -> None:
    with pytest.raises(TypeError, match="exception class derived from BaseException"):
        where_exc(exc_type)  # type: ignore[arg-type]


def test_fork_captures_only_records_logged_inside_it(logger: logging.Logger) -> None:
    observed = RecordBuffer()
    forked = RecordBuffer()
    inside = Property("test.case", "inside")

    with subscribe(logger, observed):
        logger.info("Before fork entry.", extra=Property("test.case", "before"))
        with subscribe(logger, forked):
            logger.info("Inside the fork.", extra=inside)
        logger.info("After fork exit.", extra=Property("test.case", "after"))

    assert [record.properties["test"]["case"] for record in observed] == ["before", "inside", "after"]
    _, middle, _ = observed
    assert list(forked) == [middle]
    assert where_extra(inside).apply(observed) == list(forked)


def test_fork_can_apply_where(logger: logging.Logger) -> None:
    captured = RecordBuffer(where_about("process"))
    process = about("process")

    with subscribe(logger, captured):
        logger.info("Started.", extra=merge_extra(process, Property("test.case", "started")))
        logger.error(
            "Unrelated failure.",
            extra=merge_extra(about("cleanup"), Property("test.case", "unrelated")),
            exc_info=ValueError("cleanup failed"),
        )
        logger.error(
            "Failed.",
            extra=merge_extra(process, Property("test.case", "failed")),
            exc_info=ValueError("process failed"),
        )

    failures = (captured & where_exc(ValueError)).apply(captured)
    assert [record.properties["test"]["case"] for record in captured] == ["started", "failed"]
    _, failed = captured
    assert failures == [failed]


def test_where_in_requires_at_least_one_value() -> None:
    with pytest.raises(TypeError):
        where_in(where_about)


def test_async_task_cannot_log_through_closed_fork(logger: logging.Logger) -> None:
    observed = RecordBuffer()
    forked = RecordBuffer()

    async def log_after_fork_exit() -> None:
        ready = asyncio.Event()

        async def worker() -> None:
            await ready.wait()
            logger.info("Worker logs through a closed fork.", extra=Property("test.case", "worker"))

        with subscribe(logger, observed):
            with subscribe(logger, forked):
                task = asyncio.create_task(worker())

            ready.set()
            with pytest.raises(RuntimeError, match="The fork scope has ended"):
                await task
            logger.info("Parent logs through its open fork.", extra=Property("test.case", "parent"))

    asyncio.run(log_after_fork_exit())

    assert not forked
    assert [record.properties["test"]["case"] for record in observed] == ["parent"]
