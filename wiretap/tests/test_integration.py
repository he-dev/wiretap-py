import asyncio
import logging
from collections.abc import Iterator

import pytest

from wiretap import BASELINE, FIRST, INTERNAL, LAST, TICK, begin_scope, branch, fork
from wiretap.data.activity_about import About
from wiretap.data.in_memory_fork import InMemoryFork
from wiretap.data.property import Property
from wiretap.data.where_record import where_about, where_equals, where_exc, where_extra, where_in
from wiretap.util.fork_logging import ForkLogging


@pytest.fixture
def logger() -> Iterator[logging.Logger]:
    logger = logging.Logger(__name__, logging.DEBUG)
    handler = ForkLogging()
    logger.addHandler(handler)
    try:
        yield logger
    finally:
        logger.removeHandler(handler)
        handler.close()


def test_nested_activity_logging(logger: logging.Logger) -> None:
    captured = InMemoryFork()

    with fork(logger, captured):
        with begin_scope("outer", BASELINE, foo="bar") as outer:
            logger.debug("Outer activity started.", extra=outer(FIRST, INTERNAL))
            with begin_scope("inner") as inner:
                logger.info("Inner activity in progress.", extra=inner(TICK))
                logger.info("Inner activity finished.", extra=inner(LAST, branch("complete")))

    assert len(captured.records) == 3
    outer_start = (
        where_about("outer")
        & where_extra(FIRST)
        & where_extra(INTERNAL)
        & where_equals("levelno", logging.DEBUG)
    )
    inner_events = where_about("inner") & where_extra(BASELINE) & where_in(where_extra, TICK, LAST)
    [started] = outer_start.apply(captured.records)
    progress, finished = inner_events.apply(captured.records)

    assert started.activity["depth"] == 0
    assert started.trace["parent_id"] is None
    assert started.properties == {"foo": "bar"}

    assert progress.activity["event"] == TICK.value
    assert progress.activity["elapsed_ms"] >= 0
    assert finished.activity["event"] == LAST.value
    assert finished.activity["branch"] == "complete"
    assert finished.activity["depth"] == 1
    assert finished.activity["duration_ms"] >= progress.activity["elapsed_ms"]
    assert finished.properties == {"foo": "bar"}
    assert progress.trace == finished.trace
    assert finished.trace["id"] == started.trace["id"]
    assert finished.trace["parent_id"] == started.trace["span_id"]
    assert finished.trace["span_id"] != started.trace["span_id"]


def test_failed_activity_logs_only_the_callers_exception(logger: logging.Logger) -> None:
    captured = InMemoryFork()
    error = ValueError("could not process items")

    with fork(logger, captured), pytest.raises(ValueError) as raised:
        with begin_scope("process", BASELINE, item_count=42) as scope:
            try:
                raise error
            except ValueError:
                logger.exception("Could not process items.", extra=scope())
                raise

    assert raised.value is error
    [failure] = captured.records
    matches_failure = where_about("process") & where_extra(BASELINE) & where_exc(ValueError)
    assert matches_failure(failure)
    assert failure.levelno == logging.ERROR
    assert failure.exc_info is not None and failure.exc_info[1] is error
    assert failure.properties == {"item_count": 42}


def test_where_matches_exception_classes(logger: logging.Logger) -> None:
    captured = InMemoryFork()
    with fork(logger, captured):
        logger.error("Value error.", exc_info=ValueError("invalid"))
        logger.error("Key error.", exc_info=KeyError("missing"))
        logger.error("Runtime error.", exc_info=RuntimeError("failed"))
        logger.error("Ordinary error.")
        logger.exception("No active exception.")

    assert where_exc(LookupError).apply(captured.records) == captured.records[1:2]
    assert (where_exc(LookupError) | where_exc(ValueError)).apply(captured.records) == captured.records[:2]
    assert where_exc().apply(captured.records) == captured.records[:3]


@pytest.mark.parametrize("exc_type", [str, 42])
def test_where_exc_rejects_non_exception_classes(exc_type: object) -> None:
    with pytest.raises(TypeError, match="exception class derived from BaseException"):
        where_exc(exc_type)  # type: ignore[arg-type]


def test_fork_captures_only_records_logged_inside_it(logger: logging.Logger) -> None:
    observed = InMemoryFork()
    forked = InMemoryFork()
    inside = Property("phase", "inside")

    with fork(logger, observed):
        logger.info("Before fork entry.")
        with fork(logger, forked):
            logger.info("Inside the fork.", extra=inside)
        logger.info("After fork exit.")

    assert [record.getMessage() for record in observed.records] == [
        "Before fork entry.",
        "Inside the fork.",
        "After fork exit.",
    ]
    assert forked.records == [observed.records[1]]
    assert where_extra(inside).apply(observed.records) == forked.records


def test_fork_filters_recording_then_queries_results(logger: logging.Logger) -> None:
    captured = InMemoryFork(where_about("process"))

    with fork(logger, captured):
        logger.info("Started.", extra=About("process"))
        logger.error("Unrelated failure.", extra=About("cleanup"), exc_info=ValueError("cleanup failed"))
        logger.error("Failed.", extra=About("process"), exc_info=ValueError("process failed"))

    failures = (captured & where_exc(ValueError)).apply(captured.records)
    assert [record.getMessage() for record in captured.records] == ["Started.", "Failed."]
    assert failures == [captured.records[1]]


def test_where_in_requires_at_least_one_value() -> None:
    with pytest.raises(TypeError):
        where_in(where_about)


def test_async_task_cannot_log_through_closed_fork(logger: logging.Logger) -> None:
    observed = InMemoryFork()
    forked = InMemoryFork()

    async def log_after_fork_exit() -> None:
        ready = asyncio.Event()

        async def worker() -> None:
            await ready.wait()
            logger.info("Worker logs through a closed fork.")

        with fork(logger, observed):
            with fork(logger, forked):
                task = asyncio.create_task(worker())

            ready.set()
            with pytest.raises(RuntimeError, match="The fork scope has ended"):
                await task
            logger.info("Parent logs through its open fork.")

    asyncio.run(log_after_fork_exit())

    assert not forked.records
    assert [record.getMessage() for record in observed.records] == ["Parent logs through its open fork."]
