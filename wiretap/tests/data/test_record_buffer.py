import logging

from wiretap.data.capacity import Capacity
from wiretap.data.record_buffer import RecordBuffer


class TestCapacity:

    def test_retains_all_records_by_default(self) -> None:
        buffer = RecordBuffer()
        records = [logging.makeLogRecord({"msg": str(i)}) for i in range(1000)]
        for record in records:
            buffer(record)

        assert list(buffer) == records

    def test_evicts_the_oldest_record_when_capacity_is_exceeded(self) -> None:
        buffer = RecordBuffer(capacity=Capacity(2))
        first, second, third = [logging.makeLogRecord({"msg": msg}) for msg in ("first", "second", "third")]
        buffer(first)
        buffer(second)
        buffer(third)

        assert list(buffer) == [second, third]


class TestFiltering:

    def test_retains_only_matching_records(self) -> None:
        buffer = RecordBuffer(lambda record: record.levelno >= logging.INFO)
        info = logging.makeLogRecord({"levelno": logging.INFO})
        error = logging.makeLogRecord({"levelno": logging.ERROR})
        buffer(info)
        buffer(logging.makeLogRecord({"levelno": logging.DEBUG}))
        buffer(error)

        assert list(buffer) == [info, error]
