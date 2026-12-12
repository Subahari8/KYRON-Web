"""Per-user AI configuration (AI-010 FR-AI-04; ADR-011 D9; Architecture Authority AA-4).

Optional file ``%LOCALAPPDATA%\\KYRON\\ai.json``. Example::

    {"base_url": "http://127.0.0.1:11434",
     "models": {"chat": "llama3.2:3b", "code": "qwen2.5-coder:7b", "vision": "qwen2.5vl:7b"},
     "timeout_seconds": 60}

Every key is optional; a missing file means the defaults (Owner decision
M9-D6). An unreadable or invalid file also means the defaults, with one
warning naming the problem type only. **Validity:**
- ``base_url`` must be ``http`` to this computer (``localhost``, ``127.0.0.1`` or ``::1``), because V1 uses the local Ollama provider only (A-4 R6 row 7);
- model names are non-empty strings;
- ``timeout_seconds`` is a number from 5 to 300.

Streaming is not configurable (off, M9-D6). No secret is stored.

Reworked from KYRON ``services/application/ai_configuration_service.py`` and
``models/ai_configuration.py`` (commit ``7485b60``): one model becomes one
model per task, and an in-process mutable service becomes a per-user file.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

_LOGGER = logging.getLogger(__name__)

TASKS = ("chat", "code", "vision")
DEFAULT_BASE_URL = "http://127.0.0.1:11434"
DEFAULT_MODELS = {"chat": "llama3.2:3b", "code": "qwen2.5-coder:7b", "vision": "qwen2.5vl:7b"}
DEFAULT_TIMEOUT = 60.0
MIN_TIMEOUT, MAX_TIMEOUT = 5.0, 300.0
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
SETTINGS_FILE = "ai.json"


@dataclass(frozen=True)
class AIConfig:
    """The AI settings in effect."""

    base_url: str = DEFAULT_BASE_URL
    models: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_MODELS))
    timeout_seconds: float = DEFAULT_TIMEOUT

    def model_for(self, task: str) -> str:
        """Return the model configured for ``task`` (``chat``, ``code`` or ``vision``)."""
        return self.models[task]


class _Invalid(Exception):
    """The file's content is not valid; the message names the problem type only."""


def default_config_path() -> Path:
    """Return ``%LOCALAPPDATA%\\KYRON\\ai.json`` (or the home fallback)."""
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "KYRON" / SETTINGS_FILE


def load_ai_config(path: Path | None = None) -> AIConfig:
    """Read ``path`` (default: the per-user file); return the defaults when it is missing or invalid."""
    path = path if path is not None else default_config_path()
    if not path.is_file():
        return AIConfig()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return _parse(data)
    except (OSError, UnicodeDecodeError) as error:
        _LOGGER.warning("AI settings file could not be read (%s); using the defaults.", type(error).__name__)
    except ValueError:
        _LOGGER.warning("AI settings file is not valid JSON; using the defaults.")
    except _Invalid as problem:
        _LOGGER.warning("AI settings file is invalid (%s); using the defaults.", problem)
    return AIConfig()


def _parse(data: object) -> AIConfig:
    if not isinstance(data, dict):
        raise _Invalid("not a JSON object")
    base_url = data.get("base_url", DEFAULT_BASE_URL)
    if not isinstance(base_url, str) or not _is_local_http(base_url):
        raise _Invalid("base_url must be http to this computer")
    models = dict(DEFAULT_MODELS)
    given = data.get("models", {})
    if not isinstance(given, dict):
        raise _Invalid("models must be an object")
    for task, name in given.items():
        if task not in TASKS:
            raise _Invalid("unknown model task")
        if not isinstance(name, str) or not name.strip():
            raise _Invalid("model names must be non-empty text")
        models[task] = name.strip()
    timeout = data.get("timeout_seconds", DEFAULT_TIMEOUT)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not MIN_TIMEOUT <= timeout <= MAX_TIMEOUT:
        raise _Invalid("timeout_seconds must be a number from 5 to 300")
    return AIConfig(base_url=base_url.rstrip("/"), models=models, timeout_seconds=float(timeout))


def _is_local_http(url: str) -> bool:
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        return False
    return parts.scheme == "http" and host in LOCAL_HOSTS and not parts.path.strip("/")
