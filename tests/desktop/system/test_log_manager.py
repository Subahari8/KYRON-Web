"""Tests for the production LogManager (RT-001 FR-014, contracts LM-1 to LM-5, T-037)."""

from __future__ import annotations

import io
import logging
import logging.handlers
import os
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from desktop.system.log_manager import (
    LOG_FILE_NAME,
    LOG_FILE_BACKUP_COUNT,
    LOG_FILE_MAX_BYTES,
    LOG_RETENTION_DAYS,
    SILENCED_LIBRARY_LOGGERS,
    LogManager,
    default_log_directory,
)


@pytest.fixture(autouse=True)
def _restore_library_logger_levels() -> Iterator[None]:
    """configure() changes third-party logger levels globally; restore them after each test."""
    saved = {name: logging.getLogger(name).level for name in SILENCED_LIBRARY_LOGGERS}
    yield
    for name, level in saved.items():
        logging.getLogger(name).setLevel(level)


@pytest.fixture
def stream() -> io.StringIO:
    """Capture the stderr destination."""
    return io.StringIO()


@pytest.fixture
def manager(
    tmp_path: Path,
    stream: io.StringIO,
    request: pytest.FixtureRequest,
) -> Iterator[LogManager]:
    """A LogManager isolated to a unique logger and a temporary log folder."""
    log_manager = LogManager(
        log_directory=tmp_path / "logs",
        logger_name=f"kyron_test.{request.node.name}",
        stream=stream,
    )
    yield log_manager
    log_manager.shutdown()


def _file_text(manager: LogManager) -> str:
    return (manager.log_directory / LOG_FILE_NAME).read_text(encoding="utf-8")


# LM-1: two-stage setup; repeated or out-of-order calls raise.


def test_configure_installs_stderr_and_rotating_file_output(
    manager: LogManager,
    stream: io.StringIO,
) -> None:
    manager.configure()

    manager.logger.info("first record")
    manager.shutdown()

    assert stream.getvalue().count("first record") == 1
    assert _file_text(manager).count("first record") == 1


def test_second_configure_raises(manager: LogManager) -> None:
    manager.configure()

    with pytest.raises(RuntimeError):
        manager.configure()


def test_apply_settings_before_configure_raises(manager: LogManager) -> None:
    with pytest.raises(RuntimeError):
        manager.apply_settings({"level": "DEBUG"})


def test_configure_after_shutdown_raises(manager: LogManager) -> None:
    manager.configure()
    manager.shutdown()

    with pytest.raises(RuntimeError):
        manager.configure()


def test_apply_settings_after_shutdown_raises(manager: LogManager) -> None:
    manager.configure()
    manager.shutdown()

    with pytest.raises(RuntimeError):
        manager.apply_settings({"level": "DEBUG"})


# LM-2: settings applied at most once, after configuration loads.


def test_apply_settings_sets_the_configured_level(
    manager: LogManager,
    stream: io.StringIO,
) -> None:
    manager.configure()
    manager.logger.debug("hidden before settings")

    manager.apply_settings({"level": "DEBUG"})
    manager.logger.debug("visible after settings")

    assert "hidden before settings" not in stream.getvalue()
    assert "visible after settings" in stream.getvalue()


def test_second_apply_settings_raises(manager: LogManager) -> None:
    manager.configure()
    manager.apply_settings({"level": "WARNING"})

    with pytest.raises(RuntimeError):
        manager.apply_settings({"level": "DEBUG"})


def test_invalid_level_is_rejected_without_consuming_the_single_application(
    manager: LogManager,
) -> None:
    manager.configure()

    with pytest.raises(ValueError):
        manager.apply_settings({"level": "NOT_A_LEVEL"})

    manager.apply_settings({"level": "ERROR"})
    assert manager.logger.level == logging.ERROR


def test_default_logging_stays_active_when_settings_are_never_applied(
    manager: LogManager,
    stream: io.StringIO,
) -> None:
    """If configuration loading fails, apply_settings() is not called (T-037)."""
    manager.configure()

    manager.logger.error("configuration failed to load")
    manager.shutdown()

    assert "configuration failed to load" in stream.getvalue()
    assert "configuration failed to load" in _file_text(manager)


# LM-3: usable from configure() until final shutdown, including during cleanup.


def test_child_loggers_reach_both_destinations_once(
    manager: LogManager,
    stream: io.StringIO,
) -> None:
    manager.configure()

    logging.getLogger(f"{manager.logger.name}.cleanup").warning("cleanup step")
    manager.shutdown()

    assert stream.getvalue().count("cleanup step") == 1
    assert _file_text(manager).count("cleanup step") == 1


# LM-4: shutdown() flushes and closes output; a second call does nothing.


def test_shutdown_flushes_closes_and_detaches_output(manager: LogManager) -> None:
    manager.configure()
    handlers = list(manager.logger.handlers)
    manager.logger.info("before shutdown")

    manager.shutdown()

    assert manager.logger.handlers == []
    assert "before shutdown" in _file_text(manager)
    file_handlers = [
        handler for handler in handlers if isinstance(handler, logging.FileHandler)
    ]
    assert len(file_handlers) == 1
    assert file_handlers[0].stream is None


def test_second_shutdown_does_nothing(manager: LogManager) -> None:
    manager.configure()
    manager.shutdown()

    manager.shutdown()

    assert manager.logger.handlers == []


def test_shutdown_before_configure_does_nothing(manager: LogManager) -> None:
    manager.shutdown()

    assert manager.logger.handlers == []
    assert not manager.log_directory.exists()


# LM-5: stderr plus size-rotated file; 10 MB x 5; 30-day retention; folder.


def test_file_output_is_size_rotated_with_the_approved_limits(
    manager: LogManager,
) -> None:
    manager.configure()

    rotating = [
        handler
        for handler in manager.logger.handlers
        if isinstance(handler, logging.handlers.RotatingFileHandler)
    ]
    streams = [
        handler
        for handler in manager.logger.handlers
        if type(handler) is logging.StreamHandler
    ]

    assert LOG_FILE_MAX_BYTES == 10 * 1024 * 1024
    assert LOG_FILE_BACKUP_COUNT == 5
    assert len(rotating) == 1
    assert rotating[0].maxBytes == LOG_FILE_MAX_BYTES
    assert rotating[0].backupCount == LOG_FILE_BACKUP_COUNT
    assert Path(rotating[0].baseFilename) == manager.log_directory / LOG_FILE_NAME
    assert len(streams) == 1


def test_configure_removes_log_files_older_than_retention(
    tmp_path: Path,
    stream: io.StringIO,
) -> None:
    log_directory = tmp_path / "logs"
    log_directory.mkdir()
    expired = log_directory / f"{LOG_FILE_NAME}.3"
    recent = log_directory / f"{LOG_FILE_NAME}.1"
    unrelated = log_directory / "notes.txt"
    for path in (expired, recent, unrelated):
        path.write_text("x", encoding="utf-8")
    old = time.time() - (LOG_RETENTION_DAYS + 1) * 24 * 60 * 60
    os.utime(expired, (old, old))
    os.utime(unrelated, (old, old))
    manager = LogManager(
        log_directory=log_directory,
        logger_name="kyron_test.retention",
        stream=stream,
    )

    try:
        manager.configure()
    finally:
        manager.shutdown()

    assert LOG_RETENTION_DAYS == 30
    assert not expired.exists()
    assert recent.exists()
    assert unrelated.exists()


def test_default_log_directory_uses_local_app_data(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

    assert default_log_directory() == tmp_path / "KYRON" / "logs"


def test_default_log_directory_without_local_app_data(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("LOCALAPPDATA", raising=False)

    assert default_log_directory() == (
        Path.home() / "AppData" / "Local" / "KYRON" / "logs"
    )


def test_manager_defaults_to_the_per_user_log_directory(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

    manager = LogManager(logger_name="kyron_test.default_directory")

    assert manager.log_directory == tmp_path / "KYRON" / "logs"
    assert not manager.log_directory.exists()


# M8 (Owner decision M8-D11 (a)): the OBS library must never reach KYRON's log output.


def test_configure_silences_the_obs_library_logger(manager: LogManager) -> None:
    logging.getLogger("obsws_python").setLevel(logging.NOTSET)
    manager.configure()
    assert SILENCED_LIBRARY_LOGGERS == ("obsws_python",)
    for name in ("obsws_python", "obsws_python.baseclient.ObsClient", "obsws_python.reqs.ReqClient"):
        assert not logging.getLogger(name).isEnabledFor(logging.ERROR), name


def test_settings_level_does_not_re_enable_the_obs_library(manager: LogManager) -> None:
    manager.configure()
    manager.apply_settings({"level": "DEBUG"})
    assert not logging.getLogger("obsws_python.baseclient.ObsClient").isEnabledFor(logging.DEBUG)


def test_obs_connection_parameters_never_reach_the_log_output(tmp_path: Path, stream: io.StringIO) -> None:
    """The real library logs the password at INFO; with KYRON's root configuration nothing of it is written."""
    from obsws_python import ReqClient

    root = LogManager(log_directory=tmp_path / "logs", logger_name=None, stream=stream)
    root.configure()
    dummy = "dummy-" + "value-for-the-log-test"
    try:
        with pytest.raises(Exception):
            ReqClient(host="127.0.0.1", port=1, password=dummy, timeout=0.5)  # nothing listens on port 1
        logging.getLogger("kyron_probe").info("KYRON's own INFO still reaches the output.")
    finally:
        root.shutdown()
    written = stream.getvalue() + (tmp_path / "logs" / LOG_FILE_NAME).read_text(encoding="utf-8")
    assert dummy not in written and "obsws_python" not in written
    assert "KYRON's own INFO still reaches the output." in written


def test_obs_client_guard_passes_once_logging_is_configured(manager: LogManager) -> None:
    from integrations.obs.client import library_logging_is_safe

    logging.getLogger("obsws_python").setLevel(logging.NOTSET)
    assert not library_logging_is_safe()
    manager.configure()
    assert library_logging_is_safe()

