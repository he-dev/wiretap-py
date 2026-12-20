import logging

import pytest

from wiretap.util.logging.wired import WiredHandler


class TestWithSource:

    def test_includes_source_for_plain_records_when_enabled(self) -> None:
        record = logging.makeLogRecord({"funcName": "run", "filename": "job.py", "lineno": 42})
        WiredHandler(with_source=True).handle(record)
        assert vars(record)["source"] == {"func": "run", "file": "job.py", "line": 42}

    @pytest.mark.parametrize("config", ["always", {"on_event": "fail, halt"}, {"on_level": ["ERROR"]}])
    def test_rejects_invalid_configuration(self, config) -> None:
        with pytest.raises(ValueError, match="with_source"):
            WiredHandler(with_source=config)
