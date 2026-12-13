import asyncio
import logging

import time
from logging import LogRecord

from wiretap import begin_scope, subscribe, story, branch, FIRST, LAST, BASELINE, INTERNAL

logger = logging.getLogger(__name__)


def log_demo():
    logger.info("Message without activity.", extra=INTERNAL)
    with begin_scope("outer", BASELINE, foo="bar") as outer:
        logger.debug(None, extra=outer(FIRST, INTERNAL))
        time.sleep(0.25)
        with begin_scope("inner", BASELINE) as inner:
            logger.info("Just a message.", extra=inner())
            time.sleep(0.5)
            logger.info("Processed %s items.", 42, extra=inner())
            logger.info("This tick comes after last in {activity[duration_ms]} ms!", extra=inner(LAST, branch("that-is-all")))
        time.sleep(0.25)
    logger.info("That's it.", extra=LAST)


def log_with_fork():
    captured: list[LogRecord] = []
    logger.info("Before the fork.")
    with subscribe(logger, captured.append):
        logger.info("Processed %s items.", 42)
    logger.info("After the fork.")

    print("Fork captured:", [record.getMessage() for record in captured])


async def log_after_fork_exit():
    ready = asyncio.Event()
    captured: list[LogRecord] = []

    async def worker():
        await ready.wait()
        logger.info("Logged after the fork closed.")

    with subscribe(logger, captured.append):
        task = asyncio.create_task(worker())

    ready.set()
    try:
        # core: Wait for the task to complete outside the "with", which is a mistake!
        await task
    except RuntimeError as error:
        if "The fork scope has ended" not in str(error):
            raise
        print("Expected fork error:", error)
    else:
        raise AssertionError("Expected logging through a closed fork to raise RuntimeError.")
