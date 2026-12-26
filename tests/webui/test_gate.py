"""KYRON Web V1, M2 step 2: which requests are allowed. Nothing here uses a network."""

from __future__ import annotations

import json
import threading

import pytest

from webui import gate
from webui.gate import Gate, Refused, Route, SignIn

HOST, ORIGIN = ("Host", "127.0.0.1:4710"), ("Origin", "http://127.0.0.1:4710")
JSON = ("Content-Type", "application/json")


class Clock:
    now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def sign_in(clock: Clock) -> SignIn:
    return SignIn(clock)


@pytest.fixture
def door(sign_in: SignIn) -> Gate:
    return Gate(sign_in)


@pytest.fixture
def key(sign_in: SignIn) -> tuple[str, str]:
    return "X-KYRON-Key", sign_in.exchange(sign_in.new_code())


def refused(action, *arguments) -> Refused:
    with pytest.raises(Refused) as caught:
        action(*arguments)
    return caught.value


def length(number: object = 2) -> tuple[str, str]:
    return "Content-Length", str(number)


# -- what is allowed -------------------------------------------------------------------------------


@pytest.mark.parametrize("target, route", [("/", Route.PAGE), ("/app.js", Route.SCRIPT), ("/style.css", Route.STYLE),
                                           ("/logo.webp", Route.LOGO)])
def test_the_page_files_need_no_key(door, target, route):
    admitted = door.admit("GET", target, [HOST])
    assert (admitted.route, admitted.length) == (route, 0)


def test_sign_in_needs_the_own_page_but_no_key(door):
    admitted = door.admit("POST", "/api/sign-in", [HOST, ORIGIN, JSON, length(50)])
    assert (admitted.route, admitted.length) == (Route.SIGN_IN, 50)


@pytest.mark.parametrize("target, route", [("/api/message", Route.MESSAGE), ("/api/updates", Route.UPDATES),
                                           ("/api/cancel", Route.CANCEL)])
def test_messages_and_updates_need_the_key(door, key, target, route):
    assert door.admit("POST", target, [HOST, ORIGIN, JSON, length(), key]).route is route
    error = refused(door.admit, "POST", target, [HOST, ORIGIN, JSON, length()])
    assert (error.status, error.slow) == (401, True)


def test_header_names_are_not_case_sensitive(door, key):
    headers = [(name.upper(), value) for name, value in (HOST, ORIGIN, JSON, length(), key)]
    assert door.admit("POST", "/api/message", headers).route is Route.MESSAGE


# -- who asks --------------------------------------------------------------------------------------


@pytest.mark.parametrize("host", [
    "127.0.0.1", "127.0.0.1:4711", "127.0.0.1:80", "localhost:4710", "LOCALHOST:4710", "[::1]:4710", "0.0.0.0:4710",
    "127.0.0.1:4710.", "127.0.0.1.:4710", "127.1:4710", "2130706433:4710", "127.0.0.1:04710", "evil.example:4710",
    "127.0.0.1:4710@evil.example", "evil.example#127.0.0.1:4710", "127.0.0.1:4710, evil.example", " 127.0.0.1:4710",
    "127.0.0.1:4710 ", "", "http://127.0.0.1:4710", "127.0.0.1:4710/", "\uff11\uff12\uff17.0.0.1:4710"])
@pytest.mark.parametrize("method, target", [("GET", "/"), ("POST", "/api/message")])
def test_another_host_is_refused_everywhere(door, key, host, method, target):
    assert refused(door.admit, method, target, [("Host", host), ORIGIN, JSON, length(), key]).status == 403


@pytest.mark.parametrize("origin", [
    "null", "", "http://localhost:4710", "https://127.0.0.1:4710", "http://127.0.0.1", "http://127.0.0.1:3900",
    "http://127.0.0.1:4710/", "http://127.0.0.1:4710.evil.example", "http://evil.example", "HTTP://127.0.0.1:4710",
    "http://127.0.0.1:4710 http://evil.example", "http://127.0.0.1:47100", "file://"])
@pytest.mark.parametrize("method, target", [("GET", "/app.js"), ("POST", "/api/sign-in"), ("POST", "/api/message")])
def test_another_origin_is_refused_everywhere(door, key, origin, method, target):
    assert refused(door.admit, method, target, [HOST, ("Origin", origin), JSON, length(), key]).status == 403


@pytest.mark.parametrize("target", ["/api/sign-in", "/api/message", "/api/updates", "/api/cancel"])
def test_without_an_origin_nothing_can_be_sent(door, key, target):
    assert refused(door.admit, "POST", target, [HOST, JSON, length(), key]).status == 403


def test_without_a_host_nothing_is_answered(door):
    assert refused(door.admit, "GET", "/", []).status == 403


@pytest.mark.parametrize("name", ["Host", "Origin", "Content-Type", "Content-Length", "X-KYRON-Key"])
def test_a_repeated_header_is_refused_even_with_the_same_value(door, key, name):
    headers = [HOST, ORIGIN, JSON, length(), key]
    again = next((name.lower(), value) for found, value in headers if found == name)
    assert refused(door.admit, "POST", "/api/message", [*headers, again]).status == 400


# -- what is asked for -----------------------------------------------------------------------------


@pytest.mark.parametrize("target", [
    "/index.html", "//", "/app.js/", "/app.js?x", "/?x", "/#x", "/APP.JS", "/%61pp.js", "/../app.js", "/..\\startup.py",
    "/static/../startup.py", "/app.js%00", "/app.js\x00", "/C:/KYRON_WEB/app/main.py", "\\\\server\\share", "", "*",
    "app.js", "http://127.0.0.1:4710/", "/api", "/api/", "/api/message/", "/api//message", "/api/message?after=1",
    "/favicon.ico", "/webui/startup.py"])
@pytest.mark.parametrize("method", ["GET", "POST"])
def test_only_the_listed_addresses_exist(door, key, method, target):
    assert refused(door.admit, method, target, [HOST, ORIGIN, JSON, length(), key]).status == 404


@pytest.mark.parametrize("method, target", [
    ("POST", "/"), ("HEAD", "/"), ("get", "/"), ("OPTIONS", "/api/message"), ("GET", "/api/message"),
    ("GET", "/api/updates"), ("GET", "/api/cancel"), ("GET", "/api/sign-in"), ("PUT", "/api/message"), ("CONNECT", "/"), ("TRACE", "/")])
def test_every_address_has_one_method(door, key, method, target):
    assert refused(door.admit, method, target, [HOST, ORIGIN, JSON, length(), key]).status == 405


@pytest.mark.parametrize("kind", ["text/plain", "application/x-www-form-urlencoded", "multipart/form-data", "",
                                  "application/json; charset=utf-7", "application/jsonp", None])
def test_only_json_can_be_sent(door, key, kind):
    headers = [HOST, ORIGIN, length(), key] + ([] if kind is None else [("Content-Type", kind)])
    assert refused(door.admit, "POST", "/api/message", headers).status == 415


@pytest.mark.parametrize("number, status", [
    (gate.MAX_BODY + 1, 413), ("9" * 30, 413), ("-1", 400), ("+2", 400), ("2.0", 400), ("", 400), ("0x10", 400),
    (" 2", 400), ("2 ", 400), ("2,2", 400), ("1_0", 400), ("\u0662", 400), ("\u00b2", 400), (None, 411)])
def test_the_length_must_be_plain_and_small(door, key, number, status):
    headers = [HOST, ORIGIN, JSON, key] + ([] if number is None else [length(number)])
    assert refused(door.admit, "POST", "/api/message", headers).status == status


def test_the_largest_length_is_allowed(door, key):
    assert door.admit("POST", "/api/message", [HOST, ORIGIN, JSON, key, length(gate.MAX_BODY)]).length == 16384


@pytest.mark.parametrize("method, target", [("GET", "/"), ("POST", "/api/message")])
def test_a_body_without_a_plain_length_is_refused(door, key, method, target):
    headers = [HOST, ORIGIN, JSON, length(0 if method == "GET" else 2), key, ("Transfer-Encoding", "chunked")]
    assert refused(door.admit, method, target, headers).status == 400


def test_a_page_request_has_no_body(door):
    assert door.admit("GET", "/", [HOST, length(0)]).length == 0
    assert refused(door.admit, "GET", "/", [HOST, length(5)]).status == 400


# -- a recording (Web VO1) -------------------------------------------------------------------------

SOUND = "Content-Type", "application/octet-stream"


def test_a_recording_may_be_longer_than_a_message_but_only_there(door, key):
    assert door.admit("POST", "/api/voice", [HOST, ORIGIN, SOUND, key, length(gate.MAX_VOICE)]).length == 336 * 1024
    assert refused(door.admit, "POST", "/api/voice", [HOST, ORIGIN, SOUND, key, length(gate.MAX_VOICE + 1)]).status == 413
    assert refused(door.admit, "POST", "/api/message", [HOST, ORIGIN, JSON, key, length(gate.MAX_BODY + 1)]).status == 413


def test_a_recording_needs_the_key_the_own_page_and_its_kind(door, key):
    wrong = ("X-KYRON-Key", "invented")
    for headers, status in (([HOST, ORIGIN, SOUND, length()], 401), ([HOST, ORIGIN, SOUND, length(), wrong], 401),
                            ([HOST, SOUND, length(), key], 403), ([HOST, ("Origin", "https://example.com"), SOUND, length(), key], 403),
                            ([HOST, ORIGIN, JSON, length(), key], 415), ([HOST, ORIGIN, SOUND, key], 411)):
        assert refused(door.admit, "POST", "/api/voice", headers).status == status


@pytest.mark.parametrize("body, status", [(b"", 400), (b"abc", 400), (b"ab" * (gate.MAX_VOICE // 2 + 1), 413)],
                         ids=["empty", "half", "long"])
def test_a_recording_has_whole_samples(door, body, status):
    assert refused(door.sound, body).status == status and door.sound(b"abcd") == b"abcd"


# -- the code and the key --------------------------------------------------------------------------


def test_a_code_works_once(sign_in):
    code = sign_in.new_code()
    assert sign_in.knows(sign_in.exchange(code))
    error = refused(sign_in.exchange, code)
    assert (error.status, error.slow) == (401, True)


def test_a_code_ends_after_sixty_seconds(sign_in, clock):
    code = sign_in.new_code()
    clock.now += 59.9
    sign_in.exchange(code)
    late = sign_in.new_code()
    clock.now += 60
    assert refused(sign_in.exchange, late).status == 401


def test_a_new_code_replaces_the_old_one(sign_in):
    old, new = sign_in.new_code(), sign_in.new_code()
    assert old != new and refused(sign_in.exchange, old).status == 401
    assert sign_in.exchange(new)


def test_a_wrong_code_does_not_use_up_the_right_one(sign_in):
    """Else any program on this computer could keep the user out."""
    code = sign_in.new_code()
    for wrong in ("", "x", code[:-1], code + "x", code.swapcase(), "\u00e9", "\ud800"):
        assert refused(sign_in.exchange, wrong).slow
    assert sign_in.exchange(code)


def test_before_any_code_nothing_opens(sign_in):
    for code in ("", "None"):
        assert refused(sign_in.exchange, code).status == 401


def test_the_key_of_this_run_only(sign_in, clock):
    key = sign_in.exchange(sign_in.new_code())
    earlier = SignIn(clock)
    assert not sign_in.knows(earlier.exchange(earlier.new_code()))
    for wrong in ("", key[:-1], key + "x", key.swapcase(), "\u00e9", "\ud800"):
        assert not sign_in.knows(wrong)
    clock.now += 1_000_000
    assert sign_in.knows(key)


def test_the_code_is_not_the_key_and_both_are_long(sign_in):
    code = sign_in.new_code()
    key = sign_in.exchange(code)
    assert code != key and len(code) >= 43 and len(key) >= 43 and not sign_in.knows(code)


def test_only_one_of_many_simultaneous_exchanges_wins(sign_in):
    code, start, won = sign_in.new_code(), threading.Barrier(16), []

    def attempt() -> None:
        start.wait()
        try:
            won.append(sign_in.exchange(code))
        except Refused:
            pass

    threads = [threading.Thread(target=attempt) for _ in range(16)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(won) == 1


# -- what is sent ----------------------------------------------------------------------------------


@pytest.mark.parametrize("route, body, value", [
    (Route.MESSAGE, {"text": "Hallo \u00fc \u65e5 \U0001f600\n<script>\t"}, "Hallo \u00fc \u65e5 \U0001f600\n<script>\t"),
    (Route.SIGN_IN, {"code": "abc"}, "abc"), (Route.UPDATES, {"after": 0}, 0), (Route.UPDATES, {"after": 2**53}, 2**53)])
def test_the_one_value_is_returned(door, route, body, value):
    assert door.value(route, json.dumps(body).encode()) == value
    assert door.value(route, json.dumps(body, ensure_ascii=False).encode()) == value


@pytest.mark.parametrize("body", [
    b"", b"x", b"[]", b'"text"', b"null", b"{}", b'{"text":1}', b'{"text":null}', b'{"text":["a"]}', b'{"Text":"a"}',
    b'{"text":"a","more":1}', b'{"text":"a","text":"b"}', b'{"text":"a"} x', b'{"text":"a"}{"text":"b"}',
    b'\xef\xbb\xbf{"text":"a"}', b'{"text":"\xff"}', '{"text":"a"}'.encode("utf-16"), b'{"text":"\\ud800"}',
    b'{"text":"a\\u0000b"}', b'{"text":"a\\u001bb"}', b'{"text":"a\\u007fb"}', b"[" * 16000])
def test_other_message_content_is_refused(door, body):
    error = refused(door.value, Route.MESSAGE, body)
    assert (error.status, error.slow) == (400, False)


@pytest.mark.parametrize("after", ["-1", "1.0", "true", '"1"', "NaN", "Infinity", "1e3", str(2**53 + 1), "9" * 5000])
def test_other_numbers_are_refused(door, after):
    assert refused(door.value, Route.UPDATES, b'{"after":%s}' % after.encode()).status == 400


def test_content_longer_than_allowed_is_refused_whatever_was_announced(door):
    assert refused(door.value, Route.MESSAGE, b'{"text":"a"}' + b" " * gate.MAX_BODY).status == 413


def test_the_longest_message_of_eren_fits(door):
    for text in ("\U0001f600" * 2000, '"' * 2000, "\n" * 2000):  # the longest forms in which a browser sends 2,000 characters
        assert door.value(Route.MESSAGE, json.dumps({"text": text}, ensure_ascii=False).encode()) == text


@pytest.mark.parametrize("route", [Route.PAGE, Route.SCRIPT, Route.STYLE, Route.LOGO])
def test_page_files_have_no_value(door, route):
    with pytest.raises(ValueError):
        door.value(route, b"{}")


# -- what a refusal tells --------------------------------------------------------------------------


def test_a_refusal_never_repeats_what_was_sent(door, sign_in):
    mark = "PRIVATE-MARK"
    errors = [
        refused(door.admit, "GET", f"/{mark}", [HOST]), refused(door.admit, mark, "/", [HOST]),
        refused(door.admit, "GET", "/", [("Host", mark)]),
        refused(door.admit, "POST", "/api/message", [HOST, ORIGIN, JSON, length(), ("X-KYRON-Key", mark)]),
        refused(door.admit, "POST", "/api/message", [HOST, ("Origin", mark), JSON, length()]),
        refused(door.value, Route.MESSAGE, b'{"text":"%s\\u0000"}' % mark.encode()),
        refused(door.value, Route.MESSAGE, b'{"%s":1}' % mark.encode()), refused(sign_in.exchange, mark)]
    for error in errors:
        cause: BaseException | None = error
        while cause is not None:
            assert mark not in f"{cause} {cause!r} {vars(cause)}"
            cause = cause.__cause__ or (None if cause.__suppress_context__ else cause.__context__)


def test_code_and_key_are_not_shown_by_accident(sign_in, door):
    code = sign_in.new_code()
    key = sign_in.exchange(code)
    assert not any(value in f"{sign_in!r} {door!r}" for value in (code, key))


# -- the code editor (Web V1) ----------------------------------------------------------------------


def test_the_locked_frame_gets_only_its_public_files(door, key):
    """Its origin is "null", as that of any foreign page: that must open nothing of KYRON itself."""
    null = ("Origin", "null")
    admitted = door.admit("GET", "/editor/vs/loader.js", [HOST, null])
    assert (admitted.route, admitted.file, admitted.length) == (Route.EDITOR_FILE, "/editor/vs/loader.js", 0)
    for method, target in (("GET", "/"), ("GET", "/app.js"), ("GET", "/editor/"), ("POST", "/api/code"), ("POST", "/api/message")):
        assert refused(door.admit, method, target, [HOST, null, JSON, length(), key]).status == 403
    assert refused(door.admit, "GET", "/editor/vs/loader.js", [HOST, ("Origin", "https://evil.example")]).status == 403
    assert refused(door.admit, "POST", "/editor/vs/loader.js", [HOST, ORIGIN, JSON, length(), key]).status == 405


def test_code_needs_the_key_and_may_be_longer_than_a_message(door, key):
    assert door.admit("POST", "/api/code", [HOST, ORIGIN, JSON, key, length(gate.MAX_CODE)]).route is Route.CODE
    assert refused(door.admit, "POST", "/api/code", [HOST, ORIGIN, JSON, key, length(gate.MAX_CODE + 1)]).status == 413
    assert refused(door.admit, "POST", "/api/code", [HOST, ORIGIN, JSON, length()]).status == 401
    assert refused(door.admit, "POST", "/api/code", [HOST, JSON, key, length()]).status == 403
    long = "x" * (gate.MAX_BODY + 1)
    assert door.value(Route.CODE, json.dumps({"do": long}).encode()) == long
