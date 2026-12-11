"""Suite-wide test isolation (M4).

The default EREN facade persists missions under ``%LOCALAPPDATA%\\KYRON``
(ADR-011 D9). Every test gets its own temporary ``LOCALAPPDATA`` so no test
reads or writes the real per-user data folder.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_local_app_data(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Point ``LOCALAPPDATA`` at a fresh temporary folder for the test."""
    folder = tmp_path_factory.mktemp("localappdata")
    monkeypatch.setenv("LOCALAPPDATA", str(folder))
    yield folder
