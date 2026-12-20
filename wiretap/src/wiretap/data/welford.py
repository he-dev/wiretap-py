from __future__ import annotations


class Welford:
    """
    Uses the Welford's algorithm because it is an efficient method for computing the mean and standard deviation
    of a dataset in a single pass. It is particularly useful for large datasets or streaming data
    because it avoids the need to store all data points in memory.
    """

    def __init__(self) -> None:
        self.duration_ms: float = 0.0
        self.count: int = 0
        self.mean_ms: float = 0.0
        self.M2: float = 0.0  # Sum of squares of differences from the mean.

    def count_item(self, duration_ms: float) -> None:
        """Counts a single item's duration."""

        self.duration_ms += duration_ms
        self.count += 1
        delta: float = duration_ms - self.mean_ms
        self.mean_ms += delta / self.count
        delta2: float = duration_ms - self.mean_ms
        self.M2 += delta * delta2

    @property
    def variance(self) -> float | None:
        """Calculates the variance of the dataset."""
        if self.count < 2:
            return None  # Not enough data to calculate sample variance.
        return self.M2 / (self.count - 1)  # Sample variance.

    @property
    def std_dev(self) -> float | None:
        """Calculates the standard deviation of the dataset."""
        variance = self.variance
        return variance ** 0.5 if variance is not None else None

    @property
    def throughput_ms(self) -> float:
        """Items per millisecond of measured item time, excluding gaps between items."""
        return self.count / self.duration_ms if self.duration_ms > 0 else 0.0
