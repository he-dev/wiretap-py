from __future__ import annotations

import contextlib
import logging
import logging.config
from collections.abc import Callable, Mapping
from typing import Any, Iterator

from wiretap.core.magic.activity import Activity
from wiretap.core.magic.activity_scope import ActivityScope
from wiretap.data.activity_event import ActivityEvent
from wiretap.util.fork_logging import ForkLogging
from wiretap.util.format_data import USE_FORMAT_MAP
from wiretap.util.merge_extra import merge_extra
from wiretap.util.merge_properties import merge_properties


class Wiretap:
    """Binds a logger to activities and builds standalone snap metadata."""

    def __init__(self, logger: logging.Logger) -> None:
        self._logger = logger

    @classmethod
    def get(cls: type[Wiretap], name: str) -> tuple[logging.Logger, Wiretap]:
        logger = logging.getLogger(name)
        return logger, cls(logger)

    @staticmethod
    def configure(config: dict):
        """
        Configures standard Python logging.
        """
        logging.config.dictConfig(config)

    def into(self, callback: Callable[[logging.LogRecord], None]) -> contextlib.AbstractContextManager[None]:
        """Subscribe to records reaching the fork handler on this logger's propagation path."""
        logger: logging.Logger | None = self._logger

        # core: Find the first reachable ForkLogging handler on this logger's propagation path.
        while logger is not None:
            for handler in logger.handlers:
                if isinstance(handler, ForkLogging):
                    return handler.into(callback)
            logger = logger.parent if logger.propagate else None

        raise RuntimeError(f"No ForkLogging handler is reachable from logger {self._logger.name!r}.")

    @contextlib.contextmanager
    def begin_scope(
            self,
            about: str,
            *args: Mapping[str, Any],
            trace_id: str | None = None,
            parent_id: str | None = None,
            **kwargs,
    ) -> Iterator[Activity]:
        """
        Begins a new activity.
        """

        with ActivityScope.push(
                logger=self._logger,
                about=about,
                state=merge_properties(*args, **kwargs),
                trace_id=trace_id,
                parent_id=parent_id,
        ) as activity_scope:
            activity = Activity(activity_scope)
            error: BaseException | None = None
            try:
                yield activity
            except BaseException as exception:
                error = exception
                raise
            finally:
                if ActivityEvent.LAST not in activity_scope.history:
                    extra = activity.last()
                    activity_scope.beep(
                        logging.DEBUG,
                        "Activity {activity[about]} ends without an explicit LAST.",
                        "logs-last-silently",
                        stacklevel=4,
                    )
                    level = logging.INFO
                    message = "Activity {activity[about]} completes in {activity[duration_ms]:,d} ms."
                    if error is not None:
                        level = logging.ERROR
                        message = "Activity {activity[about]} fails after {activity[duration_ms]:,d} ms."
                    self._logger.log(
                        level=level,
                        msg=message,
                        extra=extra,
                        exc_info=error is not None,
                        stacklevel=3,
                    )

    def snap(self, about: str, *args: Mapping[str, Any], **kwargs: Any) -> dict[str, Any]:
        activity = ActivityScope.get_current()
        scope_extra = activity.state if activity else {}
        event_extra = merge_properties(*args, **kwargs)
        first_extra = {
            USE_FORMAT_MAP: True,
            "activity": {
                "about": about,
                "event": ActivityEvent.SNAP.name,
                "depth": activity.depth + 1 if activity else 0,
            },
            "properties": {},
            "trace": activity.trace.to_dict() if activity else None,
        }
        return merge_extra(first_extra, scope_extra, event_extra)
