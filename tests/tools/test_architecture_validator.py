"""Self-tests for tools/architecture_validator.py (Phase 0 step 0.9, plan cases V-T1 to V-T12 and V-R;
V-T13 to V-T19: KYRON Web M2 step 1).

Each test builds a small repository in tmp_path. Credential-like text is assembled at run
time and written only into tmp_path, so this file itself does not trip rule V-7.
"""

from pathlib import Path

import pytest

from tools import architecture_validator as av

REPO_ROOT = Path(__file__).resolve().parents[2]


def make_skeleton(root: Path) -> Path:
    for package in av.PACKAGES:
        (root / package).mkdir(parents=True, exist_ok=True)
        (root / package / "__init__.py").write_text("", encoding="utf-8")
    for folder in av.PLAIN_FOLDERS:
        (root / folder).mkdir(parents=True, exist_ok=True)
    return root


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def rules(findings):
    return sorted(f.rule for f in findings)


# V-T1
def test_complete_skeleton_has_no_folder_findings(tmp_path):
    make_skeleton(tmp_path)
    assert av.check_folders(tmp_path) == []


# V-T2
def test_missing_folder_and_missing_package_marker(tmp_path):
    make_skeleton(tmp_path)
    (tmp_path / "eren" / "voice" / "__init__.py").unlink()
    (tmp_path / "config").rmdir()
    messages = [f.message for f in av.check_folders(tmp_path)]
    assert "package marker missing: eren/voice/__init__.py" in messages
    assert "required folder missing: config/" in messages
    assert len(messages) == 2


# V-T3
def test_desktop_may_import_the_facade(tmp_path):
    make_skeleton(tmp_path)
    write(tmp_path, "desktop/ui/a.py", "import eren.core\nfrom eren import core\nfrom eren.core.facade import Eren\n")
    assert av.check_imports(tmp_path) == []


# V-T4
def test_desktop_may_not_bypass_the_facade_or_import_integrations(tmp_path):
    make_skeleton(tmp_path)
    write(tmp_path, "desktop/ui/a.py", "import eren.memory\nimport eren\nfrom integrations import obs\n")
    assert rules(av.check_imports(tmp_path)) == ["V-2", "V-2", "V-2"]


# V-T5
def test_eren_may_not_import_desktop_or_qt(tmp_path):
    make_skeleton(tmp_path)
    write(tmp_path, "eren/core/a.py", "import desktop.ui\nfrom PyQt6 import QtCore\nfrom ...desktop import ui\n")
    findings = av.check_imports(tmp_path)
    assert rules(findings) == ["V-3", "V-3", "V-3"]
    assert any("desktop.ui" in f.message and f.line == 3 for f in findings)  # relative import resolved


# V-T6
def test_integrations_may_import_only_shared(tmp_path):
    make_skeleton(tmp_path)
    write(tmp_path, "integrations/obs/a.py", "import eren.core\nfrom desktop import system\nimport shared.contracts\n")
    assert rules(av.check_imports(tmp_path)) == ["V-4", "V-4"]


# V-T7
def test_shared_may_import_only_the_standard_library(tmp_path):
    make_skeleton(tmp_path)
    write(tmp_path, "shared/storage/a.py", "import json\nfrom pathlib import Path\nimport PyQt6\nimport eren\nfrom . import b\n")
    assert rules(av.check_imports(tmp_path)) == ["V-5", "V-5"]


# V-T8
def test_bpy_only_inside_the_blender_addon(tmp_path):
    make_skeleton(tmp_path)
    write(tmp_path, "eren/engines/a.py", "import bpy\n")
    write(tmp_path, "integrations/blender/addon/b.py", "import bpy\nimport bmesh\n")
    findings = av.check_imports(tmp_path)
    assert rules(findings) == ["V-6"]
    assert findings[0].path == "eren/engines/a.py"


# V-T9
def test_secret_literal_and_known_key_format(tmp_path):
    make_skeleton(tmp_path)
    write(tmp_path, "config/settings.py", 'obs_pass' + 'word = "not-a-real-value"\n')
    write(tmp_path, "docs/note.md", "key: " + "AKIA" + "ABCDEFGHIJKLMNOP" + "\n")
    findings, allowed = av.check_secrets(tmp_path)
    assert rules(findings) == ["V-7", "V-7"]
    assert {f.path for f in findings} == {"config/settings.py", "docs/note.md"}
    assert allowed == []


# V-T10
def test_allow_marker_needs_a_reason(tmp_path):
    make_skeleton(tmp_path)
    marker = "# validator: " + "allow-secret-literal"
    write(tmp_path, "tools/a.py", 'api' + '_key = "placeholder"  ' + marker + " — documented test fixture\n")
    write(tmp_path, "tools/b.py", 'api' + '_key = "placeholder"  ' + marker + " —\n")
    findings, allowed = av.check_secrets(tmp_path)
    assert len(allowed) == 1 and "tools/a.py" in allowed[0] and "documented test fixture" in allowed[0]
    assert [(f.path, f.rule) for f in findings] == [("tools/b.py", "V-7")]
    assert "no reason" in findings[0].message


# V-T11
def test_unparsable_file_and_relative_import_beyond_top(tmp_path):
    make_skeleton(tmp_path)
    write(tmp_path, "eren/brain/a.py", "def broken(:\n")
    write(tmp_path, "eren/b.py", "from ... import x\n")
    findings = av.check_imports(tmp_path)
    assert rules(findings) == ["V-0", "V-0"]


# V-T12
def test_exit_codes(tmp_path, capsys):
    make_skeleton(tmp_path)
    assert av.main(["--root", str(tmp_path)]) == 0
    write(tmp_path, "eren/core/a.py", "import desktop\n")
    assert av.main(["--root", str(tmp_path)]) == 1
    assert av.main(["--root", str(tmp_path / "does-not-exist")]) == 2
    output = capsys.readouterr().out
    assert "V-3 eren/core/a.py:1" in output


# V-T13
def test_webui_may_use_eren_core_shared_the_log_manager_and_the_standard_library(tmp_path):
    make_skeleton(tmp_path)
    write(tmp_path, "webui/a.py", "import json\nfrom pathlib import Path\nfrom eren import core\nimport eren.core.facade\n"
          "from shared.contracts import files\nfrom desktop.system.log_manager import LogManager\n"
          "from desktop.system import log_manager\nfrom webui import b\nfrom . import c\n")
    assert av.check_imports(tmp_path) == []


# V-T14
@pytest.mark.parametrize("line", [
    "import eren", "from eren.memory import user_memory", "from eren import ai", "import eren.core_other",
    "import desktop", "from desktop.ui import eren_bridge", "from desktop.system import startup_manager",
    "import desktop.system.log_manager_other", "from integrations import obs", "import integrations.ollama",
    "from PyQt6 import QtCore", "import requests", "import tools.m1_acceptance", "import main",
])
def test_webui_may_not_use_anything_else(tmp_path, line):
    make_skeleton(tmp_path)
    write(tmp_path, "webui/a.py", f"{line}\n")
    assert rules(av.check_imports(tmp_path)) == ["V-8"]


# V-T15
@pytest.mark.parametrize("line", [
    "import socket", "from socket import create_server", "import _socket", "import socketserver", "import ssl",
    "from http.server import ThreadingHTTPServer", "import http.client", "import urllib.request", "import asyncio",
    "import select", "import selectors", "import xmlrpc.server", "import wsgiref.simple_server", "import smtplib",
    "import ftplib", "import imaplib", "import poplib", "import nntplib", "import telnetlib",
])
def test_only_the_server_file_may_use_the_network(tmp_path, line):
    make_skeleton(tmp_path)
    write(tmp_path, "webui/server.py", f"{line}\n")
    assert av.check_imports(tmp_path) == []
    for place in ("webui/a.py", "webui/__init__.py", "webui/__main__.py", "webui/other/server.py", "webui/server/a.py"):
        write(tmp_path, place, f"def later():\n    {line}\n")  # also inside a function
        findings = av.check_imports(tmp_path)
        assert [(f.rule, f.path, f.line) for f in findings] == [("V-8", place, 2)]
        (tmp_path / place).write_text("", encoding="utf-8")


# V-T16
@pytest.mark.parametrize("line", ["import subprocess", "from webbrowser import open", "import multiprocessing.connection"])
def test_webui_starts_no_programs_not_even_in_the_server_file(tmp_path, line):
    make_skeleton(tmp_path)
    write(tmp_path, "webui/a.py", f"{line}\n")
    write(tmp_path, "webui/server.py", f"{line}\n")
    assert [(f.rule, f.path) for f in av.check_imports(tmp_path)] == [("V-8", "webui/a.py"), ("V-8", "webui/server.py")]


# V-T17
def test_the_server_file_keeps_every_other_rule(tmp_path):
    make_skeleton(tmp_path)
    write(tmp_path, "webui/server.py", "import socket\nimport eren.memory\nimport PyQt6\nfrom integrations import obs\n")
    assert [(f.rule, f.line) for f in av.check_imports(tmp_path)] == [("V-8", 2), ("V-8", 3), ("V-8", 4)]


# V-T18
@pytest.mark.parametrize("layer, rule", [("desktop", "V-8"), ("eren", "V-8"), ("integrations", "V-8"), ("shared", "V-5")])
def test_no_other_layer_may_import_webui(tmp_path, layer, rule):
    make_skeleton(tmp_path)
    write(tmp_path, f"{layer}/a.py", "import webui\nfrom webui.startup import start\n")
    assert [(f.rule, f.line) for f in av.check_imports(tmp_path)] == [(rule, 1), (rule, 2)]


# V-T19
def test_a_missing_webui_folder_is_reported(tmp_path):
    make_skeleton(tmp_path)
    (tmp_path / "webui" / "__init__.py").unlink()
    (tmp_path / "webui").rmdir()
    assert [f.message for f in av.check_folders(tmp_path)] == ["required folder missing: webui/"]


# V-R
def test_real_repository_passes():
    findings, allowed = av.validate(REPO_ROOT)
    assert [f.render() for f in findings] == []
    assert allowed == []
