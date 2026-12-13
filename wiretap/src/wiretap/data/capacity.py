from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Capacity:
    """Limits a container to a positive number of items. Defaults to unlimited."""

    value: int | None = None

    def __post_init__(self) -> None:
        match self.value:
            case bool():
                raise TypeError("Capacity must be an integer or None.")
            case int(value) if value <= 0:
                raise ValueError("Capacity must be positive.")
            case None | int():
                return
            case _:
                raise TypeError("Capacity must be an integer or None.")

    def available(self, count: int) -> bool:
        """Return whether the container has room for another item."""
        return self.value is None or count < self.value
