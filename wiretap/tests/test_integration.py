import asyncio
import logging
from collections.abc import Iterator

import pytest

from wiretap import BASELINE, INTERNAL, LogQuery, Wiretap, story
from wiretap.data.activity_event import ActivityEvent
from wiretap.util.fork_logging import ForkLogging


@pytest.fixture
def logging_session() -> Iterator[tuple[logging.Logger, Wiretap]]:
    logger = logging.Logger(__name__, logging.DEBUG)
    handler = ForkLogging()
    logger.addHandler(handler)
    try:
        yield logger, Wiretap(logger)
    finally:
        logger.removeHandler(handler)
        handler.close()


def test_nested_activity_logging(logging_session: tuple[logging.Logger, Wiretap]) -> None:
    logger, wiretap = logging_session
    records: list[logging.LogRecord] = []

    with wiretap.into(records.append):
        logger.info("Snapshot before scopes.", extra=wiretap.snap("before_scopes", story(INTERNAL)))
        with wiretap.begin_scope("outer", story(BASELINE), foo="bar") as outer:
            logger.debug("Outer activity started.", extra=outer.zero(story(INTERNAL)))
            with wiretap.begin_scope("inner", story(BASELINE)) as inner:
                logger.info("Inner activity in progress.", extra=inner.tick())
                logger.info("ZERO after TICK.", extra=inner.zero(story(INTERNAL)))
                logger.info("Inner activity finished.", extra=inner.last())
                logger.info("TICK after LAST.", extra=inner.tick())
        logger.info("Snapshot after scopes.", extra=wiretap.snap("after_scopes"))

    logs = LogQuery(records).where_logger(logger.name)
    snaps = logs.where_event(ActivityEvent.SNAP)
    assert [record.activity["about"] for record in snaps] == ["before_scopes", "after_scopes"]
    start, end = snaps
    assert start.activity["story"] == INTERNAL
    assert start.trace is end.trace is None
    assert start.activity["depth"] == end.activity["depth"] == 0
    assert end.properties == {}

    lifecycle = logs.where_event(ActivityEvent.ZERO, ActivityEvent.TICK, ActivityEvent.LAST)
    outer_events = lifecycle.where_about("outer")
    assert [record.activity["event"] for record in outer_events] == ["ZERO", "LAST"]
    outer_zero, outer_last = outer_events
    assert outer_zero.levelno == logging.DEBUG
    assert outer_last.levelno == logging.INFO
    assert outer_last.activity["depth"] == 0
    assert outer_last.trace == outer_zero.trace
    assert outer_last.trace["parent_id"] is None
    assert outer_last.properties == {"foo": "bar"}

    inner_events = lifecycle.where_about("inner")
    assert [record.activity["event"] for record in inner_events] == ["TICK", "ZERO", "LAST", "TICK"]
    inner_last = inner_events.where_event(ActivityEvent.LAST).single()
    assert inner_last.activity["story"] == BASELINE
    assert inner_last.activity["depth"] == 1
    assert inner_last.trace["id"] == outer_last.trace["id"]
    assert inner_last.trace["parent_id"] == outer_last.trace["span_id"]
    assert inner_last.trace["span_id"] != outer_last.trace["span_id"]
    assert all(record.trace == inner_last.trace for record in logs.where_about("inner"))
    assert inner_last.properties == {"foo": "bar"}
    assert inner_last.activity["duration_ms"] >= 0

    beeps = logs.where_event(ActivityEvent.BEEP)
    assert [
        (record.activity["about"], record.properties["beep_code"], record.levelno)
        for record in beeps
    ] == [
        ("inner", "zero-must-precede-tick", logging.ERROR),
        ("inner", "no-events-must-follow-last", logging.ERROR),
        ("outer", "logs-last-silently", logging.DEBUG),
    ]
    assert all(record.activity["story"] == INTERNAL for record in beeps)


def test_failed_activity_logging(logging_session: tuple[logging.Logger, Wiretap]) -> None:
    logger, wiretap = logging_session
    records: list[logging.LogRecord] = []
    error = ValueError("could not process items")

    with wiretap.into(records.append):
        with pytest.raises(ValueError):
            with wiretap.begin_scope("process", story(BASELINE), item_count=42):
                raise error

    logs = LogQuery(records).where_about("process")
    last = logs.where_event(ActivityEvent.LAST).where_story(BASELINE).single()
    assert last.levelno == logging.ERROR
    assert last.exc_info is not None and last.exc_info[1] is error
    assert last.properties == {"item_count": 42}


def test_fork_captures_only_records_logged_inside_it(logging_session: tuple[logging.Logger, Wiretap]) -> None:
    logger, wiretap = logging_session
    observed: list[logging.LogRecord] = []
    forked: list[logging.LogRecord] = []

    with wiretap.into(observed.append):
        logger.info("Before fork entry.", extra=wiretap.snap("before_fork"))
        with wiretap.into(forked.append):
            logger.info("Inside the fork.", extra=wiretap.snap("inside_fork"))
        logger.info("After fork exit.", extra=wiretap.snap("after_fork"))

    logs = LogQuery(observed).where_event(ActivityEvent.SNAP)
    assert [record.activity["about"] for record in logs] == ["before_fork", "inside_fork", "after_fork"]
    record = LogQuery(forked).single()
    assert record is logs.where_about("inside_fork").single()


def test_async_task_cannot_log_through_closed_fork(logging_session: tuple[logging.Logger, Wiretap]) -> None:
    logger, wiretap = logging_session
    observed: list[logging.LogRecord] = []
    forked: list[logging.LogRecord] = []

    async def log_after_fork_exit() -> None:
        ready = asyncio.Event()

        async def worker() -> None:
            await ready.wait()
            logger.info("Worker logs through a closed fork.", extra=wiretap.snap("closed_fork_worker"))

        with wiretap.into(observed.append):
            with wiretap.into(forked.append):
                task = asyncio.create_task(worker())

            ready.set()
            with pytest.raises(RuntimeError):
                await task
            logger.info("Parent logs through its open fork.", extra=wiretap.snap("open_fork_parent"))

    asyncio.run(log_after_fork_exit())

    assert list(LogQuery(forked)) == []
    record = LogQuery(observed).single()
    assert record.activity["event"] == ActivityEvent.SNAP.name
    assert record.activity["about"] == "open_fork_parent"
