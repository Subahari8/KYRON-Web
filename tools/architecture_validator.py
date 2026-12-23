"""KYRON_UNIFIED architecture validator (Phase 0 step 0.7).

Checks, from ADR-011 D3/D4, Blueprint 2.2 section 2.2 and V1 Freeze 1.4.0:

  V-1  required folders exist; every Python package folder has an __init__.py
  V-2  desktop imports eren only through the facade (eren.core, decision K-1); never integrations
  V-3  eren never imports desktop or Qt
  V-4  integrations never imports desktop or eren
  V-5  shared imports only the standard library and shared itself (decision K-2)
  V-6  bpy, bmesh and mathutils only under integrations/blender/addon/
  V-7  no secret literals (decision K-3)
  V-8  KYRON Web (M2 step 1): webui imports only itself, eren.core, shared, the log manager and the standard
       library; it starts no programs; only webui/server.py may use the network; no other layer imports webui

Files are parsed with ast and never imported or executed. Standard library only.
Exit codes: 0 no findings, 1 findings, 2 usage or internal error.

Not checked: dynamic imports, ctypes, network use hidden in another module (such as logging.handlers),
the finer D11 adapter rules, D15/D16, main.py.
tests/ and tools/ are exempt from V-2 to V-6 and V-8, not from V-7.
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from dataclasses import dataclass
from pathlib import Path

LAYERS = ("desktop", "eren", "integrations", "shared", "webui")

PACKAGES = (
    "desktop", "desktop/system", "desktop/ui", "desktop/workspaces", "desktop/mission_manager",
    "eren", "eren/core", "eren/brain", "eren/ai", "eren/conversation", "eren/memory", "eren/voice",
    "eren/vision", "eren/files", "eren/planning", "eren/execution", "eren/engines",
    "integrations", "integrations/blender", "integrations/obs", "integrations/godot",
    "integrations/video_editing", "integrations/ollama",
    "shared", "shared/configuration", "shared/contracts", "shared/storage",
    "webui",
)
PLAIN_FOLDERS = ("assets", "config", "tests", "tools", "docs")

FACADE_PREFIX = "eren.core"  # K-1: narrowed to the exact facade module by the first ER package specification
QT_MODULES = frozenset({"PyQt6", "PyQt5", "PySide6", "PySide2"})
BLENDER_MODULES = frozenset({"bpy", "bmesh", "mathutils"})
BLENDER_ADDON_DIR = "integrations/blender/addon/"

LOG_MANAGER = "desktop.system.log_manager"  # the one desktop module that webui may use
WEB_SERVER_FILE = "webui/server.py"
NETWORK_MODULES = frozenset({
    "_socket", "asyncio", "ftplib", "http", "imaplib", "nntplib", "poplib", "select", "selectors", "smtplib",
    "socket", "socketserver", "ssl", "telnetlib", "urllib", "wsgiref", "xmlrpc",
})
PROGRAM_MODULES = frozenset({"multiprocessing", "subprocess", "webbrowser"})

SKIP_DIRS = frozenset({".git", ".venv", "__pycache__"})
SCAN_SUFFIXES = frozenset({".py", ".json", ".toml", ".ini", ".cfg", ".yaml", ".yml", ".env", ".txt", ".md"})

# K-3 (a): names that must not receive a non-empty string literal
_SENSITIVE_NAME = re.compile(
    r"password|passwd|secret|token|api_?key|access_?key|private_?key|credential", re.IGNORECASE
)
# K-3 (b): known credential formats
_KNOWN_FORMATS = (
    ("private key block", re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----")),
    ("AWS access key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bghp_[A-Za-z0-9]{36}\b")),
    ("GitHub fine-grained token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}\b")),
    ("sk- API key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
)
_ALLOW_MARKER = re.compile(r"validator:\s*allow-secret-literal\s*(?:—|-{1,2}|:)\s*(\S.*)?$")


@dataclass(frozen=True, order=True)
class Finding:
    path: str
    line: int
    rule: str
    message: str

    def render(self) -> str:
        return f"{self.rule} {self.path}:{self.line} {self.message}"


def _walk(root: Path, suffixes: frozenset[str] | None = None):
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if path.is_file() and (suffixes is None or path.suffix.lower() in suffixes):
            yield path, rel.as_posix()


def check_folders(root: Path) -> list[Finding]:
    findings = []
    for folder in PACKAGES:
        if not (root / folder).is_dir():
            findings.append(Finding(folder, 0, "V-1", f"required folder missing: {folder}/"))
        elif not (root / folder / "__init__.py").is_file():
            findings.append(Finding(folder, 0, "V-1", f"package marker missing: {folder}/__init__.py"))
    for folder in PLAIN_FOLDERS:
        if not (root / folder).is_dir():
            findings.append(Finding(folder, 0, "V-1", f"required folder missing: {folder}/"))
    return findings


def _module_name(rel: str) -> tuple[str, bool]:
    parts = rel[:-3].split("/")
    is_package = parts[-1] == "__init__"
    if is_package:
        parts = parts[:-1]
    return ".".join(parts), is_package


def _import_targets(tree: ast.AST, rel: str):
    """Yield (line, absolute dotted target) for every import in the module."""
    module, is_package = _module_name(rel)
    package_parts = module.split(".") if is_package else module.split(".")[:-1]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                up = node.level - 1
                if up > len(package_parts):
                    yield node.lineno, None
                    continue
                base_parts = package_parts[: len(package_parts) - up]
                base = ".".join(base_parts + ([node.module] if node.module else []))
            else:
                base = node.module or ""
            for alias in node.names:
                yield node.lineno, base if alias.name == "*" else f"{base}.{alias.name}"


def _is_or_below(target: str, module: str) -> bool:
    return target == module or target.startswith(module + ".")


def _webui_problem(target: str, rel: str) -> str | None:
    """Return why the file ``rel`` of webui may not import ``target`` (V-8), or ``None`` if it may."""
    top = target.split(".")[0]
    if top in PROGRAM_MODULES:
        return "webui starts no programs"
    if top in NETWORK_MODULES:
        return None if rel == WEB_SERVER_FILE else f"only {WEB_SERVER_FILE} may use the network"
    if top in ("webui", "shared") or top in sys.stdlib_module_names:
        return None
    if _is_or_below(target, FACADE_PREFIX) or _is_or_below(target, LOG_MANAGER):
        return None
    return f"only webui, shared, {FACADE_PREFIX}, {LOG_MANAGER} and the standard library are allowed"


def check_imports(root: Path) -> list[Finding]:
    findings = []
    stdlib = set(sys.stdlib_module_names)
    for layer in LAYERS:
        if not (root / layer).is_dir():
            continue
        for path, rel in _walk(root / layer, frozenset({".py"})):
            rel = f"{layer}/{rel}"
            try:
                tree = ast.parse(path.read_bytes(), filename=rel)
            except (SyntaxError, ValueError) as exc:
                findings.append(Finding(rel, getattr(exc, "lineno", 0) or 0, "V-0", f"cannot parse: {exc}"))
                continue
            for line, target in _import_targets(tree, rel):
                if target is None:
                    findings.append(Finding(rel, line, "V-0", "relative import beyond the top-level package"))
                    continue
                top = target.split(".")[0]
                if top in BLENDER_MODULES and not rel.startswith(BLENDER_ADDON_DIR):
                    findings.append(Finding(rel, line, "V-6", f"{top} imported outside {BLENDER_ADDON_DIR}"))
                if top == "webui" and layer in ("desktop", "eren", "integrations"):  # V-5 covers shared
                    findings.append(Finding(rel, line, "V-8", f"{layer} imports {target}; no other layer may import webui"))
                if layer == "desktop":
                    if top == "eren" and not (target == FACADE_PREFIX or target.startswith(FACADE_PREFIX + ".")):
                        findings.append(Finding(rel, line, "V-2", f"desktop imports {target}; only {FACADE_PREFIX} (facade) is allowed"))
                    if top == "integrations":
                        findings.append(Finding(rel, line, "V-2", f"desktop imports {target}; integrations is not allowed"))
                elif layer == "eren":
                    if top == "desktop":
                        findings.append(Finding(rel, line, "V-3", f"eren imports {target}; desktop is not allowed"))
                    if top in QT_MODULES:
                        findings.append(Finding(rel, line, "V-3", f"eren imports {target}; Qt is not allowed"))
                elif layer == "integrations":
                    if top in ("desktop", "eren"):
                        findings.append(Finding(rel, line, "V-4", f"integrations imports {target}; only shared is allowed"))
                elif layer == "shared":
                    if top != "shared" and top not in stdlib:
                        findings.append(Finding(rel, line, "V-5", f"shared imports {target}; only the standard library is allowed"))
                elif layer == "webui":
                    problem = _webui_problem(target, rel)
                    if problem is not None:
                        findings.append(Finding(rel, line, "V-8", f"webui imports {target}; {problem}"))
    return findings


def _sensitive_target_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _is_literal(node: ast.AST | None) -> bool:
    return isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value != ""


def _named_literals(tree: ast.AST):
    """Yield (line, name) where a non-empty string literal is bound to a sensitive-looking name."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and _is_literal(node.value):
            for target in node.targets:
                name = _sensitive_target_name(target)
                if name and _SENSITIVE_NAME.search(name):
                    yield node.lineno, name
        elif isinstance(node, ast.AnnAssign) and _is_literal(node.value):
            name = _sensitive_target_name(node.target)
            if name and _SENSITIVE_NAME.search(name):
                yield node.lineno, name
        elif isinstance(node, ast.keyword) and node.arg and _is_literal(node.value):
            if _SENSITIVE_NAME.search(node.arg):
                yield node.value.lineno, node.arg
        elif isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                if key is not None and _is_literal(key) and _is_literal(value) and _SENSITIVE_NAME.search(key.value):
                    yield value.lineno, key.value


def check_secrets(root: Path) -> tuple[list[Finding], list[str]]:
    findings, allowed = [], []
    for path, rel in _walk(root, SCAN_SUFFIXES):
        data = path.read_bytes()
        text = data.decode("utf-8", errors="replace")
        lines = text.splitlines()
        hits = []
        if path.suffix.lower() == ".py":
            try:
                tree = ast.parse(data, filename=rel)
            except (SyntaxError, ValueError):
                tree = None  # parse failures in layer folders are reported as V-0 by check_imports
            if tree is not None:
                hits += [(line, f"string literal assigned to '{name}'") for line, name in _named_literals(tree)]
        for number, line_text in enumerate(lines, start=1):
            for label, pattern in _KNOWN_FORMATS:
                if pattern.search(line_text):
                    hits.append((number, f"looks like a {label}"))
        for line, message in sorted(set(hits)):
            source_line = lines[line - 1] if 0 < line <= len(lines) else ""
            marker = _ALLOW_MARKER.search(source_line)
            if marker and marker.group(1):
                allowed.append(f"V-7-ALLOWED {rel}:{line} {message}; reason: {marker.group(1).strip()}")
            elif marker:
                findings.append(Finding(rel, line, "V-7", f"{message}; allow marker has no reason"))
            else:
                findings.append(Finding(rel, line, "V-7", message))
    return findings, allowed


def validate(root: Path) -> tuple[list[Finding], list[str]]:
    secret_findings, allowed = check_secrets(root)
    findings = sorted(set(check_folders(root) + check_imports(root) + secret_findings))
    return findings, sorted(allowed)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KYRON_UNIFIED architecture validator")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent,
                        help="repository root (default: the repository containing this script)")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if not root.is_dir():
        print(f"error: root is not a folder: {root}", file=sys.stderr)
        return 2
    try:
        findings, allowed = validate(root)
    except Exception as exc:  # internal error: report, never pass silently
        print(f"error: validator failed: {exc!r}", file=sys.stderr)
        return 2
    for finding in findings:
        print(finding.render())
    for line in allowed:
        print(line)
    print(f"summary: {len(findings)} finding(s), {len(allowed)} allowed secret marker(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
