from wiretap.data.extra import Extra


class Property(Extra):
    def __init__(self, key: str, value: object) -> None:
        super().__init__(f"properties.{key}", value)
