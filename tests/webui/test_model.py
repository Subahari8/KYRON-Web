"""KYRON Web V1, M4: the complete program with a model, against the Ollama stand-in in its own process."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.webui.test_shutdown import HELPERS, in_console, log
from tests.webui.test_startup import passes

FAKE = HELPERS + r'''
from eren.ai import web
from tests.eren.ai.fake_ollama_server import FakeOllama, FakeServerFactory, wait_for
from tests.eren.ai.test_web_ai import BOTH, QUICK, chats
fake = FakeOllama(models=BOTH, listen=LISTEN)
factory = FakeServerFactory(fake)
web_composition.create_ai = lambda: web.create_web_ai(web.web_config(fake.base_url), server_factory=factory, **QUICK)
def is_now(core, state):
    return wait_for(lambda: core.eren.ai_status().state.value == state)
'''
RUNNING, ABSENT = FAKE.replace("LISTEN", "True"), FAKE.replace("LISTEN", "False")


@pytest.fixture
def runtime(tmp_path: Path) -> Path:
    return tmp_path / "runtime"


def test_kyron_starts_its_own_ollama_answers_and_takes_it_down_again(runtime):
    passes(ABSENT + r'''
from tests.eren.core.test_web_composition import ask
core = startup.start()
core.eren.talk(True)  # the user has chosen to talk with the AI (IX-4)
assert is_now(core, "ready") and factory.starts == 1
assert ask(core.eren, "tell me something nice").message == "hi"
report = core.stop()
assert report.eren_finished and report.failures == () and factory.live == 0
fake.stop()
everything_released()''', runtime)
    text = log(runtime)
    assert "something nice" not in text and "ERROR" not in text


def test_an_independent_ollama_and_its_models_survive_the_stop(runtime):
    passes(RUNNING + r'''
from tests.eren.core.test_web_composition import ask
fake.loaded["another:1b"] = "24h"
core = startup.start()
core.eren.talk(True)  # the user has chosen to talk with the AI (IX-4)
assert is_now(core, "available") and ask(core.eren, "tell me something nice").message == "hi" and is_now(core, "ready")
report = core.stop()
assert report.eren_finished and factory.starts == 0 and set(fake.loaded) == {"another:1b", web.CHAT_MODEL}
assert fake.generates() == []
fake.stop()
everything_released()''', runtime)


@pytest.mark.parametrize("own", [True, False])
def test_the_stop_during_an_answer_is_quick_and_controlled(runtime, own):
    passes((ABSENT if own else RUNNING) + f"own = {own}" + r'''
core = startup.start()
core.eren.talk(True)  # the user has chosen to talk with the AI (IX-4)
assert is_now(core, "ready" if own else "available")
fake.chat_gate = threading.Event()
core.eren.submit(ErenRequest("tell me a long story"))
assert wait_for(lambda: len(chats(fake)) == 1)
began = time.monotonic()
report = core.stop()
assert report.eren_finished and report.failures == () and time.monotonic() - began < 4, report
assert factory.live == 0 and (own or factory.terminations == 0)
fake.stop()
everything_released()''', runtime)


def test_the_window_says_how_the_model_is_and_never_ready_too_early(runtime):
    result = in_console(ABSENT + r'''
def later(core):
    assert is_now(core, "ready")
    press(signal.CTRL_C_EVENT, after=0.5)
when_started(later)
command()''', runtime)
    lines = result.stdout.splitlines()
    assert result.returncode == 0 and lines[0] == "KYRON core ready.", result.stdout + result.stderr
    assert "AI model: ready." in lines and lines[-1] == "KYRON Web stopped."


def test_without_a_model_the_window_says_why_and_kyron_goes_on(runtime):
    result = in_console(ABSENT + r'''
factory.installed = False
def later(core):
    assert is_now(core, "not_installed")
    press(signal.CTRL_C_EVENT, after=0.5)
when_started(later)
command()''', runtime)
    assert result.returncode == 0 and "AI model: unavailable (" in result.stdout, result.stdout + result.stderr
    assert "AI model: ready" not in result.stdout
