import asyncio
import time
from logging import LogRecord

from wiretap import Wiretap, story, toast, BASELINE, INTERNAL

logger, wiretap = Wiretap.get(__name__)


def log_v13():
    logger.info("Message without activity.", extra=wiretap.snap("log_info", story(INTERNAL)))
    with wiretap.begin_scope("outer", story(BASELINE), foo="bar") as outer:
        logger.debug(None, extra=outer.zero(story(INTERNAL)))
        time.sleep(0.25)
        with wiretap.begin_scope("inner", story(BASELINE)) as inner:
            logger.info(None, extra=inner.tick())
            logger.info("This zero comes after tick!", extra=inner.zero(story(INTERNAL)))
            time.sleep(0.5)
            logger.info("Processed %s items in {activity[duration_ms]} ms.", 42, extra=inner.last())
            logger.info("This tick comes after last!", extra=inner.tick() | toast("that-is-all"))
        time.sleep(0.25)
    logger.info("That's it.", extra=wiretap.snap("enough"))


def log_with_fork():
    captured: list[LogRecord] = []
    logger.info("Before the fork.", extra=wiretap.snap("fork_example"))
    with wiretap.into(captured.append):
        logger.info("Processed %s items.", 42, extra=wiretap.snap("fork_example"))
    logger.info("After the fork.", extra=wiretap.snap("fork_example"))

    print("Fork captured:", [record.getMessage() for record in captured])


async def log_after_fork_exit():
    ready = asyncio.Event()
    captured: list[LogRecord] = []

    async def worker():
        await ready.wait()
        logger.info("Logged after the fork closed.", extra=wiretap.snap("late_fork_example"))

    with wiretap.into(captured.append):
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
