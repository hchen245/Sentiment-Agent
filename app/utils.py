from __future__ import annotations

import json
import logging
from logging.config import dictConfig
from typing import Any, Dict

from fastapi import Request


def configure_logging(level: str = "INFO") -> None:
    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "json": {
                    "format": "%(message)s",
                }
            },
            "handlers": {
                "default": {
                    "level": level,
                    "class": "logging.StreamHandler",
                    "formatter": "json",
                }
            },
            "loggers": {
                "sentiment_agent": {
                    "handlers": ["default"],
                    "level": level,
                    "propagate": False,
                },
                "uvicorn.error": {
                    "handlers": ["default"],
                    "level": level,
                    "propagate": False,
                },
            },
            "root": {
                "handlers": ["default"],
                "level": level,
            },
        }
    )


logger = logging.getLogger("sentiment_agent")


def log_structured(message: str, **fields: Any) -> None:
    payload: Dict[str, Any] = {"message": message, **fields}
    logger.info(json.dumps(payload, default=str))


async def get_request_body(request: Request) -> str:
    body = await request.body()
    return body.decode("utf-8")

