import logging

from wiretap.data.capacity import Capacity
from wiretap.data.record_buffer import RecordBuffer


def test_buffer_is_unlimited_by_default() -> None:
    buffer = RecordBuffer()
    records = [logging.makeLogRecord({"msg": str(i)}) for i in range(1000)]
    for record in records:
        buffer(record)

    assert list(buffer) == records


def test_only_matching_records_evict_the_oldest_record() -> None:
    buffer = RecordBuffer(lambda record: record.levelno >= logging.INFO, capacity=Capacity(2))
    first, second, third = [logging.makeLogRecord({"levelno": logging.INFO}) for _ in range(3)]
    buffer(first)
    buffer(second)
    buffer(logging.makeLogRecord({"levelno": logging.DEBUG}))
    assert list(buffer) == [first, second]

    buffer(third)
    assert len(buffer) == 2
    assert list(buffer) == [second, third]
