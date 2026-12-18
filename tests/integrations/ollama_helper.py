"""Harmless stand-in for ``ollama serve`` in the AI-011 job tests (never Ollama, never port 11434).

Usage: ``python ollama_helper.py <pid_file> [<port>]``. Starts one child process
(a sleeping Python, like Ollama's ``llama-server``), writes "<own pid> <child pid>"
to ``pid_file``, then, with ``port``, answers like Ollama on 127.0.0.1:<port>
(loads never finish), and otherwise only sleeps. Ends only when ended.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    pid_file = Path(sys.argv[1])
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if len(sys.argv) > 2:
        sys.path.insert(0, str(REPO_ROOT))
        import threading

        from tests.eren.ai.fake_ollama_server import FakeOllama

        fake = FakeOllama(port=int(sys.argv[2]))
        fake.load_gate = threading.Event()  # loads never finish
    pid_file.write_text(f"{os.getpid()} {child.pid}", encoding="ascii")
    while True:
        time.sleep(1)


if __name__ == "__main__":
    main()
