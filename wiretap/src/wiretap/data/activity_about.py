from wiretap.data.extra import Extra


# class About(Extra):
#     def __init__(self, value: str):
#         super().__init__("activity.about", value)


def about(value: str) -> Extra:
    """Creates ``activity.about`` ``Extra``."""
    return Extra.from_path("activity.about", value)
