from __future__ import annotations

import logging.config


def configure(config: dict):
    """
    Configures standard Python logging.
    """
    logging.config.dictConfig(config)
