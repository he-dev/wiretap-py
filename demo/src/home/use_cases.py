import asyncio
import logging

import time
from logging import LogRecord

from wiretap import begin_scope, subscribe, branch, FIRST, LAST, BASELINE, INTERNAL, wire

logger = logging.getLogger(__name__)


def log_demo():
    logger.info("Message without activity.", extra=INTERNAL)
    with begin_scope("outer", BASELINE, foo="bar"):
        logger.debug(None, extra=wire(FIRST, INTERNAL))
        time.sleep(0.25)
        with begin_scope("inner", BASELINE):
            logger.info("Just a message.")
            time.sleep(0.5)
            logger.info("Processed %s items.", 42)
            logger.info("This tick comes after last in {activity[duration_ms]} ms!", extra=wire(LAST, branch("that-is-all")))
        time.sleep(0.25)
    logger.info("That's it.", extra=LAST)


def log_with_fork():
    captured: list[LogRecord] = []
    logger.info("Before the fork.")
    with subscribe(captured.append):
        logger.info("Processed %s items.", 42)
    logger.info("After the fork.")

    print("Fork captured:", [record.getMessage() for record in captured])


async def log_after_fork_exit():
    ready = asyncio.Event()
    captured: list[LogRecord] = []

    async def worker():
        await ready.wait()
        logger.info("Logged after the fork closed.")

    observed: list[LogRecord] = []
    with subscribe(observed.append):
        with subscribe(captured.append):
            task = asyncio.create_task(worker())
        ready.set()
        await task

    print("Outer subscription:", [record.getMessage() for record in observed])
    print("Closed subscription:", [record.getMessage() for record in captured])
