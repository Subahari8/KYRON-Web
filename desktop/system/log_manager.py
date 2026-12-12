"""Production logging for KYRON (RT-001 FR-014, contracts LM-1 to LM-5).

Logging is set up once per launch in two stages (NA-7):

1. ``configure()`` installs built-in defaults before configuration loads.
2. ``apply_settings()`` applies the logging settings at most once, after
   configuration has loaded successfully.

Output goes to stderr and to a size-rotated file in the per-user folder
``%LOCALAPPDATA%\\KYRON\\logs`` (NA-7a). ``shutdown()`` is called once, last,
by ShutdownManager; a second call does nothing.
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import sys
import time
from collections.abc import Mapping
from enum import Enum
from pathlib import Path
from typing import TextIO


LOG_FILE_NAME = "kyron.log"
LOG_FILE_MAX_BYTES = 10 * 1024 * 1024
LOG_FILE_BACKUP_COUNT = 5
LOG_RETENTION_DAYS = 30
DEFAULT_LOG_LEVEL = logging.INFO
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
# Third-party loggers silenced at configuration (M8, Owner decision M8-D11 (a)):
# obsws-python logs its connection parameters, including the OBS password, at
# INFO, and request payloads at DEBUG and ERROR (ADR-011 D16: logs never contain
# secrets). KYRON's own loggers are not affected.
SILENCED_LIBRARY_LOGGERS = ("obsws_python",)


def default_log_directory() -> Path:
    """Return the per-user KYRON log folder, ``%LOCALAPPDATA%\\KYRON\\logs``.

    If ``LOCALAPPDATA`` is not set, the Windows default location of that
    folder under the user's home directory is used.
    """
    local_app_data = os.environ.get("LOCALAPPDATA")
    base = (
        Path(local_app_data)
        if local_app_data
        else Path.home() / "AppData" / "Local"
    )
    return base / "KYRON" / "logs"


class _Stage(Enum):
    """Setup stages of one LogManager, in the only legal order."""

    CREATED = "created"
    CONFIGURED = "configured"
    SETTINGS_APPLIED = "settings_applied"
    SHUT_DOWN = "shut_down"


class LogManager:
    """Own KYRON's logging output from first configuration to final shutdown."""

    def __init__(
        self,
        log_directory: Path | str | None = None,
        logger_name: str | None = None,
        stream: TextIO | None = None,
    ) -> None:
        """Create a LogManager without touching the file system.

        Args:
            log_directory: Folder for the log files; defaults to
                ``default_log_directory()``.
            logger_name: Logger that receives the handlers; ``None`` means the
                root logger, so every module logger reaches the output.
            stream: Console destination; defaults to ``sys.stderr``.
        """
        self._log_directory = (
            Path(log_directory)
            if log_directory is not None
            else default_log_directory()
        )
        self._logger = logging.getLogger(logger_name)
        self._stream = stream
        self._handlers: list[logging.Handler] = []
        self._stage = _Stage.CREATED

    @property
    def logger(self) -> logging.Logger:
        """Return the logger that carries KYRON's output handlers."""
        return self._logger

    @property
    def log_directory(self) -> Path:
        """Return the folder that holds the log files."""
        return self._log_directory

    def configure(self) -> None:
        """Install the built-in logging defaults (LM-1, first stage).

        Raises:
            RuntimeError: If called more than once or after shutdown.
            OSError: If the log folder or file cannot be created.
        """
        if self._stage is not _Stage.CREATED:
            raise RuntimeError(
                f"LogManager.configure() is allowed once, before any other "
                f"call; current stage: {self._stage.value}.",
            )

        self._log_directory.mkdir(parents=True, exist_ok=True)
        self._remove_expired_log_files()

        formatter = logging.Formatter(LOG_FORMAT)
        console_handler = logging.StreamHandler(
            self._stream if self._stream is not None else sys.stderr,
        )
        file_handler = logging.handlers.RotatingFileHandler(
            self._log_directory / LOG_FILE_NAME,
            maxBytes=LOG_FILE_MAX_BYTES,
            backupCount=LOG_FILE_BACKUP_COUNT,
            encoding="utf-8",
        )
        for handler in (console_handler, file_handler):
            handler.setFormatter(formatter)
            self._logger.addHandler(handler)
            self._handlers.append(handler)

        self._logger.setLevel(DEFAULT_LOG_LEVEL)
        for name in SILENCED_LIBRARY_LOGGERS:
            logging.getLogger(name).setLevel(logging.CRITICAL)
        self._stage = _Stage.CONFIGURED
        self._logger.debug("Logging configured with built-in defaults.")

    def apply_settings(self, settings: Mapping[str, object]) -> None:
        """Apply the loaded logging settings once (LM-1 second stage, LM-2).

        Args:
            settings: The ``logging`` section of the loaded configuration.
                Supported key: ``level``, a standard logging level name.

        Raises:
            RuntimeError: If called before ``configure()``, more than once,
                or after shutdown.
            ValueError: If ``level`` is not a standard logging level name.
                The single application is not used up by a rejected call.
        """
        if self._stage is not _Stage.CONFIGURED:
            raise RuntimeError(
                f"LogManager.apply_settings() is allowed once, after "
                f"configure(); current stage: {self._stage.value}.",
            )

        level = self._resolve_level(settings.get("level", "INFO"))
        self._logger.setLevel(level)
        self._stage = _Stage.SETTINGS_APPLIED
        self._logger.debug("Logging settings applied.")

    def shutdown(self) -> None:
        """Flush, close and detach the output handlers (LM-4).

        Called once, last, by ShutdownManager. A second call, or a call before
        ``configure()``, does nothing to the output.
        """
        if self._stage is _Stage.SHUT_DOWN:
            return

        for handler in self._handlers:
            self._logger.removeHandler(handler)
            try:
                handler.flush()
            finally:
                handler.close()
        self._handlers.clear()
        self._stage = _Stage.SHUT_DOWN

    def _remove_expired_log_files(self) -> None:
        """Delete this manager's log files older than the retention period."""
        cutoff = time.time() - LOG_RETENTION_DAYS * 24 * 60 * 60
        for path in self._log_directory.glob(f"{LOG_FILE_NAME}*"):
            name_matches = path.name == LOG_FILE_NAME or path.name.startswith(
                f"{LOG_FILE_NAME}.",
            )
            if name_matches and path.is_file() and path.stat().st_mtime < cutoff:
                path.unlink()

    @staticmethod
    def _resolve_level(level: object) -> int:
        """Convert a standard logging level name to its numeric value."""
        if isinstance(level, str):
            resolved = logging.getLevelNamesMapping().get(level.upper())
            if isinstance(resolved, int):
                return resolved
        raise ValueError(
            f"logging.level must be a standard logging level name: {level!r}",
        )
