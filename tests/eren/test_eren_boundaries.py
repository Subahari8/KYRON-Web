"""EREN layer boundaries for M3 (ADR-011 D4, D7, D15, D16).

Parsed with ``ast`` and never executed, except the fresh-interpreter import
check. EREN imports no Qt, no desktop, no integrations, no Blender module, no
network or process library and no AI or voice package; only standard-library
threading; it logs through named loggers and never configures logging.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
EREN_FILES = sorted((REPO_ROOT / "eren").rglob("*.py"))
FORBIDDEN_ROOTS = {
    "PyQt6", "PyQt5", "PySide6", "PySide2", "desktop", "integrations", "bpy", "bmesh", "mathutils",
    "subprocess", "multiprocessing", "socket", "urllib", "http", "requests", "ollama",
    "speech_recognition", "pyttsx3", "edge_tts", "pyautogui", "PIL", "asyncio", "concurrent",
    "webbrowser",  # M12 (EX-004, AA-W3): only eren/engines/web.py
}
# M6 (ADR-011 D11, experimental bypass OD-8): the Blender executor may use its integrations adapter,
# the Queue Client, and nothing else from integrations (never the add-on, never bpy).
# M7 (experimental bypass M7-D1): the Godot executor may use only its launcher.
ALLOWED_INTEGRATION_IMPORTS = {"eren/engines/blender.py": {"integrations.blender.queue_client"},
                               "eren/engines/godot.py": {"integrations.godot.launcher"},
                               # M11 (PR-003; ADR-001 V1 addendum r3, AA-P5): only the Premiere launcher.
                               "eren/engines/premiere.py": {"integrations.video_editing.premiere_launcher"},
                               "eren/engines/obs.py": {"integrations.obs.client"},  # M8: only the OBS client
                               "eren/engines/recorder.py": {"integrations.obs.line", "integrations.windows.hotkey"},  # Web CR-10: the fixed list of requests to OBS, none of which streams; CR-26: the key F9
                               # Web M5-A: the approved Windows applications; only their launcher. KYRON Web only:
                               # the desktop composition does not load it (see the last test).
                               "eren/engines/apps.py": {"integrations.windows.programs"},
                               # Web M5-B1: the open windows of all applications; the only other one.
                               "eren/engines/windows.py": {"integrations.windows.desk"},
                               # Web M5-B4: volume and mute of the default playback device. Approved for KYRON Web V1,
                               # although the older Desktop plan places it in V2 (Owner decision of 2026-12-25).
                               "eren/engines/sound.py": {"integrations.windows.sound"},
                               # Web M5-B3: which program opens a file, and opening it. Approved for KYRON Web V1,
                               # although the older rules leave it out of V1 (Owner decision of 2026-12-25).
                               "eren/engines/files.py": {"integrations.windows.files"},
                               # Web M5-B2: the user's own words into a new tab of Notepad, and scrolling it
                               # (Owner decision of 2026-12-25).
                               "eren/engines/typing.py": {"integrations.windows.typing"},
                               # Web M5-B5: a normal shutdown or sleep after a clear yes, and hearing the end of
                               # Windows (Owner decision of 2026-12-25).
                               "eren/engines/power.py": {"integrations.windows.power"},
                               # Web M5-E1: whether a download is still written to, Defender's scan tool, and the
                               # mark "from the internet" (Owner decision of 2026-12-25).
                               "eren/engines/downloads.py": {"integrations.windows.downloads"},
                               # Web M5-F1: how busy the computer is; it only reads (Owner decision MO-5).
                               "eren/engines/system.py": {"integrations.windows.system"},
                               # Web SY-1 to SY-4: drives, startup apps and the network; it switches only startup entries of the user (Owner decision SY-3).
                               "eren/engines/computer.py": {"integrations.windows.computer"},
                               # Web SY-6 to SY-10: what this computer is, and its power plan; it changes only the active plan (Owner decision SY-7).
                               "eren/engines/details.py": {"integrations.windows.details"},
                               # Web M5-F2: which program is in front and whether it is a game (Owner decision MO-9).
                               "eren/engines/games.py": {"integrations.windows.games"},
                               # Web VO2: EREN's voice, in a program of its own (Owner decisions VO-9 to VO-16).
                               "eren/voice/speaking.py": {"integrations.speech.speaker"},
                               # Web K1: small pictures of files in the galaxy; it only reads (Owner decision KN-1).
                               "eren/engines/knowledge.py": {"integrations.windows.previews"},
                               # Web K2: Defender's scan, whether a file is in use, and the mark "from the internet" (Owner decision KN-1).
                               "eren/engines/keeper.py": {"integrations.windows.downloads"},
                               # Web V2: a file or the tests of the user's own project, and its Git state (Owner decision CD-2).
                               "eren/engines/code_runs.py": {"integrations.code.runner"},
                               # M9 (AI-010; ADR-011 D3 places the Ollama provider in eren/ai; AA-3): the local
                               # Ollama provider is the only EREN module that may use HTTP and sockets, and the AI
                               # configuration may parse its base URL. Nothing else in eren gains network access.
                               "eren/ai/ollama_provider.py": {"urllib.error", "urllib.request", "socket",
                                                              "urllib.parse"},  # AI-011: raw-socket client
                               # AI-011 (Addendum B Rev. 0.6 §4.1; Q-3, Q-C5): the runtime may use only the
                               # owned-Ollama adapter; it has no network access of its own.
                               "eren/ai/runtime.py": {"integrations.ollama.server"},
                               "eren/ai/config.py": {"urllib.parse"},
                               # M12 (EX-004; ADR-011 D11, AA-W3): the default browser, and text encoding and
                               # address parsing. No network library.
                               "eren/engines/web.py": {"urllib.parse", "webbrowser"}}
# M4 added eren/planning and eren/execution; M5 added eren/files.
EMPTY_PACKAGES = ("vision",)  # Web VO1 fills eren/voice; M6 adds eren/engines/blender.py; M9 (AI-010) fills eren/ai and eren/memory


def _relative(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


def _imports(tree: ast.Module) -> list[str]:
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.append(node.module)
    return found


@pytest.mark.parametrize("path", EREN_FILES, ids=_relative)
def test_eren_imports_stay_inside_its_layer(path: Path) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"))

    allowed = ALLOWED_INTEGRATION_IMPORTS.get(_relative(path), set())
    bad = [m for m in _imports(tree) if m.split(".")[0] in FORBIDDEN_ROOTS and m not in allowed]
    relative = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.level > 0]

    assert bad == [] and relative == []


@pytest.mark.parametrize("path", EREN_FILES, ids=_relative)
def test_eren_never_configures_logging(path: Path) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    forbidden = {"basicConfig", "addHandler", "removeHandler", "setLevel", "setFormatter", "LogManager"}

    names = [getattr(n, "attr", None) or getattr(n, "id", None) for n in ast.walk(tree)]

    assert forbidden.isdisjoint(names)


@pytest.mark.parametrize("package", ["core", "conversation"])
def test_the_core_of_kyron_web_holds_nothing_of_the_windows_launcher(package: str) -> None:
    """Web M5-A, D3 of the audit: not by an own import, and not by a name that an engine passes on."""
    script = (
        "import importlib, sys\n"
        "for name in sys.argv[1:]:\n"
        "    module = importlib.import_module(name)\n"
        "    for key, value in vars(module).items():\n"
        "        home = getattr(value, '__module__', None) or getattr(value, '__name__', '')\n"
        "        assert not str(home).startswith('integrations'), (name, key)\n"
    )
    names = [f"eren.{package}.{path.stem}" for path in sorted((REPO_ROOT / "eren" / package).glob("*.py"))
             if path.stem != "__init__"]
    assert len(names) > 3
    result = subprocess.run([sys.executable, "-B", "-c", script, *names], cwd=REPO_ROOT, capture_output=True, text=True,
                            timeout=120, check=False)
    assert result.returncode == 0, result.stderr
    for path in (REPO_ROOT / "eren" / package).glob("*.py"):  # nor through a private part of another object
        attributes = {node.attr for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))) if isinstance(
            node, ast.Attribute)}
        assert "_programs" not in attributes and "spawn" not in attributes and "_desk" not in attributes, path.name


def test_only_fourteen_engines_use_the_windows_layer() -> None:
    """For applications (M5-A), open windows (M5-B1), sound (M5-B4), files (M5-B3), Notepad (M5-B2), power (M5-B5), downloads (M5-E1), measurements (M5-F1), storage, startup apps and network (SY-1), games (M5-F2) and the key for recording (CR-26), each its own part of it."""
    users = [_relative(path) for folder in ("eren", "webui", "desktop", "shared", "integrations")
             for path in (REPO_ROOT / folder).rglob("*.py")
             if any(name.startswith("integrations.windows") for name in _imports(ast.parse(path.read_text(encoding="utf-8"))))]
    assert [user for user in users if not user.startswith("integrations/windows/")] == [
        "eren/engines/apps.py", "eren/engines/computer.py", "eren/engines/details.py", "eren/engines/downloads.py", "eren/engines/files.py", "eren/engines/games.py", "eren/engines/keeper.py", "eren/engines/knowledge.py", "eren/engines/power.py", "eren/engines/recorder.py", "eren/engines/sound.py",
        "eren/engines/system.py", "eren/engines/typing.py", "eren/engines/windows.py"]


def test_only_speaking_uses_the_voice_program() -> None:
    users = [_relative(path) for folder in ("eren", "webui", "desktop", "shared", "integrations")
             for path in (REPO_ROOT / folder).rglob("*.py")
             if any(name.startswith("integrations.speech") for name in _imports(ast.parse(path.read_text(encoding="utf-8"))))]
    assert users == ["eren/voice/speaking.py"]


def test_later_eren_packages_are_still_empty() -> None:
    for package in EMPTY_PACKAGES:
        files = [p for p in (REPO_ROOT / "eren" / package).rglob("*") if p.is_file() and "__pycache__" not in p.parts]
        assert [p.name for p in files] == ["__init__.py"], package
        assert files[0].read_bytes().strip() == b""


def test_eren_imports_without_qt_or_desktop() -> None:
    script = (
        "import sys\n"
        "import eren.core.facade, eren.core.contracts\n"
        "allowed = {'integrations', 'integrations.blender', 'integrations.blender.queue_client',"
        " 'integrations.godot', 'integrations.godot.launcher',"
        " 'integrations.obs', 'integrations.obs.client', 'integrations.obs.credentials',"
        " 'integrations.video_editing', 'integrations.video_editing.premiere_launcher',"  # M11 (PR-003)
        " 'integrations.ollama', 'integrations.ollama.server'}\n"  # AI-011: the owned Ollama server only
        "loaded = [m for m in sys.modules if m.split('.')[0] in "
        "('PyQt6', 'desktop', 'integrations', 'bpy', 'bmesh') and m not in allowed]\n"
        "assert loaded == [], loaded\n"
    )
    result = subprocess.run(
        [sys.executable, "-B", "-c", script],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )

    assert result.returncode == 0, result.stderr
