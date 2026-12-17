"""EX-004 (M12): web command parser, site list, address rules, opening, answers and privacy.

Specification v0.1.1: T-01, T-02 (parser), T-06 to T-12, T-13 (module), T-14.
A fake opener records addresses. No browser is started.
"""

from __future__ import annotations

import ast
import json
import logging
import webbrowser
from pathlib import Path

import pytest

from eren.engines import web as web_module
from eren.engines.web import (
    DEFAULT_SITES,
    MAX_SEARCH_LENGTH,
    WebAction,
    WebCommands,
    WebRequest,
    WebStatus,
    address_allowed,
    default_config_path,
    parse,
)

SOURCE = Path(web_module.__file__)
OPEN, SEARCH, HELP, ADDRESS = WebAction.OPEN, WebAction.SEARCH, WebAction.SEARCH_HELP, WebAction.TYPED_ADDRESS


class Opener:
    def __init__(self, result: bool = True, error: Exception | None = None) -> None:
        self.result, self.error, self.addresses = result, error, []

    def __call__(self, address: str) -> bool:
        self.addresses.append(address)
        if self.error is not None:
            raise self.error
        return self.result


def make(tmp_path: Path, sites: object = None, opener: Opener | None = None, *, raw: bytes | None = None):
    path = tmp_path / "KYRON" / "web.json"
    if raw is not None or sites is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw if raw is not None else json.dumps({"sites": sites}).encode("utf-8"))
    opener = opener if opener is not None else Opener()
    return WebCommands(path, opener=opener), opener, path


# -- T-01, T-02 parser ---------------------------------------------------------------------------


@pytest.mark.parametrize("text, expected", [
    ("open youtube", WebRequest(OPEN, "youtube")),
    ("  Launch   My  Blog! ", WebRequest(OPEN, "My Blog")),
    ("please start gmail.", WebRequest(OPEN, "gmail")),
    ("search google for weather", WebRequest(SEARCH, "weather", "Google")),
    ("Please SEARCH YouTube for  cats   and dogs?", WebRequest(SEARCH, "cats and dogs?", "YouTube")),
    ("search for tea on google", WebRequest(SEARCH, "tea", "Google")),
    ("search for obs scenes on YouTube", WebRequest(SEARCH, "obs scenes", "YouTube")),
    ("search google for cats on youtube", WebRequest(SEARCH, "cats on youtube", "Google")),
    ("search google for cats and open blender", WebRequest(SEARCH, "cats and open blender", "Google")),
    ("search google for why cats do not swim", WebRequest(SEARCH, "why cats do not swim", "Google")),
    ("search google", WebRequest(HELP)),
    ("search youtube for", WebRequest(HELP)),
    ("open https://example.com", WebRequest(ADDRESS)),
    ("open file:///c:/x.exe", WebRequest(ADDRESS)),
    ("start www.example.com", WebRequest(ADDRESS)),
])
def test_t01_t02_supported_forms(text: str, expected: WebRequest) -> None:
    assert parse(text) == expected


@pytest.mark.parametrize("text", [
    "don't open youtube", "never open youtube", "please do not open gmail", "do not search google for cats",
    "close youtube", "go to youtube", "google cats", "search the web for cats", "what is google",
    "open blender and search google for cats ok but https", "i want to open youtube", "opening youtube", "open", "",
    "search for cats on google and open blender", "can you search google for cats",
])
def test_t01_everything_else_is_not_a_supported_form(text: str) -> None:
    request = parse(text)
    assert request is None or request.action is OPEN  # an open form still needs a listed name


# -- T-06, T-07 site list ------------------------------------------------------------------------


def test_default_path_is_per_user(isolated_local_app_data: Path) -> None:
    assert default_config_path() == isolated_local_app_data / "KYRON" / "web.json"


def test_t06_names_ignore_case_and_edits_apply_at_once(tmp_path: Path) -> None:
    web, opener, path = make(tmp_path, {"My Blog": "https://blog.example.com"})
    answer = web.answer("open my  BLOG")
    assert (answer.status, answer.message) == (WebStatus.COMPLETED, "Asked your browser to open My Blog.")
    path.write_text(json.dumps({"sites": {"News": "https://news.example.com"}}), encoding="utf-8")
    assert web.answer("open my blog") is None and web.answer("open news").reason == "opened"
    assert opener.addresses == ["https://blog.example.com", "https://news.example.com"]


def test_t06_unlisted_names_are_not_web_commands(tmp_path: Path) -> None:
    web, opener, path = make(tmp_path)
    assert web.answer("open github") is None and web.answer("open my project") is None
    assert opener.addresses == [] and not path.exists()


@pytest.mark.parametrize("raw", [
    b"{broken", b"\xff\xfe\x00", b"[]", b"{}", b'{"sites": []}', b'{"sites": {"": "https://a.com"}}',
    json.dumps({"sites": {"x" * 41: "https://a.com"}}).encode(),
    json.dumps({"sites": {f"s{i}": "https://a.com" for i in range(101)}}).encode(),
    b'{"sites": {"News": "https://a.com", "news": "https://b.com"}}',
    b'{"sites": {"News": "https://a.com", "News": "https://b.com"}}',
])
def test_t06_t07_unusable_list_opens_nothing_and_is_never_changed(tmp_path: Path, raw: bytes) -> None:
    web, opener, path = make(tmp_path, raw=raw)
    answer = web.answer("open youtube")
    assert (answer.status, answer.reason) == (WebStatus.UNSUPPORTED, "settings_unusable")
    assert answer.message == f"Your site list could not be read, so nothing was opened. Please check {path}."
    assert web.answer("open my project") is None  # not a known site name: today's answer
    assert web.answer("search google for tea").reason == "searched"  # searches do not need the list
    web.answer("open https://example.com")
    assert path.read_bytes() == raw and opener.addresses == ["https://www.google.com/search?q=tea"]


def test_t06_limits_are_inclusive(tmp_path: Path) -> None:
    sites = {f"s{i}": "https://a.com" for i in range(99)} | {"y" * 40: "https://b.com"}
    web, opener, _ = make(tmp_path, sites)
    assert web.answer("open " + "y" * 40).reason == "opened" and opener.addresses == ["https://b.com"]


def test_t07_first_use_creates_the_six_sites_once(tmp_path: Path) -> None:
    web, opener, path = make(tmp_path)
    assert web.answer("open Gmail").message == "Asked your browser to open Gmail."
    assert json.loads(path.read_text(encoding="utf-8")) == {"sites": dict(DEFAULT_SITES)}
    assert set(DEFAULT_SITES) == {"Google", "YouTube", "ChatGPT", "Gmail", "Instagram", "Facebook"}
    assert [p.name for p in path.parent.iterdir()] == ["web.json"]
    before = path.read_bytes()
    web.answer("open youtube")
    assert path.read_bytes() == before and opener.addresses == ["https://mail.google.com", "https://www.youtube.com"]


def test_t07_searches_create_no_file(tmp_path: Path) -> None:
    web, _, path = make(tmp_path)
    web.answer("search google for tea")
    assert not path.exists()


def test_t07_a_file_that_appears_meanwhile_is_kept(tmp_path: Path) -> None:
    path = tmp_path / "web.json"
    path.write_bytes(b"mine")
    with pytest.raises(OSError):
        web_module.create_config(path)
    assert path.read_bytes() == b"mine" and [p.name for p in tmp_path.iterdir()] == ["web.json"]


def test_t07_a_folder_that_cannot_be_created_opens_nothing(tmp_path: Path) -> None:
    (tmp_path / "KYRON").write_bytes(b"a file")
    web, opener, _ = make(tmp_path)
    assert web.answer("open youtube").reason == "settings_unusable" and opener.addresses == []


# -- T-08 address rules --------------------------------------------------------------------------

ALLOWED = [*DEFAULT_SITES.values(), "https://github.com/a/b?c=d&e#f", "HTTPS://Example.COM/x", "https://xn--e1afmkfd.com",
           "https://example.xn--p1ai", "https://" + "a" * 63 + ".com", "https://home.example.com", "https://a.co?x=http://b"]
REFUSED = [
    "http://example.com", "file:///c:/x.exe", "C:\\Windows\\System32\\calc.exe", "c:/x.exe", "calc.exe", "\\\\server\\x",
    "//server/x", "javascript:alert(1)", "data:text/html,x", "ms-settings:", "ftp://a.com", "shell:startup",
    "https:example.com", "https:/example.com", "https:///example.com", "https://", "https://?q=a.com", "https",
    # local names
    "https://localhost", "https://router", "https://a.localhost", "https://r.local", "https://n.localdomain",
    "https://x.internal", "https://x.intranet", "https://x.private", "https://x.corp", "https://x.home", "https://nas.lan",
    "https://x.test", "https://x.home.arpa", "https://NAS.LAN",
    # IP addresses in every notation
    "https://127.0.0.1", "https://127.0.0.1.", "https://127.1", "https://2130706433", "https://0x7f000001",
    "https://0x7f.0.0.0x1", "https://0177.0.0.1", "https://192.168.1.1/x", "https://[::1]", "https://[::ffff:127.0.0.1]",
    "https://[::1", "https://%31%32%37.0.0.1", "https://\uff11\uff12\uff17.0.0.1", "https://127\u30020\u30020\u30021",
    # credentials and ports
    "https://u:p@x.com", "https://@x.com", "https://good.com@evil.com", "https://x.com:443", "https://x.com:", "https://x.com:99999",
    # malformed names
    "https://-a.com", "https://a-.com", "https://a..com", "https://.a.com", "https://a.com.", "https://a_b.com",
    "https://" + "a" * 64 + ".com", "https://" + "a." * 126 + "aa.com", "https://a.c", "https://a.1com", "https://a%2ecom.com",
    # characters and length
    "https://a b.com", " https://a.com", "https://a.com ", "https://a.com\n", "https://a.com\t/x", "https://a.com\x00",
    "https://a.com\\@b.com", "https://\u0430.com", "https://a.com/" + "x" * 2000, "",
]


@pytest.mark.parametrize("address", ALLOWED)
def test_t08_allowed_addresses(address: str) -> None:
    assert address_allowed(address)


@pytest.mark.parametrize("address", [*REFUSED, None, 5, ["https://a.com"], {"a": 1}])
def test_t08_refused_addresses_from_a_tampered_list_never_reach_the_opener(tmp_path: Path, address: object) -> None:
    web, opener, path = make(tmp_path, {"YouTube": address, "Fine": "https://fine.example.com"})
    answer = web.answer("open youtube")
    assert (answer.status, answer.reason) == (WebStatus.UNSUPPORTED, "address_refused") and opener.addresses == []
    assert answer.message == ("The address for YouTube in your list is not allowed (only https websites), so nothing was "
                              f"opened. Please check {path}.")
    assert web.answer("open fine").reason == "opened"


def test_t08_the_opener_receives_exactly_the_checked_text(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    checked: list[object] = []
    real = web_module.address_allowed
    monkeypatch.setattr(web_module, "address_allowed", lambda a: (checked.append(a), real(a))[1])
    web, opener, _ = make(tmp_path, {"Fine": "https://Fine.example.com/A?b=C"})
    web.answer("open fine")
    web.answer("search google for tea")
    assert checked == opener.addresses == ["https://Fine.example.com/A?b=C", "https://www.google.com/search?q=tea"]


# -- T-09 search ----------------------------------------------------------------------------------


@pytest.mark.parametrize("text, encoded", [
    ("blender tutorials", "blender+tutorials"), ("c++ & c# 100%?", "c%2B%2B+%26+c%23+100%25%3F"),
    ('say "hi" \'x\'', "say+%22hi%22+%27x%27"), ("https://evil.com/@#?", "https%3A%2F%2Fevil.com%2F%40%23%3F"),
    ("a\\b", "a%5Cb"), ("தமிழ்", "%E0%AE%A4%E0%AE%AE%E0%AE%BF%E0%AE%B4%E0%AF%8D"), ("\ud800", "%3F"),
])
def test_t09_search_text_is_encoded_and_cannot_change_the_site(tmp_path: Path, text: str, encoded: str) -> None:
    web, opener, _ = make(tmp_path)
    assert web.answer(f"search google for {text}").message == "Asked your browser to search Google."
    assert web.answer(f"search for {text} on youtube").message == "Asked your browser to search YouTube."
    assert opener.addresses == ["https://www.google.com/search?q=" + encoded,
                                "https://www.youtube.com/results?search_query=" + encoded]


def test_t09_search_length_limit(tmp_path: Path) -> None:
    web, opener, _ = make(tmp_path)
    assert web.answer("search google for " + "த" * MAX_SEARCH_LENGTH).reason == "searched"
    assert MAX_SEARCH_LENGTH == 200 and len(opener.addresses) == 1
    answer = web.answer("search google for " + "x" * 201)
    assert (answer.status, answer.reason) == (WebStatus.UNSUPPORTED, "too_long") and len(opener.addresses) == 1


# -- T-10 typed addresses, T-11 browser failure --------------------------------------------------


@pytest.mark.parametrize("text", ["open https://example.com", "launch http://a.com", "open file:///c:/x.exe", "start www.a.com"])
def test_t10_typed_addresses_are_refused_and_the_list_exists_to_edit(tmp_path: Path, text: str) -> None:
    web, opener, path = make(tmp_path)
    answer = web.answer(text)
    assert (answer.status, answer.reason) == (WebStatus.UNSUPPORTED, "typed_address") and opener.addresses == []
    assert answer.message == (f"I only open sites from your list, so nothing was opened. You can add a site to {path}.")
    assert path.is_file()


@pytest.mark.parametrize("opener", [Opener(False), Opener(error=webbrowser.Error("x")), Opener(error=OSError("x"))])
def test_t11_browser_failure_is_an_error(tmp_path: Path, opener: Opener) -> None:
    web, _, _ = make(tmp_path, opener=opener)
    for text in ("open youtube", "search google for tea"):
        answer = web.answer(text)
        assert (answer.status, answer.reason, answer.message) == (
            WebStatus.ERROR, "browser_failed", "Windows could not open your browser.")


def test_default_opener_is_the_standard_library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []
    monkeypatch.setattr(webbrowser, "open", lambda address: (seen.append(address), True)[1])
    assert WebCommands(tmp_path / "web.json").answer("open youtube").reason == "opened"
    assert seen == ["https://www.youtube.com"]


# -- T-12 answers, T-13 logs, T-14 source limits -------------------------------------------------


def test_t12_no_answer_claims_that_a_page_opened_or_loaded(tmp_path: Path) -> None:
    web, _, _ = make(tmp_path)
    failing, _, _ = make(tmp_path, opener=Opener(False))
    help_answer = web.answer("search youtube")
    assert (help_answer.status, help_answer.reason, help_answer.message) == (
        WebStatus.UNSUPPORTED, "help", "Tell me what to search for, for example: search youtube for blender tutorials.")
    answers = [help_answer, web.answer("open youtube"), web.answer("search google for tea"), web.answer("open www.a.com"),
               web.answer("search google for " + "x" * 201), failing.answer("open youtube")]
    for answer in answers:
        lowered = answer.message.lower()
        assert "loaded" not in lowered and "is open" not in lowered and "has opened" not in lowered
        assert "opened" not in lowered or "nothing was opened" in lowered


def test_t13_module_logs_no_content(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    web, _, path = make(tmp_path, {"Private Site": "https://private.example.com", "Bad": "http://bad.example.com"})
    for text in ("open private site", "open bad", "search google for private words", "open https://typed.example.com"):
        web.answer(text)
    path.write_bytes(b"{private broken")
    web.answer("open youtube")
    text = caplog.text.lower()
    assert "private" not in text and "example.com" not in text and "bad" not in text and str(tmp_path).lower() not in text


def test_t14_module_imports_and_execution_limits() -> None:
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    modules = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    modules |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert modules <= {"__future__", "collections.abc", "dataclasses", "enum", "json", "logging", "os", "pathlib", "re",
                       "urllib.parse", "webbrowser"}
    names = {getattr(n, "attr", None) or getattr(n, "id", None) for n in ast.walk(tree)}
    assert not names & {"startfile", "system", "popen", "execv", "spawnl", "spawnv", "eval", "exec", "__import__",
                        "import_module", "urlopen", "compile_command"}


def test_t14_no_other_module_opens_a_browser() -> None:
    root = SOURCE.parents[2]
    users = [p.relative_to(root).as_posix() for folder in ("eren", "desktop", "integrations", "shared")
             for p in (root / folder).rglob("*.py") if "import webbrowser" in p.read_text(encoding="utf-8")]
    assert users == ["eren/engines/web.py"]
    for path in (root / "eren" / "ai").glob("*.py"):  # the chat model cannot reach web commands
        assert "engines" not in path.read_text(encoding="utf-8")
