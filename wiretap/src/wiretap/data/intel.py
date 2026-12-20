from __future__ import annotations

from collections import defaultdict
from contextlib import contextmanager
from time import perf_counter_ns
from typing import Iterator

from wiretap.data.welford import Welford


class Intel:
    """Measures items with one overall accumulator and one per classification."""

    def __init__(self) -> None:
        self.total = Welford()
        self._labels: dict[str, Welford] = defaultdict(Welford)

    def __getitem__(self, name: str) -> Welford:
        """Returns the label's accumulator, initially empty for an unseen label."""
        return self._labels[name]

    def ratio(self, label: str, relative_to: str | None = None) -> float | None:
        """Returns a label's count divided by another label's count, or the total if omitted."""
        denominator_count = self.total.count if relative_to is None else self[relative_to].count
        # core: A ratio is undefined when the denominator has no samples.
        if denominator_count == 0:
            return None
        return self[label].count / denominator_count

    def count_item(self, label: str | None, duration_ms: float) -> None:
        """Records a duration that can optionally be labeled."""
        self.total.count_item(duration_ms)
        if label is not None:
            self[label].count_item(duration_ms)

    @contextmanager
    def measure(self) -> Iterator[Sample]:
        sample = Sample()
        started_ns = perf_counter_ns()
        try:
            yield sample
        finally:
            # core: Measure the whole block once, including samples that raise an exception.
            duration_ms = (perf_counter_ns() - started_ns) / 1_000_000
            self.count_item(sample.label, duration_ms)


class Sample:
    def __init__(self) -> None:
        self.label: str | None = None

    def count_as(self, name: str) -> None:
        # core: A second classification is a programming error, even for the same label.
        if self.label is not None:
            raise ValueError(f"This sample has already been classified as '{self.label!r}'.")
        self.label = name
