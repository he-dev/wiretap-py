import os
import time
from logging import LogRecord
from pathlib import Path

import yaml

from wiretap import (
    BASELINE, FAIL, HALT, INIT, OKAY, TICK, VETO,
    ActivityIntel, begin_scope, configure, extra, subscribe, wire_logger,
)
from wiretap.data.capacity import Capacity
from wiretap.data.record_buffer import RecordBuffer
from wiretap.data.where_record import where_logger

logger = wire_logger("wiretap.demo")


def shows_activity_scopes() -> None:
    print("\nActivity scopes")

    logger.info("This message is outside any activity.")
    with begin_scope("outer", BASELINE, language="English"):
        logger.info("This message is from the {activity[about]} activity at depth {activity[depth]}.")
        with begin_scope("inner"):
            logger.info("This message is from the {activity[about]} activity at depth {activity[depth]}.")
            logger.info("The inner activity inherits the language {properties[language]} from the outer activity.")
        logger.info("This message is back in the {activity[about]} activity.")


def shows_activity_events() -> None:
    print("\nActivity events")

    with begin_scope("completion"):
        logger.info("The init event marks the start of the activity.", INIT)
        for step in (1, 2):
            time.sleep(0.01)
            logger.info("This tick marks step %d after {activity[elapsed_ms]} ms.", step, TICK)
        logger.info("The okay event marks successful completion after {activity[duration_ms]} ms.", OKAY)

    with begin_scope("cancellation"):
        logger.info("The veto event indicates that the activity was cancelled.", VETO)

    with begin_scope("interruption"):
        logger.warning("The halt event indicates that the activity stopped early.", HALT)

    with begin_scope("failure"):
        logger.error("This fail event includes the source location of the logging call.", FAIL)


def shows_custom_properties() -> None:
    print("\nCustom properties")

    document = extra("document.name", "guide.txt") | extra("document.language", "English")
    with begin_scope("translation", document):
        logger.info("The document {properties[document][name]} is in {properties[document][language]}.")
        logger.info("This message overrides the language with {properties[document][language]}.",
                    extra("document.language", "German"))
        logger.info("The language of {properties[document][name]} is still {properties[document][language]}.")


def shows_subscriptions() -> None:
    print("\nSubscriptions")

    records: list[LogRecord] = []
    logger.info("This message precedes the subscription.")
    with subscribe(records.append):
        logger.info("The subscription adds this record to a Python list.")
        logger.info("This record goes into the same list.")
    logger.info("The subscription has ended, so this record stays out of the list.")

    print(f"The list contains {len(records)} records.")


def shows_record_buffer() -> None:
    print("\nRecordBuffer")

    with subscribe(RecordBuffer(where_logger(logger.name), capacity=Capacity(2))) as buffer:
        for number in range(1, 4):
            logger.info("This is record %d of three sent to a buffer with room for two.", number)

    for record in buffer:
        print(f"Retained record: {record.getMessage()}")


def shows_activity_intel() -> None:
    print("\nActivityIntel")

    with subscribe(ActivityIntel(logger.name, "sample")) as intel:
        with begin_scope("batch"):
            for number in (1, 2):
                with begin_scope("sample", number=number):
                    logger.info("Sample {properties[number]} has started.", INIT)
                    time.sleep(0.01)
                    logger.info("Sample {properties[number]} took {activity[duration_ms]} ms.", OKAY)

            with begin_scope("sample"):
                logger.info("The third sample was cancelled.", VETO)

            logger.info("The batch has ended. ActivityIntel counts only activities named sample.", OKAY)

    print(f"Of {intel.total.count} samples, {intel['okay'].count} succeeded and {intel['veto'].count} was cancelled.")
    print(f"The mean duration across all samples was {intel.total.mean_ms:.2f} ms.")


if __name__ == "__main__":
    os.environ["app_id"] = "demo-app"
    config = Path(__file__).resolve().parents[2] / "cfg" / "wiretap.yml"
    with config.open(encoding="utf-8") as file:
        configure(yaml.safe_load(file))

    shows_activity_scopes()
    shows_activity_events()
    shows_custom_properties()
    shows_subscriptions()
    shows_record_buffer()
    shows_activity_intel()
