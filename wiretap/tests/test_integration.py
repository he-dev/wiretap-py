import asyncio
import logging
from collections.abc import Iterator

import pytest

from wiretap import BASELINE, FIRST, INTERNAL, LAST, TICK, LogQuery, begin_scope, branch, fork
from wiretap.data.activity_about import About
from wiretap.data.extra import Extra
from wiretap.data.log_query import equals
from wiretap.data.property import Property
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
    records: list[logging.LogRecord] = []

    with fork(logger, records.append):
        with begin_scope("outer", BASELINE, foo="bar") as outer:
            logger.debug("Outer activity started.", extra=outer(FIRST, INTERNAL))
            with begin_scope("inner") as inner:
                logger.info("Inner activity in progress.", extra=inner(TICK))
                logger.info("Inner activity finished.", extra=inner(LAST, branch("complete")))

    assert len(records) == 3
    logs = LogQuery(records)
    started = logs.where(About("outer"), FIRST, INTERNAL, equals("levelno", logging.DEBUG)).single()
    progress, finished = logs.where(About("inner"), BASELINE, (TICK, LAST))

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
    records: list[logging.LogRecord] = []
    error = ValueError("could not process items")

    with fork(logger, records.append), pytest.raises(ValueError) as raised:
        with begin_scope("process", BASELINE, item_count=42) as scope:
            try:
                raise error
            except ValueError:
                logger.exception("Could not process items.", extra=scope())
                raise

    assert raised.value is error
    assert len(records) == 1
    failure = LogQuery(records).where(About("process"), BASELINE, ValueError).single()
    assert failure.levelno == logging.ERROR
    assert failure.exc_info is not None and failure.exc_info[1] is error
    assert failure.properties == {"item_count": 42}


def test_where_matches_exception_classes(logger: logging.Logger) -> None:
    records: list[logging.LogRecord] = []
    with fork(logger, records.append):
        logger.error("Value error.", exc_info=ValueError("invalid"))
        logger.error("Key error.", exc_info=KeyError("missing"))
        logger.error("Runtime error.", exc_info=RuntimeError("failed"))
        logger.error("Ordinary error.")
        logger.exception("No active exception.")

    logs = LogQuery(records)
    assert logs.where(LookupError).single() is records[1]
    assert list(logs.where((LookupError, ValueError))) == records[:2]
    assert list(logs.where(BaseException)) == records[:3]


@pytest.mark.parametrize("condition", [str, (ValueError, str), (ValueError, 42)])
def test_where_rejects_non_exception_classes(condition: object) -> None:
    with pytest.raises(TypeError, match="classes derived from BaseException"):
        LogQuery([]).where(condition)  # type: ignore[arg-type]


def test_fork_captures_only_records_logged_inside_it(logger: logging.Logger) -> None:
    observed: list[logging.LogRecord] = []
    forked: list[logging.LogRecord] = []
    inside = Property("phase", "inside")

    with fork(logger, observed.append):
        logger.info("Before fork entry.")
        with fork(logger, forked.append):
            logger.info("Inside the fork.", extra=inside)
        logger.info("After fork exit.")

    assert [record.getMessage() for record in observed] == [
        "Before fork entry.",
        "Inside the fork.",
        "After fork exit.",
    ]
    assert LogQuery(forked).single() is LogQuery(observed).where(inside).single()


@pytest.mark.parametrize(
    ("group", "message"),
    [((), "cannot be empty"), ((FIRST, BASELINE), "must have the same key")],
)
def test_where_rejects_invalid_extra_groups(group: tuple[Extra, ...], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        LogQuery([]).where(group)


def test_async_task_cannot_log_through_closed_fork(logger: logging.Logger) -> None:
    observed: list[logging.LogRecord] = []
    forked: list[logging.LogRecord] = []

    async def log_after_fork_exit() -> None:
        ready = asyncio.Event()

        async def worker() -> None:
            await ready.wait()
            logger.info("Worker logs through a closed fork.")

        with fork(logger, observed.append):
            with fork(logger, forked.append):
                task = asyncio.create_task(worker())

            ready.set()
            with pytest.raises(RuntimeError, match="The fork scope has ended"):
                await task
            logger.info("Parent logs through its open fork.")

    asyncio.run(log_after_fork_exit())

    assert not forked
    assert LogQuery(observed).single().getMessage() == "Parent logs through its open fork."
