"""M2 AI Core visual tests: emblem, idle state and the load-error state."""

from __future__ import annotations

import hashlib
from pathlib import Path

from desktop.ui.ai_core import (
    EMBLEM_ERROR_TEXT,
    EMBLEM_PATH,
    EMBLEM_SIZE,
    IDLE_TEXT,
    NOT_CONNECTED_TEXT,
    AiCoreVisual,
    render_emblem,
)
from tests.qt_app import APPLICATION

APPROVED_EMBLEM_SHA256 = "f8213448f9858a0d7b238f2230dbf65878f0c54409c81dce9a417bf86e15076a"


def test_bundled_emblem_is_the_approved_file() -> None:
    assert hashlib.sha256(EMBLEM_PATH.read_bytes()).hexdigest() == APPROVED_EMBLEM_SHA256


def test_emblem_renders_tinted_and_non_empty() -> None:
    pixmap = render_emblem(EMBLEM_PATH, "#00E5FF", 64)

    assert pixmap is not None
    image = pixmap.toImage()
    painted = [
        image.pixelColor(x, y)
        for x in range(0, image.width(), 2)
        for y in range(0, image.height(), 2)
        if image.pixelColor(x, y).alpha() > 200
    ]
    assert painted
    assert all(color.red() < 80 and color.blue() > 180 for color in painted)
    assert APPLICATION is not None


def test_visual_shows_emblem_name_and_idle_state() -> None:
    core = AiCoreVisual("#00E5FF")

    assert core.emblem_loaded is True
    pixmap = core.emblem.pixmap()
    assert pixmap is not None and not pixmap.isNull()
    assert core.emblem.width() == EMBLEM_SIZE
    assert core.name.text() == "EREN"
    assert core.state_text() == IDLE_TEXT
    assert core.detail.text() == NOT_CONNECTED_TEXT


def test_missing_emblem_shows_the_error_state(tmp_path: Path) -> None:
    core = AiCoreVisual("#00E5FF", tmp_path / "missing.svg")

    assert core.emblem_loaded is False
    assert core.detail.text() == EMBLEM_ERROR_TEXT
    assert core.state_text() == IDLE_TEXT


def test_invalid_svg_is_rejected(tmp_path: Path) -> None:
    broken = tmp_path / "broken.svg"
    broken.write_text("<svg", encoding="utf-8")

    assert render_emblem(broken, "#00E5FF", 32) is None
