def toast(value: str) -> dict[str, dict[str, str]]:
    """Returns a toast value as activity metadata."""
    return {"activity": {"toast": value}}
