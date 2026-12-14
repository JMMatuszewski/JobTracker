import logging
from logging.config import dictConfig

from backend.core.config import get_settings


def configure_logging(service_name: str) -> None:
    settings = get_settings()

    log_directory = settings.log_directory
    log_directory.mkdir(parents=True, exist_ok=True)

    log_file = log_directory / f"{service_name}.log"

    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "standard": {
                    "format": ("%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"),
                    "datefmt": "%Y-%m-%d %H:%M:%S",
                },
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "level": settings.log_level,
                    "formatter": "standard",
                    "stream": "ext://sys.stdout",
                },
                "file": {
                    "class": "logging.handlers.RotatingFileHandler",
                    "level": settings.log_level,
                    "formatter": "standard",
                    "filename": str(log_file),
                    "maxBytes": settings.log_max_bytes,
                    "backupCount": settings.log_backup_count,
                    "encoding": "utf-8",
                },
            },
            # HTTPX info logs include submitted query parameters.
            "loggers": {"httpx": {"level": "WARNING"}, "httpcore": {"level": "WARNING"}},
            "root": {
                "level": settings.log_level,
                "handlers": ["console", "file"],
            },
        }
    )

    logger = logging.getLogger(__name__)
    logger.info("Logging configured for %s", service_name)
