"""Categorized rotating logger manager for the Dictionary application."""

import logging
from abc import ABC, abstractmethod
from logging import Logger
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Dict, Optional

from src.app_logic.app_config import AppConfig
from src.utils.meta import SingletonMeta

LOG_MAX_BYTES = 5 * 1024 * 1024  # 5 MB per file
LOG_BACKUP_COUNT = 3
LOG_FORMAT = "%(asctime)s - %(levelname)s - %(name)s - %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


class AbstractLoggerManager(ABC):
    """Abstract interface defining categorized logger accessors."""

    @abstractmethod
    def get_logger(self, category: str) -> Optional[Logger]:
        """Return the logger registered under ``category``, or None if missing."""

    @property
    @abstractmethod
    def app(self) -> Logger:
        """Logger for application lifecycle and UI events."""

    @property
    @abstractmethod
    def dictionary(self) -> Logger:
        """Logger for WordNet and local cache operations."""

    @property
    @abstractmethod
    def logic(self) -> Logger:
        """Logger for core business logic and error handling."""

    @property
    @abstractmethod
    def update(self) -> Logger:
        """Logger for update checks and downloads."""

    @property
    @abstractmethod
    def config(self) -> Logger:
        """Logger for configuration and path setup."""


class _LoggerManager(AbstractLoggerManager, metaclass=SingletonMeta):
    """Singleton manager creating rotating file and console loggers per category."""

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._loggers: Dict[str, Logger] = {}
        self._initialize_loggers()

    def _initialize_loggers(self) -> None:
        for category, log_file_path in self._config.all_log_files.items():
            logger_name = f"{category.capitalize()}Logger"
            self._loggers[category] = self._create_logger(logger_name, log_file_path)

    def _create_logger(self, logger_name: str, file_path: Path) -> Logger:
        logger = logging.getLogger(logger_name)
        logger.setLevel(logging.DEBUG)

        if logger.hasHandlers():
            return logger

        formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=LOG_DATE_FORMAT)

        file_handler = RotatingFileHandler(
            filename=file_path,
            mode="a",
            maxBytes=LOG_MAX_BYTES,
            backupCount=LOG_BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(logging.DEBUG)

        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.setLevel(logging.INFO)

        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        logger.propagate = False

        logger.info(
            "Logger [%s] initialized (%s v%s, file=%s)",
            logger_name,
            self._config.app_name,
            self._config.app_version,
            file_path,
        )
        return logger

    def get_logger(self, category: str) -> Optional[Logger]:
        """Return the logger for ``category``, or None if not configured."""
        return self._loggers.get(category)

    @property
    def app(self) -> Logger:
        return self._loggers["app"]

    @property
    def dictionary(self) -> Logger:
        return self._loggers["dictionary"]

    @property
    def logic(self) -> Logger:
        return self._loggers["logic"]

    @property
    def update(self) -> Logger:
        return self._loggers["update"]

    @property
    def config(self) -> Logger:
        return self._loggers["config"]


class Log(_LoggerManager):
    """Public instance-based facade for categorized application loggers.

    Example:
        log = Log(config)
        log.logic.info("Lookup started")
    """

    def __init__(self, config: AppConfig) -> None:
        super().__init__(config)
