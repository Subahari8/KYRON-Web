"""AI-011 runtime tests (specification v0.1.5 §5.1): fake Ollama HTTP servers on free local ports and a
fake owned-server factory. Never port 11434, never ollama.exe. Limits are scaled down where a test needs
them to expire (the behaviour, not the numbers, is under test; the defaults are checked separately).
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Iterator
from urllib.request import ProxyHandler, build_opener

# The real urlopen machinery, captured before the suite guard replaces urlopen; no proxies (the proxy lookup
# would read the registry, which the suite forbids). It only ever reaches a fake server on a free port.
REAL_URLOPEN = build_opener(ProxyHandler({})).open

import pytest

from eren.ai import runtime as runtime_module
from eren.ai.config import AIConfig
from eren.ai.ollama_provider import OllamaProvider, OllamaRuntimeApi, RawHttpClient
from eren.ai.provider import ChatStatus, Message
from eren.ai.runtime import (
    AIRuntime,
    RuntimeState,
    RuntimeStatus,
    STILL_STARTING,
    WORKER_NAME,
)
from eren.ai.service import AIService
from integrations.ollama.server import OllamaStartError
from tests.eren.ai.fake_ollama_server import MODEL, FakeOllama, FakeServerFactory, stop_all, wait_for

MESSAGES = [Message("user", "hello")]


def provider(config: AIConfig) -> OllamaProvider:
    """The real AI-010 provider, reaching only a fake server on a free local port (never 11434)."""
    assert not config.base_url.endswith(":11434")
    return OllamaProvider(config.base_url, urlopen=REAL_URLOPEN)


@pytest.fixture
def made() -> Iterator[list]:
    things: list = []
    yield things
    fakes = [thing for thing in things if isinstance(thing, FakeOllama)]
    stop_all([thing for thing in things if isinstance(thing, (AIRuntime, FakeOllama))] + fakes)  # the runtime hides an
    # error of its stand-in, so each one is asked again at the end


def make(made: list, *, listen: bool, factory: FakeServerFactory | None = None, ai_timeout: float | None = None,
         spy: list | None = None, **limits: float) -> tuple[AIRuntime, FakeOllama, FakeServerFactory]:
    fake = FakeOllama(listen=listen)
    made.append(fake)
    factory = factory if factory is not None else FakeServerFactory(fake)
    factory.ollama = fake
    cfg = AIConfig(base_url=fake.base_url) if ai_timeout is None else AIConfig(base_url=fake.base_url,
                                                                                timeout_seconds=ai_timeout)

    def api(conf: AIConfig, slot):  # type: ignore[no-untyped-def]
        real = OllamaRuntimeApi(RawHttpClient(conf.base_url, slot))
        return _Spy(real, spy) if spy is not None else real

    rt = AIRuntime(config_loader=lambda: cfg, server_factory=factory, api_factory=api, **limits)
    made.append(rt)
    fake.visible = lambda: rt._visible  # noqa: SLF001 - record visibility with each request
    return rt, fake, factory


class _Spy:
    def __init__(self, real: OllamaRuntimeApi, log: list) -> None:
        self._real, self._log = real, log

    def __getattr__(self, name: str):  # type: ignore[no-untyped-def]
        attr = getattr(self._real, name)

        def call(*args, **kwargs):  # type: ignore[no-untyped-def]
            self._log.append((name, args, kwargs, threading.current_thread().name))
            return attr(*args, **kwargs)
        return call


def state(rt: AIRuntime) -> RuntimeState:
    return rt.status().state


# -- T-01 / T-18 worker ------------------------------------------------------------------------------------------

def test_t01_t18_one_worker_off_the_main_thread_and_start_returns_at_once(made) -> None:
    spy: list = []
    rt, fake, _ = make(made, listen=True, spy=spy)
    fake.start()
    began = time.perf_counter()
    rt.start()
    rt.start()  # a second call does nothing
    assert time.perf_counter() - began < 0.05
    assert wait_for(lambda: state(rt) is RuntimeState.AVAILABLE)
    assert [t.name for t in threading.enumerate()].count(WORKER_NAME) == 1
    assert spy and all(thread == WORKER_NAME for *_, thread in spy)


def test_t18_rechecks_are_coalesced_and_never_block(made) -> None:
    rt, fake, factory = make(made, listen=False)
    factory.installed = False
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.NOT_INSTALLED)
    began = time.perf_counter()
    for _ in range(10):
        rt.request_recheck()
    assert time.perf_counter() - began < 0.05
    assert rt._queue.qsize() <= 1  # noqa: SLF001


# -- T-03 identification ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("setup", ["status", "json", "html", "empty", "closed"])
def test_t03_another_service_is_port_taken_and_nothing_starts(made, setup: str) -> None:
    rt, fake, factory = make(made, listen=True)
    if setup == "status":
        fake.version_status = 500
    elif setup == "json":
        fake.version_body = {"name": "something else"}
    elif setup == "html":
        fake.raw_version_reply = b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nConnection: close\r\n\r\n<html></html>"
    elif setup == "empty":
        fake.version_body = {"version": ""}
    else:
        fake.raw_version_reply = b""
    fake.start()
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.PORT_TAKEN)
    assert factory.starts == 0


# -- T-04 / T-29 external server (E1) -----------------------------------------------------------------------------

def test_t04_t29_external_server_available_no_preload_never_ended_unloaded_once_at_exit(made) -> None:
    rt, fake, factory = make(made, listen=True)
    fake.start()
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.AVAILABLE)
    assert rt.status().external and factory.starts == 0
    assert set(fake.paths()) <= {"/api/version", "/api/tags"}  # no load, no /api/ps, no keep-alive (E1)
    rt.stop()
    unloads = [b for b in fake.generates() if b.get("keep_alive") == 0]
    assert len(unloads) == 1 and unloads[0]["model"] == MODEL
    assert "/api/ps" in fake.paths() and factory.terminations == 0 and state(rt) is RuntimeState.STOPPED


def test_t29_first_chat_loads_with_5m_then_keep_sets_minus1_only_while_visible(made) -> None:
    rt, fake, _ = make(made, listen=True)
    fake.start()
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.AVAILABLE)
    service = AIService(provider, lambda: AIConfig(base_url=fake.base_url), runtime=rt)
    rt.set_visible(False)
    answer = service.chat("chat", MESSAGES)
    assert answer.ok and fake.requests[-1][2]["keep_alive"] == "5m"
    time.sleep(0.2)
    assert not [b for b in fake.generates() if b.get("keep_alive") == -1]  # KEEP deferred while hidden
    rt.set_visible(True)
    assert wait_for(lambda: state(rt) is RuntimeState.READY)
    keep = [r for r in fake.requests if r[1] == "/api/generate" and r[2].get("keep_alive") == -1]
    assert keep and all(visible for *_, visible in keep) and rt.status().external


# -- T-05 start -------------------------------------------------------------------------------------------------

def test_t05_absent_starts_exactly_once_then_loads_to_ready(made) -> None:
    spy: list = []
    rt, fake, factory = make(made, listen=False, spy=spy)
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.READY)
    assert factory.starts == 1 and not rt.status().external


def test_t05_not_installed_and_non_local_host_never_start(made, monkeypatch) -> None:
    rt, _, factory = make(made, listen=False)
    factory.installed = False
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.NOT_INSTALLED) and factory.starts == 0
    monkeypatch.setenv("OLLAMA_HOST", "0.0.0.0:11434")
    rt2, _, factory2 = make(made, listen=False)
    rt2.start()
    assert wait_for(lambda: state(rt2) is RuntimeState.FAILED_HOST) and factory2.starts == 0


def test_t05_start_error_is_failed_start(made) -> None:
    rt, _, factory = make(made, listen=False)
    factory.start_error = OllamaStartError("JobAssignFailed")
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.FAILED_START)


# -- T-08 ownership ----------------------------------------------------------------------------------------------

def test_t08_own_process_gone_before_answer_means_external_and_job_closed(made) -> None:
    rt, fake, factory = make(made, listen=False)
    factory.dies = True  # our process ends at once; the fake still answers (another Ollama took the port)
    rt.start()
    assert wait_for(lambda: state(rt) in (RuntimeState.AVAILABLE, RuntimeState.FAILED_START))
    if state(rt) is RuntimeState.AVAILABLE:
        assert rt.status().external
    assert factory.terminations >= 1


# -- T-09 / T-12 limits ------------------------------------------------------------------------------------------

def test_t09_silent_server_fails_at_the_availability_limit_and_never_starts_twice(made) -> None:
    rt, fake, factory = make(made, listen=False, availability_limit=0.4, wait_step=0.05, request_limit=0.1)
    factory.serve = False  # "started" but never answers
    began = time.monotonic()
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.FAILED_START, 5)
    assert 0.35 <= time.monotonic() - began < 3 and factory.starts == 1 and factory.terminations == 1


def test_t09_hidden_time_is_not_counted(made) -> None:
    rt, fake, factory = make(made, listen=False, availability_limit=0.5, wait_step=0.05, request_limit=0.1)
    factory.serve = False
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.STARTING)
    rt.set_visible(False)
    assert wait_for(lambda: state(rt) is RuntimeState.DEFERRED)
    time.sleep(1.0)  # longer than the whole limit, while hidden
    assert state(rt) is RuntimeState.DEFERRED and factory.starts == 1


def test_t12_scaled_limits_run_on_separate_clocks(made) -> None:
    # 0.6 s of the 0.9 s availability wait, then 0.7 s of the 1.2 s loading limit: 1.3 s in all, more than
    # either limit, so READY shows that each limit runs on its own clock (FR-RM-07, FR-RM-09).
    rt, fake, factory = make(made, listen=False, availability_limit=0.9, load_limit=1.2, wait_step=0.05)
    gate = threading.Event()
    factory.start_gate = gate
    threading.Timer(0.6, gate.set).start()
    fake.load_delay = 0.7
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.READY, 5)


# -- T-10 / T-11 model --------------------------------------------------------------------------------------------

def test_t10_model_missing_never_downloads(made) -> None:
    rt, fake, _ = make(made, listen=True)
    fake.models = ["other:1b"]
    fake.start()
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.MODEL_MISSING)
    assert not [p for p in fake.paths() if p in ("/api/pull", "/api/push", "/api/create", "/api/copy", "/api/delete")]
    assert "ollama pull " + MODEL in rt.status().text


def test_t11_load_order_5m_then_ps_then_minus1_then_ready(made) -> None:
    rt, fake, _ = make(made, listen=False)
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.READY)
    after_tags = fake.paths()[fake.paths().index("/api/tags", 2):]
    assert after_tags[:4] == ["/api/tags", "/api/generate", "/api/ps", "/api/generate"]
    keeps = [b["keep_alive"] for b in fake.generates()]
    assert keeps[:2] == ["5m", -1]


def test_t11_failed_load_and_load_timeout(made) -> None:
    rt, fake, _ = make(made, listen=False)
    fake.load_ok = False
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.FAILED_LOAD)
    rt2, fake2, _ = make(made, listen=False, load_limit=0.3)
    fake2.load_delay = 1.0
    rt2.start()
    assert wait_for(lambda: state(rt2) is RuntimeState.LOAD_TIMEOUT, 5)


def test_t11_ai_json_timeout_300_does_not_change_the_60_s_loading_limit(made) -> None:
    spy: list = []
    rt, fake, _ = make(made, listen=False, ai_timeout=300, spy=spy)
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.READY)
    load_timeouts = [args[2] for name, args, _, _ in spy if name == "load"]
    assert load_timeouts and all(t <= runtime_module.LOAD_LIMIT for t in load_timeouts)
    assert runtime_module.LOAD_LIMIT == 60.0 and runtime_module.AVAILABILITY_LIMIT == 90.0
    assert runtime_module.CLEANUP_LIMIT == 3.0 and runtime_module.TERMINATE_LIMIT == 2.0


# -- T-13 keep-alive per task / T-15 chats never wait --------------------------------------------------------------

def test_t13_keep_alive_minus1_on_chat_when_ready_none_for_code(made) -> None:
    rt, fake, _ = make(made, listen=False)
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.READY)
    service = AIService(provider, lambda: AIConfig(base_url=fake.base_url), runtime=rt)
    assert service.chat("chat", MESSAGES).ok
    assert fake.requests[-1][2]["keep_alive"] == -1
    service.chat("code", MESSAGES)
    assert "keep_alive" not in fake.requests[-1][2]
    loads = {b["model"] for b in fake.generates() if b.get("keep_alive") not in (0,)}
    assert loads == {MODEL}


def test_t15_chat_during_preparation_is_refused_at_once(made) -> None:
    rt, fake, _ = make(made, listen=False)
    fake.load_gate = threading.Event()
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.LOADING)
    service = AIService(provider, lambda: AIConfig(base_url=fake.base_url), runtime=rt)
    began = time.perf_counter()
    answer = service.chat("chat", MESSAGES)
    assert time.perf_counter() - began < 0.05
    assert answer.text == STILL_STARTING and answer.reply.status is ChatStatus.UNAVAILABLE
    fake.load_gate.set()


def test_t15_failure_state_gives_its_text_and_one_recheck(made) -> None:
    rt, fake, factory = make(made, listen=False)
    factory.installed = False
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.NOT_INSTALLED)
    service = AIService(provider, lambda: AIConfig(base_url=fake.base_url), runtime=rt)
    answer = service.chat("chat", MESSAGES)
    assert answer.text == RuntimeStatus(RuntimeState.NOT_INSTALLED, MODEL).text


# -- T-16 / T-17 after READY --------------------------------------------------------------------------------------

def test_t16_hide_and_show_after_ready_do_nothing(made) -> None:
    rt, fake, factory = make(made, listen=False)
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.READY)
    count = len(fake.requests)
    for _ in range(20):
        rt.set_visible(False)
        rt.set_visible(True)
    time.sleep(0.3)
    assert len(fake.requests) == count and factory.terminations == 0 and state(rt) is RuntimeState.READY


def test_t17_later_unavailability_stops_running_and_never_restarts(made) -> None:
    rt, fake, factory = make(made, listen=False)
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.READY)
    fake.stop()  # Ollama goes away
    factory.dies = True
    service = AIService(provider, lambda: AIConfig(base_url=fake.base_url), runtime=rt)
    service.chat("chat", MESSAGES)
    assert wait_for(lambda: state(rt) is RuntimeState.STOPPED_RUNNING)
    time.sleep(0.3)
    assert factory.starts == 1 and factory.terminations == 1  # owned job closed; no restart


def test_t17_recheck_finds_a_user_started_ollama_as_external(made) -> None:
    rt, fake, factory = make(made, listen=False)
    factory.installed = False
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.NOT_INSTALLED)
    fake.start()  # the user starts Ollama themself
    rt.request_recheck()
    assert wait_for(lambda: state(rt) is RuntimeState.AVAILABLE) and rt.status().external and factory.starts == 0


# -- T-19 / T-20 exit -------------------------------------------------------------------------------------------

def test_t19_exit_unloads_confirmed_then_ends_the_owned_tree(made, caplog) -> None:
    caplog.set_level(logging.INFO)
    rt, fake, factory = make(made, listen=False)
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.READY)
    began = time.monotonic()
    rt.stop()
    assert time.monotonic() - began <= 3.2
    assert [b for b in fake.generates() if b.get("keep_alive") == 0] and factory.terminations == 1
    assert "model unload confirmed" in caplog.text


def test_t19_unresponsive_server_is_not_confirmed_and_bounded(made, caplog) -> None:
    caplog.set_level(logging.INFO)
    rt, fake, factory = make(made, listen=False)
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.READY)
    fake.hang_all = True
    began = time.monotonic()
    rt.stop()
    assert time.monotonic() - began <= 3.3
    assert "not confirmed" in caplog.text and "unload confirmed" not in caplog.text and factory.terminations == 1


def test_t20_exit_during_loading_abandons_and_ends_within_the_limit(made) -> None:
    rt, fake, factory = make(made, listen=False)
    fake.load_gate = threading.Event()
    rt.start()
    assert wait_for(lambda: "/api/generate" in fake.paths())  # the load is in flight
    began = time.monotonic()
    rt.stop()
    assert time.monotonic() - began <= 3.2 and factory.terminations == 1
    assert fake.generates()[0]["keep_alive"] == "5m" and factory.starts == 1
    fake.load_gate.set()


# -- T-22 logs ----------------------------------------------------------------------------------------------------

def test_t22_logs_hold_no_paths_prompts_or_replies(made, caplog) -> None:
    caplog.set_level(logging.DEBUG)
    rt, fake, _ = make(made, listen=False)
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.READY)
    service = AIService(provider, lambda: AIConfig(base_url=fake.base_url), runtime=rt)
    service.chat("chat", [Message("user", "my secret plan xyz")])
    rt.stop()
    text = caplog.text
    assert "secret plan xyz" not in text and "\\" not in text and "/api/" not in text and "AppData" not in text


# -- T-23 / T-24 / T-28 / T-30 visibility ------------------------------------------------------------------------

@pytest.mark.parametrize("phase", ["checking", "starting", "loading"])
def test_t23_hide_stops_all_requests_and_defers(made, phase: str) -> None:
    rt, fake, factory = make(made, listen=False, request_limit=0.5, wait_step=0.05)
    if phase == "checking":
        fake.start()
        fake.hang_all = True
    elif phase == "starting":
        factory.serve = False
    else:
        fake.load_gate = threading.Event()
    rt.start()
    target = {"checking": RuntimeState.CHECKING, "starting": RuntimeState.STARTING, "loading": RuntimeState.LOADING}
    assert wait_for(lambda: state(rt) is target[phase])
    time.sleep(0.1)
    began = time.perf_counter()
    rt.set_visible(False)
    assert time.perf_counter() - began < 0.05  # non-blocking (Q-C4)
    assert wait_for(lambda: state(rt) is RuntimeState.DEFERRED, 2)
    seen = len(fake.requests)
    time.sleep(0.4)
    assert len(fake.requests) == seen and not fake.paths(only_hidden=True)[1:]
    if phase != "checking":
        assert factory.terminations == 1  # owned preparation ended (FR-RM-28)
    if fake.load_gate is not None:
        fake.load_gate.set()
    fake.hang_all = False


def test_t24_t28_resume_starts_one_replacement_then_loads(made) -> None:
    rt, fake, factory = make(made, listen=False, wait_step=0.05)
    fake.load_gate = threading.Event()
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.LOADING)
    rt.set_visible(False)
    assert wait_for(lambda: state(rt) is RuntimeState.DEFERRED and factory.terminations == 1)
    fake.load_gate.set()
    fake.load_gate = None
    rt.set_visible(True)
    assert wait_for(lambda: state(rt) is RuntimeState.READY)
    assert factory.starts == 2 and factory.max_live == 1


def test_t28_five_hides_during_preparation_then_none_after_ready(made) -> None:
    rt, fake, factory = make(made, listen=False, wait_step=0.05)
    fake.load_gate = threading.Event()
    rt.start()
    for _ in range(5):
        assert wait_for(lambda: state(rt) is RuntimeState.LOADING)
        rt.set_visible(False)
        assert wait_for(lambda: state(rt) is RuntimeState.DEFERRED)
        rt.set_visible(True)
    fake.load_gate.set()
    fake.load_gate = None
    assert wait_for(lambda: state(rt) is RuntimeState.READY)
    assert factory.starts == 6 and factory.terminations == 5 and factory.max_live == 1
    for _ in range(3):
        rt.set_visible(False)
        rt.set_visible(True)
    rt.request_recheck()
    time.sleep(0.3)
    assert factory.starts == 6


def test_t30_hide_during_the_start_call_terminates_before_any_request(made) -> None:
    rt, fake, factory = make(made, listen=False, wait_step=0.05)
    factory.start_gate = threading.Event()
    rt.start()
    assert wait_for(lambda: factory.starts == 1)
    rt.set_visible(False)
    factory.start_gate.set()
    assert wait_for(lambda: factory.terminations == 1 and state(rt) is RuntimeState.DEFERRED)
    assert not fake.paths(only_hidden=True)
    factory.start_gate = None
    rt.set_visible(True)
    assert wait_for(lambda: state(rt) is RuntimeState.READY) and factory.max_live == 1


# -- injected clock (T-09, T-12, T-24) ------------------------------------------------------------------------------

class ManualClock:
    """A clock the test moves; the runtime's limits count only what the test adds."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def spend_visible_wait(rt: AIRuntime, clock: ManualClock, down_to: float) -> None:
    """Move the clock one second at a time, each counted by the worker before the next."""
    while rt._wait_remaining > down_to:  # noqa: SLF001
        before = rt._wait_remaining  # noqa: SLF001
        clock.now += 1
        assert wait_for(lambda: rt._wait_remaining <= before - 1 + 1e-9, 2)  # noqa: SLF001


class TickingClock:
    """Every reading moves time on by ``tick`` seconds (simulates a long wait quickly)."""

    def __init__(self, tick: float) -> None:
        self.now, self.tick = 1000.0, tick

    def __call__(self) -> float:
        self.now += self.tick
        return self.now


def test_t09_injected_clock_silent_owned_server_fails_at_90_s_with_one_start(made) -> None:
    clock = TickingClock(0.5)
    rt, fake, factory = make(made, listen=False, clock=clock, wait_step=0.001)
    factory.serve = False
    began = clock.now
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.FAILED_START, 10)
    assert clock.now - began >= 90  # the default 90 s of counted waiting, simulated
    assert factory.starts == 1 and factory.terminations == 1


def test_t09_injected_clock_unanswering_port_is_not_responding_without_a_start(made) -> None:
    clock = TickingClock(0.5)
    rt, fake, factory = make(made, listen=True, clock=clock, wait_step=0.001, request_limit=0.02)
    fake.hang_all = True  # something listens but never answers: not refused, so KYRON never starts its own
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.NOT_RESPONDING, 20)
    assert factory.starts == 0
    fake.hang_all = False


def test_t09_t24_hidden_time_is_not_counted_and_resume_gets_a_new_wait(made) -> None:
    clock = ManualClock()
    rt, fake, factory = make(made, listen=False, clock=clock, wait_step=0.005)
    factory.serve = False
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.STARTING)
    spend_visible_wait(rt, clock, 30)  # 60 s of visible waiting
    rt.set_visible(False)
    assert wait_for(lambda: state(rt) is RuntimeState.DEFERRED and factory.terminations == 1)
    clock.now += 10_000  # hidden: not counted
    rt.set_visible(True)
    assert wait_for(lambda: state(rt) is RuntimeState.STARTING and factory.starts == 2)
    assert wait_for(lambda: rt._wait_remaining > 89)  # noqa: SLF001 - a new 90 s wait (FR-RM-07)
    assert state(rt) is RuntimeState.STARTING


def test_t12_injected_clock_89_s_availability_plus_50_s_loading_is_ready(made) -> None:
    clock = ManualClock()
    rt, fake, factory = make(made, listen=False, clock=clock, wait_step=0.005)
    factory.serve = False
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.STARTING)
    spend_visible_wait(rt, clock, 1.0)  # 89 s of the 90 s availability wait

    def fifty_seconds() -> None:
        clock.now += 50  # loading takes 50 s of its own 60 s

    fake.on_load = fifty_seconds
    fake.start()
    assert wait_for(lambda: state(rt) is RuntimeState.READY, 5)
    assert factory.starts == 1


# -- T-14 status texts ------------------------------------------------------------------------------------------

SECTION_2_6 = {  # specification v0.1.5 §2.6, verbatim, with <model> left as a placeholder
    RuntimeState.CHECKING: "EREN's AI: checking for Ollama…",
    RuntimeState.STARTING: "EREN's AI: starting Ollama…",
    RuntimeState.LOADING: "EREN's AI: loading <model>…",
    RuntimeState.AVAILABLE: "EREN's AI: ready (<model> loads with your first message, using an Ollama started outside KYRON)",
    RuntimeState.NOT_INSTALLED: "EREN's AI is not available: Ollama was not found in its default location.",
    RuntimeState.FAILED_HOST: "EREN's AI did not start Ollama, because Ollama is set to accept connections from other computers.",
    RuntimeState.PORT_TAKEN: "EREN's AI is not available: another program is using Ollama's port.",
    RuntimeState.FAILED_START: "EREN's AI could not start Ollama.",
    RuntimeState.NOT_RESPONDING: "EREN's AI is not available: Ollama did not respond in time.",
    RuntimeState.MODEL_MISSING: "EREN's AI is not available: the model <model> is not installed. Install it with: ollama pull <model>",
    RuntimeState.FAILED_LOAD: "EREN's AI could not load <model>.",
    RuntimeState.LOAD_TIMEOUT: "EREN's AI could not load <model> within 60 seconds.",
    RuntimeState.STOPPED_RUNNING: "EREN's AI is not available: Ollama has stopped. KYRON does not restart it.",
}


@pytest.mark.parametrize("model", ["llama3.2:3b", "qwen2.5:7b"])
def test_t14_status_texts_exactly_as_section_2_6(model: str) -> None:
    for state_, text in SECTION_2_6.items():
        assert RuntimeStatus(state_, model).text == text.replace("<model>", model)
    assert RuntimeStatus(RuntimeState.READY, model).text == f"EREN's AI: ready ({model})"
    assert RuntimeStatus(RuntimeState.READY, model, True).text == \
        f"EREN's AI: ready ({model}, using an Ollama started outside KYRON)"
    assert RuntimeStatus(RuntimeState.DEFERRED, model).text == ""  # hidden: nothing shown
    assert STILL_STARTING == "EREN's AI is still starting. Please try again in a moment."


def test_t14_a_different_chat_model_in_ai_json_appears_in_every_text(made, isolated_local_app_data) -> None:
    import json as _json
    from eren.ai.config import load_ai_config
    fake = FakeOllama(listen=True, models=("qwen2.5:7b",))
    made.append(fake)
    folder = isolated_local_app_data / "KYRON"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "ai.json").write_text(_json.dumps({"base_url": fake.base_url, "models": {"chat": "qwen2.5:7b"}}),
                                    encoding="utf-8")
    seen: list[str] = []

    class Watch:
        def on_ai_status(self, status: RuntimeStatus) -> None:
            seen.append(status.text)

    rt = AIRuntime(config_loader=load_ai_config, server_factory=FakeServerFactory(fake))
    made.append(rt)
    rt.add_observer(Watch())
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.AVAILABLE)
    shown = [t for t in seen if t]
    assert shown and all("llama3.2:3b" not in t for t in shown) and "qwen2.5:7b" in shown[-1]


def test_t15_chat_after_later_unavailability_gets_ai_010_text(made) -> None:
    from eren.ai.service import UNAVAILABLE_TEXT
    rt, fake, _ = make(made, listen=True)
    fake.start()
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.AVAILABLE)
    fake.stop()
    service = AIService(provider, lambda: AIConfig(base_url=fake.base_url), runtime=rt)
    assert service.chat("chat", MESSAGES).text == UNAVAILABLE_TEXT
    assert wait_for(lambda: state(rt) is RuntimeState.STOPPED_RUNNING)
    assert service.chat("chat", MESSAGES).text == UNAVAILABLE_TEXT


def test_t14_code_and_vision_requests_are_unchanged_by_the_runtime(made) -> None:
    rt, fake, factory = make(made, listen=False)
    factory.installed = False
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.NOT_INSTALLED)
    fake.start()
    service = AIService(provider, lambda: AIConfig(base_url=fake.base_url), runtime=rt)
    assert service.chat("code", MESSAGES).ok  # AI-010 path: no runtime gate, no keep_alive
    assert "keep_alive" not in fake.requests[-1][2]


# -- T-19 / T-20 exit, more cases ------------------------------------------------------------------------------------

def test_t19_exit_while_hidden_after_ready_still_unloads_confirmed(made, caplog) -> None:
    caplog.set_level(logging.INFO)
    rt, fake, factory = make(made, listen=False)
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.READY)
    rt.set_visible(False)
    rt.stop()
    assert "model unload confirmed" in caplog.text and factory.terminations == 1 and not fake.loaded


def test_t20_exit_during_an_external_first_chat_load_attempts_the_unload(made) -> None:
    rt, fake, factory = make(made, listen=True)
    fake.start()
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.AVAILABLE)
    fake.chat_gate = threading.Event()
    service = AIService(provider, lambda: AIConfig(base_url=fake.base_url), runtime=rt)
    chat = threading.Thread(target=service.chat, args=("chat", MESSAGES), daemon=True)
    chat.start()
    assert wait_for(lambda: "/api/chat" in fake.paths())
    began = time.monotonic()
    rt.stop()
    assert time.monotonic() - began <= 3.2
    chat_body = [b for _, p, b, _ in fake.requests if p == "/api/chat"][0]
    assert chat_body["keep_alive"] == "5m"
    assert [b for b in fake.generates() if b.get("keep_alive") == 0] and factory.terminations == 0
    fake.chat_gate.set()


def test_t01_facade_start_never_waits_for_a_hanging_ollama(made) -> None:
    from eren.core.facade import ErenFacade
    rt, fake, _ = make(made, listen=True)
    fake.hang_all = True
    fake.start()
    facade = ErenFacade(_handler(), runtime=rt)
    began = time.perf_counter()
    facade.start()
    assert time.perf_counter() - began < 0.05
    assert wait_for(lambda: state(rt) is RuntimeState.CHECKING)
    facade.stop()
    fake.hang_all = False


def _handler():  # type: ignore[no-untyped-def]
    from eren.brain.brain import Brain
    from eren.brain.knowledge import KnowledgeBase
    from eren.conversation.handler import RequestHandler
    return RequestHandler(Brain(KnowledgeBase()))


def test_t19_facade_stop_runs_runtime_cleanup_after_missions_and_files_and_before_the_session(made) -> None:
    from eren.core.facade import ErenFacade
    order: list[str] = []

    class Rec:
        def __init__(self, name: str) -> None:
            self.name = name

        def __getattr__(self, attr: str):  # type: ignore[no-untyped-def]
            def call(*args, **kwargs):  # type: ignore[no-untyped-def]
                if attr in ("stop", "clear"):
                    order.append(self.name)
                return None
            return call

    facade = ErenFacade(_handler(), missions=Rec("missions"), files=Rec("files"), session=Rec("session"),
                        runtime=Rec("runtime"))  # type: ignore[arg-type]
    facade.start()
    facade.stop()
    assert order == ["missions", "files", "runtime", "session"]


# -- T-23 release time ------------------------------------------------------------------------------------------

def test_t23_t31_hide_releases_the_workers_blocked_read_within_50_ms(made) -> None:
    rt, fake, _ = make(made, listen=False)
    fake.load_gate = threading.Event()
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.LOADING)
    time.sleep(0.1)  # the worker is blocked in the load's raw-socket read
    began = time.perf_counter()
    rt.set_visible(False)
    assert wait_for(lambda: state(rt) is RuntimeState.DEFERRED, 1)
    assert time.perf_counter() - began < 0.05
    fake.load_gate.set()


# -- Open Item A: the READY transition and a hide (FR-RM-28, AC-7) -------------------------------------------------

class _HideAfterKeepAlive:
    """The real runtime API, except that right after the final keep-alive (``-1``) answer has been received, and
    before the runtime can move to READY, the window is hidden. This is the moment of the READY-transition race,
    made deterministic: the hide lands when no request is in flight, so closing the socket cannot catch it."""

    def __init__(self, real: OllamaRuntimeApi, hide) -> None:  # type: ignore[no-untyped-def]
        self._real, self._hide = real, hide
        self.fired = False

    def __getattr__(self, name: str):  # type: ignore[no-untyped-def]
        return getattr(self._real, name)

    def set_keep_alive(self, model: str, keep_alive, timeout: float) -> bool:  # type: ignore[no-untyped-def]
        accepted = self._real.set_keep_alive(model, keep_alive, timeout)
        if keep_alive == -1 and not self.fired:
            self.fired = True
            self._hide()
        return accepted


def test_item_a_hide_between_the_final_keep_alive_answer_and_ready_ends_the_owned_ollama(made) -> None:
    fake = FakeOllama(listen=False)
    made.append(fake)
    factory = FakeServerFactory(fake)
    seen: list[RuntimeStatus] = []
    holder: dict[str, _HideAfterKeepAlive] = {}

    def api(conf: AIConfig, slot):  # type: ignore[no-untyped-def]
        holder["api"] = _HideAfterKeepAlive(OllamaRuntimeApi(RawHttpClient(conf.base_url, slot)),
                                            lambda: rt.set_visible(False))
        return holder["api"]

    rt = AIRuntime(config_loader=lambda: AIConfig(base_url=fake.base_url), server_factory=factory, api_factory=api,
                   wait_step=0.05)
    made.append(rt)

    class Watch:
        def on_ai_status(self, status: RuntimeStatus) -> None:
            seen.append(status)

    rt.add_observer(Watch())
    rt.start()
    assert wait_for(lambda: holder.get("api") is not None and holder["api"].fired)
    # The hide belonged to preparation: the owned Ollama is ended and the runtime defers (FR-RM-28).
    assert wait_for(lambda: factory.terminations == 1 and state(rt) is RuntimeState.DEFERRED, 3)
    assert RuntimeState.READY not in [s.state for s in seen]  # READY was never reached while hidden (AC-7)
    assert factory.live == 0
    # Showing the window again starts the one replacement and reaches READY (O-1, FR-RM-28).
    rt.set_visible(True)
    assert wait_for(lambda: state(rt) is RuntimeState.READY)
    assert factory.starts == 2 and factory.max_live == 1


def test_item_a_hide_after_ready_keeps_ollama_and_the_model(made) -> None:
    rt, fake, factory = make(made, listen=False)

    class HideOnReady:
        def on_ai_status(self, status: RuntimeStatus) -> None:
            if status.state is RuntimeState.READY:
                rt.set_visible(False)  # the first possible moment after READY was decided

    rt.add_observer(HideOnReady())
    rt.start()
    assert wait_for(lambda: state(rt) is RuntimeState.READY and not rt._visible)  # noqa: SLF001
    time.sleep(0.3)
    assert state(rt) is RuntimeState.READY and factory.terminations == 0 and fake.loaded  # D-3, FR-RM-13
