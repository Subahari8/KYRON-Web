"""The local Qwen models for KYRON Web, on top of EREN's one Ollama manager (M4).

KYRON Desktop's parts are used and not changed: the manager (``runtime``), the provider and the service. What is
different here was decided for KYRON Web:

* two fixed models, one for conversation and one for coding tasks; no settings file can bring in another one, and
  nothing ever falls back to another one (MD-1 to MD-3)
* an Ollama that runs independently is left exactly as it is at the stop, **with its loaded models** (OL-9). While
  KYRON Web runs, it asks that Ollama to keep a model for a few minutes only, never for good
* a model of KYRON's own Ollama counts as ready only after it has really answered; with an independent Ollama
  nothing is loaded before the user's first message (O-2), and the first answer is the proof
* the status follows what is true: every few seconds the manager looks whether Ollama still answers and whether the
  conversation model is still loaded
* KYRON's own Ollama never holds both models at once; an independent one decides that itself
* in Gaming Mode KYRON's two models leave the video memory, also in an independent Ollama (MO-2, an exception to OL-9),
  and after an answer they leave it again at once
* a running answer can be stopped at once, because its connection is KYRON's own to close; Ollama then ends the work

Texts of the conversation are never logged.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any

from eren.ai.config import AIConfig
from eren.ai.ollama_provider import (
    IDENT_NO_ANSWER,
    IDENT_OLLAMA,
    OllamaProvider,
    OllamaRuntimeApi,
    RawHttpClient,
    RequestAbandoned,
    SocketSlot,
)
from eren.ai.provider import ChatReply, ChatStatus, Message
from eren.ai.runtime import (
    FAILURES,
    KEEP_LOADED,
    PREPARING,
    STAGED_KEEP_ALIVE,
    STILL_STARTING,
    AIRuntime,
    RuntimeState,
    RuntimeStatus,
)
from eren.ai.service import MODEL_MISSING_TEXT, UNAVAILABLE_TEXT, AIAnswer, AIService, refusal_text
from eren.ai.skills import Skill
from eren.conversation.coding import is_coding_request, is_follow_up

_LOGGER = logging.getLogger(__name__)

CHAT_MODEL, CODE_MODEL = "qwen3.5:4b-q4_K_M", "qwen2.5-coder:7b"
ANSWER_SECONDS = 240.0  # for one answer; the first one may have to load the model from the disk
LOAD_SECONDS = 180.0  # measured on the Owner's computer: 81 s for the first load after Windows has started
CONTEXT = 8192  # tokens: the session's 12,000 characters, the message and the answer; always the same number,
# because Ollama loads a model again when it changes
WATCH_SECONDS = 5.0
WATCH_NAME = "eren-ai-watch"
FREE_SECONDS, FREE_PAUSE = 12.0, 0.1  # until an unloaded model has really left the video memory
FREE_LIMIT = 4.0  # for one request meanwhile: Ollama may not answer for some seconds while it unloads
CANCELLED = "I stopped this answer."
LOAD_TIMEOUT_TEXT = "EREN's AI could not load {model} within {seconds:.0f} seconds."
CODE_MISSING = "coding model {model} is not installed"

CODE = Skill(
    name="code",
    task="code",
    system_prompt=(
        "You are EREN, the assistant inside KYRON, a personal application on the user's own computer. "
        "Help with programming and technical questions. Give correct, complete code with a short explanation. "
        "If something is unclear or you are not sure, say so instead of guessing. "
        "You cannot run code, open applications or change files, and never claim that you did."
    ),
)


def web_config(base_url: str = "http://127.0.0.1:11434") -> AIConfig:
    """Return the one configuration of KYRON Web."""
    return AIConfig(base_url=base_url, models={"chat": CHAT_MODEL, "code": CODE_MODEL}, timeout_seconds=ANSWER_SECONDS)


@dataclass(frozen=True)
class WebStatus(RuntimeStatus):
    """The manager's status, with KYRON Web's own limit in its text."""

    notice: str = ""  # something that is missing although conversation works

    @property
    def text(self) -> str:
        """What is wrong, or what is happening."""
        if self.state is RuntimeState.LOAD_TIMEOUT:
            return LOAD_TIMEOUT_TEXT.format(model=self.model, seconds=LOAD_SECONDS)
        return super().text


class Freed(str, Enum):
    """What became of KYRON's models in the video memory."""

    DONE = "done"
    NOTHING = "nothing"  # none was loaded
    NO_SERVICE = "no service"  # no Ollama answers
    FAILED = "failed"
    LATER = "later"  # the manager is still busy, for example with loading a model


class Freeing:
    """One request to free the video memory. ``how`` is final when ``done`` is set."""

    def __init__(self) -> None:
        self.done, self.how = threading.Event(), Freed.LATER


class WebApi(OllamaRuntimeApi):
    """The manager's requests. Every one that can load a model names the same context size."""

    def load(self, model: str, keep_alive: int | str, timeout: float) -> bool:
        status, data = self._generate(model, keep_alive, timeout)
        return status == 200 and data.get("done") is True and data.get("done_reason") == "load"

    def set_keep_alive(self, model: str, keep_alive: int | str, timeout: float) -> bool:
        status, data = self._generate(model, keep_alive, timeout)
        return status == 200 and data.get("done") is True

    def answers(self, model: str, timeout: float) -> bool:
        """Whether ``model`` really produces words now."""
        status, data = self._client.request("POST", "/api/chat", {
            "model": model, "messages": [{"role": "user", "content": "Say: ready"}], "stream": False, "think": False,
            "keep_alive": STAGED_KEEP_ALIVE, "options": {"num_ctx": CONTEXT, "num_predict": 8}}, timeout)
        message = data.get("message")
        return status == 200 and isinstance(message, dict) and bool(str(message.get("content") or "").strip())

    def _generate(self, model: str, keep_alive: int | str, timeout: float) -> tuple[int, dict[str, Any]]:
        return self._client.request("POST", "/api/generate", {
            "model": model, "keep_alive": keep_alive, "options": {"num_ctx": CONTEXT}}, timeout)


class WebProvider(OllamaProvider):
    """One chat over a connection that ``slot`` can close at any moment."""

    def __init__(self, base_url: str, slot: SocketSlot) -> None:
        super().__init__(base_url)
        self._client = RawHttpClient(base_url, slot)

    def _request_json(self, path: str, timeout: float, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        if payload is not None:  # without "think" the conversation model would first write long thoughts
            payload = {**payload, "think": False, "options": {"num_ctx": CONTEXT}}
        status, data = self._client.request("GET" if payload is None else "POST", path, payload, timeout)
        return data if status == 200 or "error" in data else {"error": f"HTTP {status}"}


class WebRuntime(AIRuntime):
    """EREN's Ollama manager with KYRON Web's rules."""

    def __init__(self, config: AIConfig, *, watch_seconds: float = WATCH_SECONDS, load_limit: float = LOAD_SECONDS,
                 **limits: Any) -> None:
        """Prepare the manager; nothing starts before ``start()``."""
        limits.setdefault("api_factory", lambda config, slot: WebApi(RawHttpClient(config.base_url, slot)))
        super().__init__(config_loader=lambda: config, load_limit=load_limit, **limits)
        self._watch_seconds = watch_seconds
        self._ended = threading.Event()
        self._watcher = threading.Thread(target=self._watch, name=WATCH_NAME, daemon=True)
        self._answering = False
        self._notice = ""
        self._sparing = False  # Gaming Mode: no model stays loaded
        self._freeing: Freeing | None = None

    # -- calls from other threads ----------------------------------------------------------------------

    def status(self) -> WebStatus:
        """Return the present status; never waits."""
        status = super().status()
        return WebStatus(status.state, status.model, status.external, self._notice)

    @property
    def owned(self) -> bool:
        """Whether the Ollama in use was started by KYRON."""
        return self._owned

    def start(self) -> None:
        super().start()
        if not self._is_stopping() and not self._watcher.is_alive():
            self._watcher.start()

    def stop(self) -> None:
        self._ended.set()
        super().stop()
        if self._watcher.is_alive():
            self._watcher.join(1.0)

    @property
    def sparing(self) -> bool:
        """Whether KYRON's models shall not stay in the video memory."""
        return self._sparing

    def spare_memory(self) -> Freeing:
        """Take KYRON's two models out of the video memory and load none by itself any more. Never waits.

        This also holds for an Ollama that the user has started (Owner decision MO-2, the one exception to OL-9), and
        only for these two models. Ollama itself keeps running.
        """
        with self._lock:
            self._sparing = True
            if self._freeing is None or self._freeing.done.is_set():
                self._freeing = Freeing()
            if self._thread is None or self._stopping:
                self._freeing.how = Freed.NO_SERVICE
                self._freeing.done.set()
            else:
                self._enqueue("free")
            return self._freeing

    def use_memory(self) -> None:
        """A model may stay loaded again. The next answer loads it."""
        self._sparing = False

    @property
    def is_answering(self) -> bool:
        """Whether a model is answering now."""
        return self._answering

    def answering(self, now: bool) -> None:
        """An answer is being made: a model may be loading, so the watch must not judge it."""
        self._answering = now

    def answered(self, *, conversation_model_loaded: bool) -> None:
        """A model has answered: that is the proof that the service works."""
        state = RuntimeState.READY if conversation_model_loaded else RuntimeState.AVAILABLE
        self._change(state, (RuntimeState.AVAILABLE, RuntimeState.READY))

    def code_model_missing(self, missing: bool) -> None:
        """Remember whether the coding model is installed; conversation works without it."""
        notice = CODE_MISSING.format(model=CODE_MODEL) if missing else ""
        if notice != self._notice:
            self._notice = notice
            if missing:
                _LOGGER.warning("AI runtime: the coding model is not installed.")
            self._log_and_notify(super().status())

    def model_gone(self) -> None:
        """Ollama said that the conversation or coding model is not installed: look at once."""
        with self._lock:
            if not self._stopping:
                self._enqueue("installed")

    def _job_free(self) -> None:
        freeing, how = self._freeing, Freed.FAILED
        try:
            how = self._free()
        except (RequestAbandoned, TimeoutError, OSError, ValueError) as error:
            _LOGGER.warning("AI runtime: the models could not be unloaded (%s).", type(error).__name__)
        finally:
            if freeing is not None:
                freeing.how = how
                freeing.done.set()
        _LOGGER.info("AI runtime: video memory for the user: %s.", how.value)

    def _free(self) -> Freed:
        if not self._sparing:
            return Freed.NOTHING  # the user has changed the mode again
        if self._api is None or self._api.identify(self._request_limit) != IDENT_OLLAMA:
            return Freed.NO_SERVICE
        end = time.monotonic() + FREE_SECONDS
        models = [model for model in (CHAT_MODEL, CODE_MODEL) if self._api.loaded(model, FREE_LIMIT)]
        answering = self._answering
        self._unload(models)
        while models:
            if answering and not self._answering:  # the end of an answer can make its model stay again
                answering = False
                self._unload(models)
            try:
                models = [model for model in models if self._api.loaded(model, FREE_LIMIT)]
            except TimeoutError:
                pass
            if not models:
                self._change(RuntimeState.AVAILABLE, (RuntimeState.READY,))
                return Freed.DONE
            if time.monotonic() >= end or self._ended.wait(FREE_PAUSE):
                return Freed.FAILED
        return Freed.NOTHING

    def _unload(self, models: list[str]) -> None:
        for model in models:
            try:
                self._api.unload(model, FREE_LIMIT)
            except TimeoutError:
                pass  # it may be unloading all the same; only the next looks tell

    def _job_installed(self) -> None:
        try:
            if not self._api.has_model(CHAT_MODEL, self._request_limit):
                self._change(RuntimeState.MODEL_MISSING, (RuntimeState.READY, RuntimeState.AVAILABLE))
        except (RequestAbandoned, TimeoutError, OSError, ValueError):
            return

    def _change(self, state: RuntimeState, only_from: tuple[RuntimeState, ...]) -> None:
        with self._lock:
            if self._stopping or self._status.state not in only_from or self._status.state is state:
                return
            self._ever_ready = self._ever_ready or state is RuntimeState.READY
            self._status = status = RuntimeStatus(state, self._status.model, not self._owned)
        self._log_and_notify(status)

    # -- the manager's worker --------------------------------------------------------------------------

    def _model_steps(self, model: str, deadline: float) -> None:
        self._check_visible()
        external = not self._owned
        if not self._api.has_model(model, self._limit(deadline)):
            self._set(RuntimeState.MODEL_MISSING, model=model, external=external)
            return
        self.code_model_missing(not self._api.has_model(CODE_MODEL, self._limit(deadline)))
        if external or self._sparing:
            self._set(RuntimeState.AVAILABLE, model=model, external=external)
            return
        self._set(RuntimeState.LOADING, model=model)
        self._check_visible()
        steps: tuple[Callable[[], bool], ...] = (
            lambda: self._api.load(model, STAGED_KEEP_ALIVE, self._limit(deadline, cap=False)),
            lambda: self._api.answers(model, self._limit(deadline, cap=False)),
            lambda: self._api.set_keep_alive(model, KEEP_LOADED, self._limit(deadline)),
            lambda: self._api.loaded(model, self._limit(deadline)),
        )
        for step in steps:
            done = step()  # a timeout is judged by the caller
            self._check_visible()
            if not done:
                late = self._left(deadline) <= 0
                self._set(RuntimeState.LOAD_TIMEOUT if late else RuntimeState.FAILED_LOAD, model=model)
                return
        self._become_ready_if_visible(model)

    def _job_shutdown(self, deadline: float) -> None:
        """Only KYRON's own Ollama is unloaded and ended. An independent one gets no request at all."""
        if self._server is not None and self._owned:
            super()._job_shutdown(deadline)
            return
        if self._server is not None:  # started, but not yet known to be the one that answers
            self._server.terminate(max(min(self._terminate_limit, self._left(deadline)), 0.1))
            self._server = None
        else:
            _LOGGER.info("AI runtime: no Ollama of KYRON's own; nothing was unloaded or ended.")
        self._set(RuntimeState.STOPPED, keep_model=True)

    def _watch(self) -> None:
        while not self._ended.wait(self._watch_seconds):
            with self._lock:
                if not self._stopping:
                    self._enqueue("watch")

    def _job_watch(self) -> None:
        """Look whether the status is still true. This starts nothing and loads nothing by itself."""
        state = super().status().state
        if self._answering or self._api is None:
            return
        if state in (RuntimeState.STOPPED_RUNNING, RuntimeState.MODEL_MISSING, RuntimeState.NOT_RESPONDING,
                     RuntimeState.PORT_TAKEN):
            self._job_recheck()
        elif state in (RuntimeState.READY, RuntimeState.AVAILABLE):
            try:
                ident = self._api.identify(self._request_limit)
                loaded = ident == IDENT_OLLAMA and self._api.loaded(CHAT_MODEL, self._request_limit)
            except (RequestAbandoned, TimeoutError, OSError, ValueError):
                return  # busy, or stopping: the next look tells more
            if ident == IDENT_NO_ANSWER or self._answering:
                return
            if ident != IDENT_OLLAMA:
                self._change(RuntimeState.STOPPED_RUNNING, (RuntimeState.READY, RuntimeState.AVAILABLE))
            elif not loaded:
                self._change(RuntimeState.AVAILABLE, (RuntimeState.READY,))


class WebAIService(AIService):
    """Answers with the conversation or the coding model; one answer at a time, on the thread of ``eren.core.web_answers``."""

    def __init__(self, config: AIConfig, runtime: WebRuntime,
                 provider: Callable[[str, SocketSlot], OllamaProvider] = WebProvider) -> None:
        """Use the fixed ``config`` and the one manager."""
        super().__init__(config_loader=lambda: config, runtime=runtime)
        self._config, self._manager, self._make_provider = config, runtime, provider
        self._guard = threading.Lock()
        self._slot: SocketSlot | None = None
        self._closed = False
        self._last_was_code = False  # the last answer of this session came from the coding model

    def cancel(self) -> bool:
        """Stop the running answer at once, from any thread; return whether there was one."""
        with self._guard:
            slot = self._slot
        if slot is not None:
            slot.close()
        return slot is not None

    def close(self) -> None:
        """Stop the running answer and make no more."""
        with self._guard:
            self._closed = True
        self.cancel()

    def chat(self, task: str, messages: list[Message]) -> AIAnswer:
        """Answer the last of ``messages``; its words decide which model is asked. Never raises for failures."""
        text, first = messages[-1].content, len(messages) <= 2  # nothing but the instructions and this message
        coding = is_coding_request(text) or (self._last_was_code and not first and is_follow_up(text))
        model = self._config.model_for("code" if coding else "chat")
        if coding:
            messages = [Message("system", CODE.system_prompt), *messages[1:]]
        refused = self._refusal(model)
        if refused is not None:
            return refused
        slot = SocketSlot()
        with self._guard:
            if self._closed:
                return _stopped(model)
            self._slot = slot
        self._manager.answering(True)
        try:
            return self._ask(model, coding, messages, slot)
        except RequestAbandoned:
            return _stopped(model)
        except TimeoutError:
            reply = ChatReply(ChatStatus.TIMEOUT, model, error="TimeoutError")
            return AIAnswer(reply, refusal_text(reply, self._config))
        except (OSError, ValueError) as error:
            self._manager.report_unavailable()
            return AIAnswer(ChatReply(ChatStatus.UNAVAILABLE, model, error=type(error).__name__), UNAVAILABLE_TEXT)
        finally:
            with self._guard:
                self._slot = None
            self._manager.answering(False)

    def _refusal(self, model: str) -> AIAnswer | None:
        """Return the answer if the service cannot be asked now."""
        status = self._manager.status()
        if status.state in PREPARING:
            return AIAnswer(ChatReply(ChatStatus.UNAVAILABLE, model, error="Starting"), STILL_STARTING)
        if status.state in FAILURES:
            self._manager.request_recheck()
            return AIAnswer(ChatReply(ChatStatus.UNAVAILABLE, model, error=status.state.value), status.text)
        if status.state is RuntimeState.STOPPED:
            return AIAnswer(ChatReply(ChatStatus.UNAVAILABLE, model, error="Stopped"), UNAVAILABLE_TEXT)
        return None

    def _ask(self, model: str, coding: bool, messages: list[Message], slot: SocketSlot) -> AIAnswer:
        api, limit = WebApi(RawHttpClient(self._config.base_url, slot)), 5.0
        if coding:
            installed = api.has_model(model, limit)
            self._manager.code_model_missing(not installed)
            if not installed:
                return AIAnswer(ChatReply(ChatStatus.MODEL_MISSING, model), MODEL_MISSING_TEXT.format(model=model))
        own = self._manager.owned
        other = self._config.model_for("chat" if coding else "code")
        if own and api.loaded(other, limit):
            api.unload(other, limit)  # first, so that both are never in the graphics memory together
        reply = self._make_provider(self._config.base_url, slot).chat(
            messages, model, self._config.timeout_seconds,
            keep_alive=0 if self._manager.sparing else KEEP_LOADED if own and not coding else STAGED_KEEP_ALIVE)
        if reply.ok:
            self._last_was_code = coding
            self._manager.answered(conversation_model_loaded=not self._manager.sparing and (
                not coding or api.loaded(CHAT_MODEL, limit)))
        elif reply.status is ChatStatus.UNAVAILABLE:
            self._manager.report_unavailable()
        elif reply.status is ChatStatus.MODEL_MISSING:
            self._manager.model_gone()
        return AIAnswer(reply, reply.text if reply.ok else refusal_text(reply, self._config))


def _stopped(model: str) -> AIAnswer:
    return AIAnswer(ChatReply(ChatStatus.FAILED, model, error="Cancelled"), CANCELLED)


def create_web_ai(config: AIConfig | None = None, **limits: Any) -> tuple[WebRuntime, WebAIService]:
    """Return the manager and the service for KYRON Web; no thread starts and nothing is asked yet."""
    config = config or web_config()
    runtime = WebRuntime(config, **limits)
    return runtime, WebAIService(config, runtime)
