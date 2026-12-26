"""KYRON Web V1, M2 step 3: the local server, asked with raw bytes over real connections. All data is invented.

The tests use a free port on 127.0.0.1. The Host and Origin that the rules expect stay those of the real address.
"""

from __future__ import annotations

import json
import logging
import re
import socket
import subprocess
import sys
import threading
import time
from contextlib import closing

import pytest

from eren.core.contracts import ErenUnavailableError, FacadeState, FacadeStatus
from shared.configuration.experimental_paths import LOCK_NAME
from tests.webui.test_messages import FakeEren, result
from tests.webui.test_shutdown import in_console, log
from tests.webui.test_startup import REPO_ROOT, runtime  # noqa: F401 - the fixture is used by its name
from webui import gate, server
from webui.gate import SignIn
from webui.messages import Messages
from webui.server import LocalServer, PortUnavailable

HOST, ORIGIN = b"Host: 127.0.0.1:4710", b"Origin: http://127.0.0.1:4710"


class Place:
    """A running server with a stand-in for EREN."""

    def __init__(self, port: int = 0) -> None:
        self.eren, self.sign_in, self.lost = FakeEren(), SignIn(), []
        self.messages = Messages(self.eren)
        self.server = LocalServer(self.messages, self.sign_in, self.lost.append, port=port)
        self.server.start()
        self.port = self.server.address[1]
        self.key = b""

    def signed_in(self) -> Place:
        self.key = b"X-KYRON-Key: " + self.sign_in.exchange(self.sign_in.new_code()).encode()
        return self

    def connect(self, timeout: float = 15) -> socket.socket:
        return socket.create_connection(("127.0.0.1", self.port), timeout)

    def raw(self, data: bytes, timeout: float = 15) -> tuple[int, dict[str, str], bytes]:
        """Send ``data`` as it is and return status, headers and content; status 0 if there was no answer."""
        with closing(self.connect(timeout)) as connection:
            connection.sendall(data)
            return answer(connection)

    def post(self, target: str, value: object, *, key: bytes | None = None, host: bytes = HOST,
             origin: bytes = ORIGIN) -> tuple[int, dict[str, str], bytes]:
        return self.raw(post(target, json.dumps(value).encode(), self.key if key is None else key, host, origin))

    def updates(self, after: int = 0) -> dict:
        status, _, body = self.post("/api/updates", {"after": after})
        assert status == 200, status
        return json.loads(body)


def post(target: str, body: bytes, key: bytes, host: bytes = HOST, origin: bytes = ORIGIN) -> bytes:
    lines = [f"POST {target} HTTP/1.1".encode(), host, origin, b"Content-Type: application/json",
             b"Content-Length: %d" % len(body), key]
    return b"\r\n".join(line for line in lines if line) + b"\r\n\r\n" + body


def answer(connection: socket.socket) -> tuple[int, dict[str, str], bytes]:
    data = b""
    try:
        while part := connection.recv(65536):
            data += part
    except ConnectionError:
        pass
    if not data:
        return 0, {}, b""
    head, _, body = data.partition(b"\r\n\r\n")
    first, *lines = head.decode("ascii").split("\r\n")
    headers = dict(line.lower().split(": ", 1) for line in lines)
    assert len(headers) == len(lines) and int(headers["content-length"]) == len(body)
    return int(first.split()[1]), headers, body


def threads() -> list[str]:
    return [thread.name for thread in threading.enumerate() if thread.name.startswith("webui-")]


def until(true, seconds: float = 10) -> bool:
    end = time.monotonic() + seconds
    while not true() and time.monotonic() < end:
        time.sleep(0.01)
    return bool(true())


@pytest.fixture
def place():
    made = Place()
    yield made
    made.server.stop()
    assert until(lambda: not threads()), threads()


# -- address and port ------------------------------------------------------------------------------


def test_the_real_address_is_fixed():
    assert (gate.ADDRESS, gate.PORT, server.PORT) == ("127.0.0.1", 4710, 4710)


def test_it_listens_only_on_127_0_0_1(place):
    from tools.m1_acceptance import windows_endpoints
    import os

    assert place.server.address == ("127.0.0.1", place.port)
    assert [(e["kind"], e["local"]) for e in windows_endpoints({os.getpid()}) if e["kind"] != "established"
            and e["local"].endswith(f":{place.port}") and "state" not in e["kind"]] == [
        ("listening", f"127.0.0.1:{place.port}")]


def test_the_computers_own_network_address_does_not_answer(place):
    own = {info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)} - {"127.0.0.1"}
    for address in [*own, "::1"]:
        with pytest.raises(OSError):
            socket.create_connection((address, place.port), 3).close()


def test_starting_looks_up_no_name():
    script = ("import sys\nseen = []\nsys.addaudithook(lambda e, a: seen.append(e) if e.startswith('socket.') else None)\n"
              "from tests.webui.test_server import Place\nplace = Place()\nplace.server.stop()\n"
              "print(seen)\nassert seen == ['socket.__new__', 'socket.bind'], seen")
    done = subprocess.run([sys.executable, "-B", "-c", script], cwd=REPO_ROOT, capture_output=True, text=True,
        timeout=60)
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize("sharing", [False, True])
def test_a_port_in_use_is_refused_and_no_other_one_taken(sharing):
    with closing(socket.socket()) as other:
        if sharing:
            other.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        other.bind(("127.0.0.1", 0))
        other.listen()
        port = other.getsockname()[1]
        with pytest.raises(PortUnavailable, match=f"Port {port} "):
            Place(port)
        assert other.getsockname()[1] == port
    assert threads() == []


@pytest.mark.parametrize("option", [None, socket.SO_REUSEADDR, socket.SO_EXCLUSIVEADDRUSE])
def test_nobody_can_take_or_share_the_port_meanwhile(place, option):
    with closing(socket.socket()) as other:
        if option is not None:
            other.setsockopt(socket.SOL_SOCKET, option, 1)
        with pytest.raises(OSError):
            other.bind(("127.0.0.1", place.port))


def test_a_program_on_all_addresses_does_not_get_kyrons_connections(place):
    with closing(socket.socket()) as other:
        other.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        other.bind(("0.0.0.0", place.port))
        other.listen()
        other.settimeout(0.2)
        assert all(place.raw(b"GET / HTTP/1.1\r\n" + HOST + b"\r\n\r\n")[0] == 200 for _ in range(20))
        with pytest.raises(TimeoutError):
            other.accept()


def test_starting_again_at_once_on_the_same_port():
    first = Place()
    port, held = first.port, []
    for _ in range(20):
        now = first if not held else Place(port)
        held.append(now.connect())  # stays open on this side
        assert now.raw(b"GET / HTTP/1.1\r\n" + HOST + b"\r\n\r\n")[0] == 200
        assert now.server.stop()
    for connection in held:
        connection.close()


# -- allowed requests ------------------------------------------------------------------------------


def test_a_running_answer_can_be_stopped_only_with_the_key(place):
    assert place.post("/api/cancel", {"request": 1})[0] == 401 and not hasattr(place.eren, "cancelled")
    place.signed_in()
    for number, stopped in ((1, True), (7, False)):
        status, _, body = place.post("/api/cancel", {"request": number})
        assert status == 200 and json.loads(body) == {"stopped": stopped}
    assert place.post("/api/cancel", {"request": -1})[0] == 400 and place.post("/api/cancel", {"request": "1"})[0] == 400
    assert place.eren.cancelled == [1, 7]


def test_the_applications_are_shown_and_changed_only_with_the_key(place):
    """Web M5-A. The page can only turn a permission ON or OFF; there is no address that opens anything."""
    for target, content in (("apps", {"show": "all"}), ("app-on", {"app": "notepad"}), ("app-off", {"app": "notepad"}),
                            ("apps-reset", {"everything": "off"})):
        assert place.post(f"/api/{target}", content)[0] == 401
    assert place.eren.__dict__.get("on", set()) == set()
    place.signed_in()
    status, _, body = place.post("/api/apps", {"show": "all"})
    apps = json.loads(body)["apps"]
    assert status == 200 and len(apps) == 15
    assert apps[1] == {"id": "blender", "name": "Blender", "on": False, "presence": "missing"}
    status, _, body = place.post("/api/app-on", {"app": "notepad"})
    assert status == 200 and [app["id"] for app in json.loads(body)["apps"] if app["on"]] == ["notepad"]
    place.post("/api/app-on", {"app": "steam"})
    status, _, body = place.post("/api/app-off", {"app": "notepad"})
    assert [app["id"] for app in json.loads(body)["apps"] if app["on"]] == ["steam"]
    assert place.eren.requests == []


@pytest.mark.parametrize("target, content", [
    ("apps", {"show": "x"}), ("apps", {}), ("app-on", {"app": "photoshop"}), ("app-on", {"app": r"C:\\Windows\\cmd.exe"}),
    ("app-on", {"app": True}), ("app-on", {"app": "notepad", "path": "x"}), ("app-off", {"app": ""}), ("app-off", {"on": "vlc"}),
    ("apps-reset", {"everything": "on"}), ("apps-reset", {"everything": ""}), ("apps-reset", {"app": "vlc"})])
def test_nothing_but_an_approved_application_can_be_changed(place, target, content):
    place.signed_in()
    assert place.post(f"/api/{target}", content)[0] == 400 and place.eren.__dict__.get("on", set()) == set()


def test_no_address_opens_an_application(place):
    place.signed_in()
    for target in ("app-open", "app-start", "open", "launch", "run"):
        assert place.post(f"/api/{target}", {"app": "notepad"})[0] == 404


def test_a_setting_that_cannot_be_saved_is_told(place):
    place.signed_in()
    place.eren.disk_full = True
    status, _, body = place.post("/api/app-off", {"app": "vlc"})
    assert status == 503 and json.loads(body) == {"error": "The setting could not be saved. Nothing was changed."}


def test_a_new_start_of_the_settings_only_if_they_are_unusable(place):
    place.signed_in()
    assert place.post("/api/apps-reset", {"everything": "off"})[0] == 503
    place.eren.settings = ("damaged", False, True)
    view = json.loads(place.post("/api/apps", {"show": "all"})[2])
    assert (view["note"], view["usable"], view["can_reset"]) == ("damaged", False, True)
    status, _, body = place.post("/api/apps-reset", {"everything": "off"})
    assert status == 200 and json.loads(body)["usable"] and not any(app["on"] for app in json.loads(body)["apps"])


def test_code_message_and_answer(place):
    status, _, body = place.post("/api/sign-in", {"code": place.sign_in.new_code()}, key=b"")
    assert status == 200
    place.key = b"X-KYRON-Key: " + json.loads(body)["key"].encode()
    status, _, body = place.post("/api/message", {"text": "Hallo \u00fc \u65e5 <b>"})
    assert (status, json.loads(body)) == (200, {"request": 1}) and place.eren.requests == ["Hallo \u00fc \u65e5 <b>"]
    place.messages.on_result(result(1, "answer \u65e5"))
    updates = place.updates()
    assert [(e["kind"], e["request"], e["text"], e["status"]) for e in updates["events"]] == [
        ("message", 1, "Hallo \u00fc \u65e5 <b>", None), ("answer", 1, "answer \u65e5", "completed")]
    assert updates["state"] == "idle" and updates["model"] == {"state": "not_connected", "problem": ""}
    assert not updates["closing"] and not updates["missed"]


def test_a_waiting_page_gets_the_answer_when_it_comes(place):
    place.signed_in()
    latest, got = place.updates()["latest"], []
    thread = threading.Thread(target=lambda: got.append(place.updates(latest)))
    thread.start()
    time.sleep(0.3)
    assert got == []
    place.messages.on_result(result(5))
    thread.join(5)
    assert got[0]["events"][0]["request"] == 5


def test_without_news_the_wait_ends(place, monkeypatch):
    monkeypatch.setattr(server, "WAIT_SECONDS", 0.6)
    place.signed_in()
    latest, begin = place.updates()["latest"], time.monotonic()
    assert place.updates(latest)["events"] == [] and 0.5 <= time.monotonic() - begin < 3


@pytest.mark.parametrize("target, name, kind", [("/", "index.html", "text/html"), ("/app.js", "app.js",
    "text/javascript"),
                                                ("/style.css", "style.css", "text/css"),
                                                ("/logo.webp", "logo.webp", "image/webp")])
def test_the_four_files_of_the_page(place, target, name, kind):
    status, headers, body = place.raw(f"GET {target} HTTP/1.1\r\n".encode() + HOST + b"\r\n\r\n")
    assert status == 200 and headers["content-type"] == (kind if name == "logo.webp" else f"{kind}; charset=utf-8")
    assert body == (REPO_ROOT / "webui" / "static" / name).read_bytes()


@pytest.mark.parametrize("target", ["/index.html", "/static/app.js", "/static/", "/app.js/../server.py", "/app.js.bak",
                                    "/..\\server.py", "/%2e%2e/server.py", "/favicon.ico", "/webui/static/index.html",
                                    "/logo.webp?x", "/LOGO.webp", "/logo.png"])
def test_no_other_file_can_be_had(place, target):
    status, _, body = place.raw(f"GET {target} HTTP/1.1\r\n".encode() + HOST + b"\r\n\r\n")
    assert status == 404 and json.loads(body) == {"error": "There is nothing here."}


def test_the_files_are_read_once_and_a_missing_one_is_told(tmp_path, monkeypatch):
    for name in ("index.html", "app.js", "style.css", "logo.webp"):
        (tmp_path / name).write_text(f"invented {name}", encoding="utf-8")
    (tmp_path / "editor").mkdir()
    (tmp_path / "editor" / "frame.html").write_text("invented frame", encoding="utf-8")
    monkeypatch.setattr(server, "STATIC", tmp_path)
    place = Place()
    (tmp_path / "index.html").write_text("changed", encoding="utf-8")
    assert place.raw(GET + b"\r\n\r\n")[2] == b"invented index.html" and place.server.stop()
    (tmp_path / "app.js").unlink()
    with pytest.raises(server.PageMissing, match="app.js"):
        Place()
    (tmp_path / "app.js").write_text("again", encoding="utf-8")
    (tmp_path / "editor" / "frame.html").unlink()
    with pytest.raises(server.PageMissing, match="code editor"):
        Place()
    assert threads() == []


def test_every_answer_carries_the_protections(place):
    answers = [place.raw(b"GET / HTTP/1.1\r\n" + HOST + b"\r\n\r\n"), place.raw(b"nonsense\r\n\r\n"),
               place.signed_in().post("/api/updates", {"after": 0})]
    for _, headers, _ in answers:
        assert headers["cache-control"] == "no-store" and headers["x-content-type-options"] == "nosniff"
        assert headers["x-frame-options"] == "deny" and headers["connection"] == "close"
        assert headers["content-security-policy"].startswith("default-src 'none'")
        assert headers["cross-origin-resource-policy"] == "same-origin" and headers["referrer-policy"] == "no-referrer"
        assert headers["cross-origin-opener-policy"] == "same-origin"
        rules = headers["content-security-policy"].split("; ")
        assert {"script-src 'self'", "style-src 'self'", "connect-src 'self'", "img-src 'self'", "frame-src 'self'", "frame-ancestors 'none'",
            "base-uri 'none'",
                "form-action 'none'", "require-trusted-types-for 'script'", "trusted-types 'none'"} == set(rules[1:])
        assert not any(name.startswith("access-control-") or name in ("server", "set-cookie") for name in headers)


def test_the_editor_is_locked_in_by_the_server(place):
    """Web V1: foreign code. It gets an origin of its own, may ask no server, and only KYRON's page may show it."""
    get = lambda target, more=b"": place.raw(b"GET " + target + b" HTTP/1.1\r\n" + HOST + b"\r\n" + more + b"\r\n")  # noqa: E731
    status, headers, _ = get(b"/editor/")
    rules = headers["content-security-policy"].split("; ")
    assert status == 200 and headers["x-frame-options"] == "sameorigin" and headers["cross-origin-resource-policy"] == "same-origin"
    assert {"sandbox allow-scripts", "default-src 'none'", "connect-src 'none'", "frame-ancestors 'self'", "base-uri 'none'", "form-action 'none'"} <= set(rules)
    assert not any(word in " ".join(rules) for word in ("allow-same-origin", "unsafe-eval", "https:", "*"))
    status, headers, body = get(b"/editor/frame.js", b"Origin: null\r\n")
    assert status == 200 and body and headers["cross-origin-resource-policy"] == "cross-origin" and headers["x-frame-options"] == "deny"
    for target in (b"/editor/nothing.js", b"/editor/SOURCE.txt", b"/editor/LICENSE", b"/editor/frame.html", b"/editor/../app.js",
                   b"/editor/vs/..%2f..%2fapp.js", b"/editor", b"/editor/vs/", b"/editor/vs/loader.js?x=1", b"/editor/vs\\loader.js"):
        assert get(target)[0] == 404, target


def test_a_large_file_can_be_saved_and_nothing_larger(place):
    place.signed_in()
    place.eren.projects = type("Projects", (), {"do": staticmethod(lambda what: {"length": len(what)})})
    text = "save 1 " + "a" * 64 + "\n" + 'x"\n' * 330_000
    status, _, body = place.post("/api/code", {"do": text})
    assert status == 200 and json.loads(body) == {"length": len(text)}
    assert place.post("/api/code", {"do": "x" * 2_300_000})[0] in (0, 413)
    place.eren.projects.do = staticmethod(lambda what: (_ for _ in ()).throw(ValueError()))
    assert place.post("/api/code", {"do": "format C:"})[0] == 400


# -- refused requests ------------------------------------------------------------------------------


def test_nobody_gets_in_without_a_code(place):
    begin = time.monotonic()
    for code in ("", "None", "x" * 43):
        assert place.post("/api/sign-in", {"code": code})[0] == 401
    assert time.monotonic() - begin >= 3  # each wrong try is held back
    assert place.post("/api/message", {"text": "one"})[0] == 401
    assert place.post("/api/message", {"text": "one"}, key=b"X-KYRON-Key: invented")[0] == 401
    assert place.eren.requests == []


@pytest.mark.parametrize("change, status", [
    ({"host": b"Host: localhost:4710"}, 403), ({"host": b"Host: evil.example:4710"}, 403), ({"host": b""}, 403),
    ({"host": HOST + b"\r\n" + HOST}, 400), ({"origin": b"Origin: http://evil.example"}, 403),
    ({"origin": b"Origin: null"}, 403), ({"origin": b"Origin: http://127.0.0.1:3900"}, 403), ({"origin": b""}, 403)])
def test_other_hosts_and_origins_reach_nothing(place, change, status):
    assert place.signed_in().post("/api/message", {"text": "one"}, **change)[0] == status
    assert place.eren.requests == []


GET = b"GET / HTTP/1.1\r\n" + HOST


@pytest.mark.parametrize("data, status", [
    (b"\r\n\r\n", 400), (b"nonsense\r\n\r\n", 400), (b"GET /\r\n\r\n", 400),
    (b"GET / HTTP/1.0\r\n" + HOST + b"\r\n\r\n", 400),
    (b"GET / HTTP/2.0\r\n" + HOST + b"\r\n\r\n", 400), (b"GET  / HTTP/1.1\r\n" + HOST + b"\r\n\r\n", 400),
    (b"GET / x HTTP/1.1\r\n" + HOST + b"\r\n\r\n", 400), (b" GET / HTTP/1.1\r\n" + HOST + b"\r\n\r\n", 400),
    (b"get / HTTP/1.1\r\n" + HOST + b"\r\n\r\n", 400), (b"GET //app.js HTTP/1.1\r\n" + HOST + b"\r\n\r\n", 404),
    (b"GET /../webui/server.py HTTP/1.1\r\n" + HOST + b"\r\n\r\n", 404),
    (b"GET /%2e%2e/x HTTP/1.1\r\n" + HOST + b"\r\n\r\n", 404),
    (b"GET http://127.0.0.1:4710/ HTTP/1.1\r\n" + HOST + b"\r\n\r\n", 404),
    (b"OPTIONS /api/message HTTP/1.1\r\n" + HOST + b"\r\n\r\n", 405),
    (GET + b"\r\n folded: x\r\n\r\n", 400), (GET + b"\r\nno colon\r\n\r\n", 400), (GET + b"\r\nName : x\r\n\r\n", 400),
    (GET + b"\r\n: x\r\n\r\n", 400), (GET + b"\r\nX: a\x00b\r\n\r\n", 400), (GET + b"\r\nX: a\rb\r\n\r\n", 400),
    (GET + b"\nX: y\r\n\r\n", 400),
    (GET + b"\r\nX: a\nHost: evil.example\r\n\r\n", 400), (b"GET / HTTP/1.1\n" + HOST + b"\n\n\r\n\r\n", 400),
    (GET + b"\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\n", 400),
    (b"\x16\x03\x01\x02\x00\x01\x00\x01\xfc\x03\x03\r\n\r\n", 400),
    (GET + b"\r\nContent-Length: 5\r\n\r\nhello", 400), (GET + b"\r\nX: \xff\xfe\r\n\r\n", 200)])
def test_malformed_requests(place, data, status):
    assert place.raw(data)[0] == status


SEND = b"POST /api/message HTTP/1.1\r\n" + HOST + b"\r\n" + ORIGIN + b"\r\nContent-Type: application/json\r\nKEY\r\n"
BODY = b'{"text":"one"}'


@pytest.mark.parametrize("lengths, status", [
    (b"Content-Length: 14\r\nContent-Length: 14", 400), (b"Content-Length: 14\r\nContent-Length: 5", 400),
    (b"Content-Length: 5\r\ncontent-length: 14", 400), (b"Content-Length: 14, 14", 400), (b"Content-Length: 14,5", 400),
    (b"Content-Length: +14", 400), (b"Content-Length: -1", 400), (b"Content-Length: 0x0e",
        400), (b"Content-Length: 1 4", 400),
    (b"Content-Length: 14 ", 400), (b"Content-Length: 14\t", 400), (b"Content-Length: 14.0",
        400), (b"Content-Length:", 400),
    (b"Content-Length: \xb2", 400), (b"Content-Length : 14", 400), (b"Content_Length: 14", 411), (b"X: 1", 411),
    (b"Content-Length: 99999999999999999999", 413), (b"Content-Length: 16385", 413),
    (b"Transfer-Encoding: chunked", 400), (b"transfer-ENCODING: identity", 400), (b"Transfer-Encoding:", 400),
    (b"Transfer-Encoding: chunked\r\nContent-Length: 14", 400), (b"Content-Length: 14\r\nTransfer-Encoding: chunked",
        400),
    (b"Transfer-Encoding : chunked\r\nContent-Length: 14",
        400), (b"Transfer-Encoding\x0b: chunked\r\nContent-Length: 14", 400),
    (b"Content-Length: 14\r\n Transfer-Encoding: chunked", 400), (b"Content-Length: 14\nTransfer-Encoding: chunked",
        400)])
def test_only_one_plain_length_is_accepted(place, lengths, status):
    head = SEND.replace(b"KEY", place.signed_in().key) + lengths + b"\r\n\r\n"
    assert place.raw(head + BODY)[0] == status and place.eren.requests == []


def test_the_same_request_with_one_plain_length_is_accepted(place):
    """The control for the test above: only the length makes the difference."""
    head = SEND.replace(b"KEY", place.signed_in().key) + b"Content-Length:14\r\n\r\n"
    assert place.raw(head + BODY)[0] == 200 and place.eren.requests == ["one"]


@pytest.mark.parametrize("line", [b"X:" + b" " * 16000 + b"\0", b"X:" + b"\t " * 8000 + b"\0",
    b"X:" + b"a" * 16000 + b"\0",
                                  b"a" * 16000, b"\r\n".join([b"a:"] * 4000)])
def test_no_request_can_keep_the_check_busy(line):
    """While a line is checked, all of KYRON stands still, and nobody needs a key for that."""
    begin = time.process_time()
    try:
        server._parsed(GET + b"\r\n" + line)
    except gate.Refused:
        pass
    assert time.process_time() - begin < 0.1


@pytest.mark.parametrize("value, status", [(b"{", 400), (b'{"text":""}', 400), (b'{"text":"' + b"x" * 2001 + b'"}',
    400),
                                           (b'{"text":"a","text":"b"}', 400), (b"\xff" * 20, 400)])
def test_bad_content_reaches_nothing(place, value, status):
    assert place.raw(post("/api/message", value, place.signed_in().key))[0] == status and place.eren.requests == []


def test_content_shorter_than_announced_reaches_nothing(place):
    data = post("/api/message", b'{"text":"one"}', place.signed_in().key).replace(b"Content-Length: 14",
        b"Content-Length: 15")
    with closing(place.connect()) as connection:
        connection.sendall(data)
        connection.shutdown(socket.SHUT_WR)
        assert answer(connection)[0] == 0
    assert place.eren.requests == []


def test_the_answer_arrives_although_the_rest_was_never_read(place):
    """Windows discards an answer if the connection is closed while data is still unread."""
    with closing(place.connect()) as connection:
        connection.sendall(b"nonsense\r\n\r\n" + b"x" * 60000)
        time.sleep(0.5)
        assert answer(connection)[0] == 400


def test_a_second_request_on_the_same_connection_is_not_read(place):
    data = post("/api/message", b'{"text":"one"}', place.signed_in().key)
    assert place.raw(data + data.replace(b"one", b"two"))[0] == 200
    time.sleep(0.2)
    assert place.eren.requests == ["one"]


def test_a_stopping_eren_is_reported_as_busy(place):
    place.signed_in().eren.state = FacadeState.STOPPED
    assert place.post("/api/message", {"text": "one"})[0] == 503


# -- limits ----------------------------------------------------------------------------------------


def test_too_many_header_bytes_are_refused_before_they_end(place):
    with closing(place.connect()) as connection:
        connection.sendall(GET + b"\r\nX: " + b"x" * server.MAX_HEAD)
        assert answer(connection)[0] == 400


def test_too_much_content_is_refused_before_it_is_sent(place):
    data = post("/api/message", b"", place.signed_in().key).replace(b"Content-Length: 0", b"Content-Length: 16385")
    assert place.raw(data)[0] == 413


@pytest.mark.parametrize("part", ["head", "content"])
def test_one_byte_at_a_time_does_not_hold_a_place(place, monkeypatch, part):
    """Every single pause is short; only the whole time counts."""
    monkeypatch.setattr(server, "REQUEST_SECONDS", 1.0)
    data = post("/api/message", b'{"text":"' + b"x" * 200 + b'"}', place.signed_in().key)
    with closing(place.connect()) as connection:
        if part == "content":
            head, _, data = data.partition(b"\r\n\r\n")
            connection.sendall(head + b"\r\n\r\n")
        begin = time.monotonic()
        try:
            for byte in data:
                connection.sendall(bytes([byte]))
                time.sleep(0.05)
        except ConnectionError:
            pass
        assert time.monotonic() - begin < 4
    assert place.eren.requests == []


def test_the_ninth_connection_is_told_busy_and_a_free_place_is_used_again(place):
    held = [place.connect() for _ in range(server.MAX_CONNECTIONS)]
    assert until(lambda: len(threads()) == 1 + server.MAX_CONNECTIONS)
    with closing(place.connect()) as ninth:
        assert answer(ninth)[0] == 503
    assert len(threads()) == 1 + server.MAX_CONNECTIONS
    held.pop().close()
    assert until(lambda: len(threads()) == server.MAX_CONNECTIONS)
    assert place.raw(GET + b"\r\n\r\n")[0] == 200
    for connection in held:
        connection.close()


def test_waiting_pages_leave_room_for_messages(place):
    latest, body = place.signed_in().updates()["latest"], b'{"after":%d}'
    waiting = [place.connect() for _ in range(server.MAX_WAITING)]
    for connection in waiting:
        connection.sendall(post("/api/updates", body % latest, place.key))
    assert until(lambda: len(threads()) == 1 + server.MAX_WAITING)
    time.sleep(0.2)
    assert place.post("/api/updates", {"after": latest})[0] == 503
    assert place.post("/api/message", {"text": "one"})[0] == 200
    assert [answer(connection)[0] for connection in waiting] == [200] * server.MAX_WAITING
    for connection in waiting:
        connection.close()


def test_a_page_that_goes_away_while_waiting_frees_its_place_soon(place):
    latest = place.signed_in().updates()["latest"]
    for _ in range(3 * server.MAX_WAITING):  # as reloading a page again and again
        with closing(place.connect()) as connection:
            connection.sendall(post("/api/updates", b'{"after":%d}' % latest, place.key))
            time.sleep(0.02)
        if len(threads()) > server.MAX_WAITING:
            assert until(lambda: len(threads()) == 1, 3)


def test_a_client_that_never_reads_does_not_hold_a_place(place, monkeypatch):
    monkeypatch.setattr(server, "REQUEST_SECONDS", 1.0)
    for number in range(100):
        place.messages.on_result(result(number, "\u65e5" * 60000))
    with closing(socket.socket()) as connection:
        connection.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1024)
        connection.connect(("127.0.0.1", place.port))
        connection.sendall(post("/api/updates", b'{"after":0}', place.signed_in().key))
        assert until(lambda: len(threads()) == 2) and until(lambda: len(threads()) == 1, 6)


# -- many at once ----------------------------------------------------------------------------------


def test_many_mixed_requests_leave_nothing_behind(place):
    place.signed_in()
    seen, good = [], post("/api/message", b'{"text":"one"}', place.key)

    def work(number: int) -> None:
        for turn in range(25):
            kind = (number + turn) % 4
            if kind == 0:
                seen.append(place.raw(good)[0])
            elif kind == 1:
                place.raw(b"bad\r\n\r\n")
            elif kind == 2:
                place.connect().close()
            else:
                with closing(place.connect()) as connection:
                    connection.sendall(good[:60])

    workers = [threading.Thread(target=work, args=(number,)) for number in range(6)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(60)
    assert set(seen) <= {200, 503, 0} and seen.count(200) == len(place.eren.requests) > 10
    assert until(lambda: len(threads()) == 1) and place.raw(GET + b"\r\n\r\n")[0] == 200 and place.lost == []


def test_an_unexpected_error_stays_in_its_request(place, monkeypatch, caplog):
    place.signed_in()

    def broken(_text):
        raise LookupError("PRIVATE-MARK")

    monkeypatch.setattr(place.messages, "send", broken)
    status, _, body = place.post("/api/message", {"text": "one"})
    assert status == 500 and b"PRIVATE" not in body and "PRIVATE" not in caplog.text and "LookupError" in caplog.text
    assert place.raw(GET + b"\r\n\r\n")[0] == 200


# -- stopping --------------------------------------------------------------------------------------


def test_stopping_answers_waiting_pages_and_ends_half_requests_in_time():
    place = Place().signed_in()
    latest = place.updates()["latest"]
    waiting, half, silent, wrong = (place.connect() for _ in range(4))
    waiting.sendall(post("/api/updates", b'{"after":%d}' % latest, place.key))
    half.sendall(b"POST /api/mess")
    wrong.sendall(post("/api/message", b"{}", b""))
    assert until(lambda: len(threads()) == 5)
    time.sleep(0.2)
    begin = time.monotonic()
    assert place.server.stop() and time.monotonic() - begin < 5 and threads() == []
    status, _, body = answer(waiting)
    assert status == 200 and json.loads(body)["closing"]
    assert answer(wrong)[0] == 401 and answer(half)[0] == answer(silent)[0] == 0
    for connection in (waiting, half, silent, wrong):
        connection.close()
    with pytest.raises(OSError):
        place.connect(2).close()
    with pytest.raises(ErenUnavailableError):
        place.messages.send("late")
    assert place.server.stop() and place.lost == []


def test_a_silent_connection_does_not_delay_the_stop():
    """Browsers keep such connections open for a later request."""
    place = Place()
    with closing(place.connect()):
        assert until(lambda: len(threads()) == 2)
        begin = time.monotonic()
        assert place.server.stop() and time.monotonic() - begin < 1.5


def test_the_port_closes_first():
    place, order = Place(), []
    real = place.messages.close

    def close() -> None:
        try:
            place.connect(2).close()
            order.append("still open")
        except OSError:
            order.append("closed before")
        real()

    place.messages.close = close
    assert place.server.stop() and order == ["closed before"]


def test_a_thread_that_does_not_end_is_reported_and_time_is_limited(monkeypatch):
    monkeypatch.setattr(server, "FINISH_SECONDS", 0.2)
    monkeypatch.setattr(server, "CLOSE_SECONDS", 0.3)
    place, release = Place().signed_in(), threading.Event()
    monkeypatch.setattr(place.messages, "send", lambda _text: release.wait(20) and 1)
    connection = place.connect()
    connection.sendall(post("/api/message", b'{"text":"one"}', place.key))
    assert until(lambda: len(threads()) == 2)
    time.sleep(0.2)
    begin = time.monotonic()
    assert not place.server.stop() and time.monotonic() - begin < 2
    release.set()
    connection.close()
    assert until(lambda: threads() == [])


def test_stopping_a_server_that_never_started():
    eren = FakeEren()
    assert LocalServer(Messages(eren), SignIn(), lambda _error: None, port=0).stop() and eren.observers == []


def test_a_lost_server_is_reported_once(place):
    place.server._listener.close()  # as if Windows had taken the port away
    assert until(lambda: place.lost) and len(place.lost) == 1 and isinstance(place.lost[0], OSError)


# -- the real command ------------------------------------------------------------------------------

COMMAND = r'''
import json, re
from tests.webui.test_server import GET, answer
def ask(data=GET + b"\r\n\r\n"):
    port = int(re.search(r"listens on 127\.0\.0\.1:(\d+)", log())[1])
    connection = socket.create_connection(("127.0.0.1", port), 15)
    connection.sendall(data)
    return answer(connection)
def log():
    return (runtime / "logs" / "kyron.log").read_text(encoding="utf-8")
def meanwhile(action):
    """Run ``action`` once the command says that it is ready, then ask for the stop."""
    real = startup.WebCore.wait
    def wait(core):
        def work():
            try:
                print("ACTION", action(core), flush=True)
            finally:
                core.request_stop()
        threading.Thread(target=work).start()
        real(core)
    startup.WebCore.wait = wait
import socket
'''


LINK = re.compile(r"  http://127\.0\.0\.1:\d+/#[\w-]{43}")
PRINTED = r'''
import builtins, ctypes
from ctypes import wintypes
printed, real_print = [], builtins.print
def noted(*words, **more):
    printed.append(" ".join(map(str, words)))
    real_print(*words, **more)
builtins.print = noted
def links():
    return [line.strip() for line in "\n".join(printed).split("\n") if line.startswith("  http://127.0.0.1:")]
def post(what, value, key=""):
    body = json.dumps(value).encode()
    head = (f"POST /api/{what} HTTP/1.1\r\nHost: 127.0.0.1:4710\r\nOrigin: http://127.0.0.1:4710\r\n"
            f"Content-Type: application/json\r\nX-KYRON-Key: {key}\r\nContent-Length: {len(body)}\r\n\r\n")
    status, _, answer = ask(head.encode() + body)
    return status, json.loads(answer)
class Key(ctypes.Structure):
    _fields_ = [("kind", wintypes.WORD), ("down", wintypes.BOOL), ("times", wintypes.WORD), ("code", wintypes.WORD),
                ("scan", wintypes.WORD), ("sign", wintypes.WCHAR), ("state", wintypes.DWORD)]
def type_keys(text):
    """Put real key presses into this process's own hidden console."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = wintypes.HANDLE
    console = wintypes.HANDLE(kernel.CreateFileW("CONIN$", 0xC0000000, 3, None, 3, 0, None))
    for sign in text:
        for down in (True, False):
            key, done = Key(1, down, 1, 13 if sign == "\r" else 0, 0, sign, 0), wintypes.DWORD()
            assert kernel.WriteConsoleInputW(console, ctypes.byref(key), 1, ctypes.byref(done)) and done.value == 1
'''


def command(script: str, folder, code: int = 0) -> subprocess.CompletedProcess[str]:
    done = in_console(COMMAND + script + "\ncommand()", folder)
    assert done.returncode == code, done.stdout + done.stderr
    assert "Traceback" not in done.stderr, done.stderr
    return done


def test_the_command_tells_the_truth_and_refuses_a_message_without_a_key(runtime):  # noqa: F811
    done = command(r'''
def action(core):
    message = ask(b"POST /api/message HTTP/1.1\r\nHost: 127.0.0.1:4710\r\nOrigin: http://127.0.0.1:4710\r\n"
                  b"Content-Type: application/json\r\nContent-Length: 14\r\n\r\n" + b'{"text":"one"}')[0]
    code = ask(b"POST /api/sign-in HTTP/1.1\r\nHost: 127.0.0.1:4710\r\nOrigin: http://127.0.0.1:4710\r\n"
               b"Content-Type: application/json\r\nContent-Length: 14\r\n\r\n" + b'{"code":"one"}')[0]
    return [ask()[0], message, code, [t.name for t in threading.enumerate() if t.name.startswith("webui-server")]]
meanwhile(action)''', runtime)
    assert "ACTION [200, 401, 401, ['webui-server']]" in done.stdout
    lines = done.stdout.splitlines()
    assert lines[0] == "KYRON core ready \u2014 AI model not connected." and lines[-1] == "KYRON Web stopped."
    assert lines[1] == "Open this link within 60 seconds:" and LINK.fullmatch(lines[2])
    assert lines[3] == "Press Enter for a new link, Ctrl+C to stop."
    assert "EREN is ready" not in done.stdout + log(runtime) and "accepted" not in log(runtime)
    assert log(runtime).index("server listens") < log(runtime).index("EREN facade stopped")


def test_the_command_refuses_a_port_in_use_and_stops_cleanly(runtime):  # noqa: F811
    with closing(socket.socket()) as other:
        other.bind(("127.0.0.1", 0))
        other.listen()
        done = command(f"server.PORT = {other.getsockname()[1]}", runtime, code=8)
        assert f"Port {other.getsockname()[1]} is used" in done.stderr
        assert "ready" not in done.stdout and "#" not in done.stdout
    assert "KYRON Web core stopped." in log(runtime) and not (runtime / "locks" / LOCK_NAME).exists()
    assert "Recovery" not in command("meanwhile(lambda core: ask()[0])", runtime).stdout  # the stop was a normal one


def test_the_link_of_the_command_signs_in(runtime):  # noqa: F811
    done = command(PRINTED + '''
def action(core):
    link = links()[0]
    key = post("sign-in", {"code": link.split("#")[1]})[1]["key"]
    sent = post("message", {"text": "PRIVATE-MARK"}, key)
    news = post("updates", {"after": 0}, key)
    end = time.monotonic() + 10
    while len(news[1]["events"]) < 2 and time.monotonic() < end:
        news = post("updates", {"after": news[1]["latest"]}, key)[0], post("updates", {"after": 0}, key)[1]
    return [sent[0], news[1]["model"]["state"], [e["kind"] for e in news[1]["events"]],
            post("sign-in",
                {"code": link.split("#")[1]})[0], key in log(), link.split("#")[1] in log(), "PRIVATE" in log()]
meanwhile(action)''', runtime)
    assert "ACTION [200, 'not_connected', ['message', 'answer'], 401, False, False, False]" in done.stdout, done.stdout


def test_enter_gives_a_new_link_and_ends_the_old_one(runtime):  # noqa: F811
    done = command(PRINTED + '''
def action(core):
    type_keys("xyz\\x1b ")
    time.sleep(0.6)
    before = len(links())
    type_keys("\\r")
    end = time.monotonic() + 5
    while len(links()) < 2 and time.monotonic() < end:
        time.sleep(0.05)
    old, new = links()
    return [before, old != new, post("sign-in", {"code": old.split("#")[1]})[0], post("sign-in",
        {"code": new.split("#")[1]})[0],
            [t.name for t in threading.enumerate() if t.name == "webui-keys"]]
meanwhile(action)''', runtime)
    assert "ACTION [1, True, 401, 200, ['webui-keys']]" in done.stdout, done.stdout
    assert done.stdout.count("Open this link within 60 seconds:") == 2


def test_ctrl_c_that_arrives_as_a_sign_stops_too(runtime):  # noqa: F811
    """Windows does that at the moment when a key is being read."""
    done = command(PRINTED + "when_started(lambda core: threading.Timer(1, type_keys, ['\\x03']).start())", runtime)
    assert "KYRON Web stopped." in done.stdout


def test_a_missing_part_of_the_page_stops_the_command(runtime):  # noqa: F811
    done = command("server.STATIC = runtime", runtime, code=7)
    assert "A part of KYRON Web's page is missing (index.html)." in done.stderr and "ready" not in done.stdout
    assert "KYRON Web core stopped." in log(runtime)


def test_the_command_stops_if_its_server_is_lost(runtime):  # noqa: F811
    done = command('''
real = server.LocalServer.start
def start(self):
    real(self)
    threading.Timer(0.5, self._listener.close).start()
server.LocalServer.start = start''', runtime, code=7)
    assert "because of an error" in done.stderr and "KYRON Web core stopped." in log(runtime)


def test_the_command_reports_a_server_that_does_not_end(runtime):  # noqa: F811
    done = command("server.LocalServer.stop = lambda self, real=server.LocalServer.stop: real(self) and False\n"
                   "meanwhile(lambda core: 1)", runtime, code=6)
    assert "local server" in done.stderr and "KYRON Web core stopped." in log(runtime)


def test_ctrl_c_while_a_page_waits(runtime):  # noqa: F811
    done = command(r'''
from webui.gate import SignIn
signs, real = [], SignIn.__init__
def made(self, *arguments):
    real(self, *arguments)
    signs.append(self)
SignIn.__init__ = made
def action(core):
    key = signs[0].exchange(signs[0].new_code())
    def updates(after):
        body = json.dumps({"after": after}).encode()
        return json.loads(ask(b"POST /api/updates HTTP/1.1\r\nHost: 127.0.0.1:4710\r\nOrigin: http://127.0.0.1:4710\r\n"
            b"Content-Type: application/json\r\nX-KYRON-Key: " + key.encode() + b"\r\nContent-Length: %d\r\n\r\n" % len(body)
            + body)[2])
    first = updates(0)
    press(0, after=0.5)
    began = time.monotonic()
    last = updates(first["latest"])
    return first["model"]["state"], last["closing"], time.monotonic() - began < 3
meanwhile(action)''', runtime)
    assert "ACTION ('not_connected', True, True)" in done.stdout and "KYRON Web stopped." in done.stdout


def test_a_window_without_the_long_dash_still_shows_the_message(runtime):  # noqa: F811
    done = command("sys.stdout.reconfigure(encoding='ascii')\nmeanwhile(lambda core: 1)", runtime)
    assert done.stdout.startswith("KYRON core ready - AI model not connected.")


def test_the_old_words_are_gone():
    for folder in ("webui", "tools", "tests"):
        for path in (REPO_ROOT / folder).rglob("*.py"):
            if path.name not in ("test_server.py",):
                assert "EREN is ready" not in path.read_text(encoding="utf-8"), path


# -- privacy ---------------------------------------------------------------------------------------


def test_nothing_private_or_foreign_is_logged_or_printed(place, caplog, capfd):
    caplog.set_level(logging.DEBUG)
    code = place.sign_in.new_code()
    key = json.loads(place.post("/api/sign-in", {"code": code}, key=b"")[2])["key"]
    place.key = b"X-KYRON-Key: " + key.encode()
    place.post("/api/message", {"text": "PRIVATE-MARK"})
    place.messages.on_result(result(1, "PRIVATE-MARK"))
    place.updates()
    answers = [place.raw(b"GET /PRIVATE-MARK HTTP/1.1\r\n" + HOST + b"\r\n\r\n"), place.raw(b"PRIVATE-MARK\r\n\r\n"),
               place.raw(GET + b"\r\nPRIVATE-MARK\r\n\r\n"), place.post("/api/sign-in", {"code": "PRIVATE-MARK"}),
               place.post("/api/message", {"PRIVATE-MARK": 1})]
    assert not any(b"PRIVATE" in body or "private" in str(headers) for _, headers, body in answers)
    printed = "".join(capfd.readouterr())
    assert "message 200" in caplog.text
    assert not any(value in caplog.text + printed for value in ("PRIVATE-MARK", code, key))


def test_status_changes_of_eren_reach_the_page(place):
    latest = place.signed_in().updates()["latest"]
    place.messages.on_status(FacadeStatus(FacadeState.PROCESSING))
    assert place.updates(latest)["state"] == "processing"
