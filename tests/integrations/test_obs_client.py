"""M8 (OBS-001): credential reader and OBS client (Owner decisions M8-D2, M8-D3, M8-D5).

A fake requester stands in for OBS; the credential reader gets a fake Win32 layer.
No network connection, no real credential and no password literal is used.
"""

from __future__ import annotations

import ast
import json
import logging
from pathlib import Path

import pytest
from obsws_python.error import OBSSDKError

from integrations.obs import client as client_module
from integrations.obs import credentials as credentials_module
from integrations.obs.client import (
    DEFAULT_PORT,
    LIBRARY_LOGGERS,
    ObsAuthFailed,
    ObsClient,
    ObsConnectionLost,
    ObsCredentialMissing,
    ObsLoggingUnsafe,
    ObsRequestFailed,
    ObsUnavailable,
    default_settings_path,
    library_logging_is_safe,
    load_settings,
)
from integrations.obs.credentials import OBS_TARGET_NAME, decode_blob, read_password
from tests.integrations.fake_obs import TIMEOUT, FakeObs

SECRET = "test-" + "credential-0001"  # built at run time: not a literal secret in the source


@pytest.fixture
def silent_library():
    """What the approved LogManager fix will do: obsws-python silent up to ERROR."""
    logger = logging.getLogger("obsws_python")
    previous = logger.level
    logger.setLevel(logging.CRITICAL)
    yield
    logger.setLevel(previous)


def make(obs: FakeObs | None = None, *, password: str | None = SECRET, error: Exception | None = None,
         settings: Path | None = None) -> tuple[ObsClient, list, FakeObs]:
    obs = obs or FakeObs()
    seen: list = []

    def connect(host, port, secret, timeout):
        seen.append((host, port, secret, timeout))
        if error is not None:
            raise error
        return obs

    return ObsClient(settings, connect=connect, password=lambda: password, logging_safe=lambda: True), seen, obs


# -- credentials (M8-D3) -------------------------------------------------------------------------


def test_credential_is_read_from_the_kyron_target_and_decoded() -> None:
    asked = []
    blob = SECRET.encode("utf-16-le")  # how cmdkey stores a generic credential
    assert read_password(read=lambda target: (asked.append(target), blob)[1]) == SECRET
    assert asked == [OBS_TARGET_NAME] == ["KYRON/OBS-WebSocket"]


@pytest.mark.parametrize("blob, expected", [
    ("abc".encode("utf-16-le"), "abc"),
    ("abc".encode("utf-8"), "abc"),
    ("pässwörd".encode("utf-16-le"), "pässwörd"),
    (b"", ""),
])
def test_blob_decoding(blob: bytes, expected: str) -> None:
    assert decode_blob(blob) == expected


def test_missing_or_unreadable_credential_is_none(caplog: pytest.LogCaptureFixture) -> None:
    assert read_password(read=lambda target: None) is None
    assert read_password(read=lambda target: (_ for _ in ()).throw(OSError("no api"))) is None
    assert read_password(read=lambda target: b"") is None


def test_real_windows_reader_reports_a_missing_target_as_none() -> None:
    if not credentials_module.sys.platform.startswith("win"):
        pytest.skip("Windows only")
    assert credentials_module._read_windows("KYRON-test-target-that-does-not-exist") is None  # noqa: SLF001


# -- settings ----------------------------------------------------------------------------------


def test_settings_default_and_per_user_file(isolated_local_app_data: Path, tmp_path: Path) -> None:
    assert default_settings_path() == isolated_local_app_data / "KYRON" / "obs.json"
    assert load_settings(tmp_path / "absent.json").port == DEFAULT_PORT
    path = tmp_path / "obs.json"
    path.write_text(json.dumps({"host": "127.0.0.1", "port": 4460, "recording_root": str(tmp_path)}), encoding="utf-8")
    settings = load_settings(path)
    assert (settings.host, settings.port, settings.recording_root) == ("127.0.0.1", 4460, tmp_path)
    path.write_text(json.dumps({"port": "x", "host": 5}), encoding="utf-8")
    assert (load_settings(path).host, load_settings(path).port) == ("localhost", DEFAULT_PORT)


# -- connection --------------------------------------------------------------------------------


def test_connection_uses_settings_and_always_disconnects(tmp_path: Path) -> None:
    client, seen, obs = make(settings=tmp_path / "absent.json")
    with client.connection() as connection:
        assert connection.recording_active() is False
    assert seen == [("localhost", 4455, SECRET, 3.0)] and obs.disconnects == 1
    with pytest.raises(RuntimeError), client.connection():
        raise RuntimeError("the action failed")
    assert obs.disconnects == 2


def test_missing_credential_refuses_before_connecting() -> None:
    client, seen, _ = make(password=None)
    with pytest.raises(ObsCredentialMissing), client.connection():
        pass
    assert seen == []


@pytest.mark.parametrize("error, kind", [
    (ConnectionRefusedError("refused"), ObsUnavailable),
    (TimeoutError("slow"), ObsUnavailable),
    (TIMEOUT, ObsUnavailable),
    (OBSSDKError("authentication failed"), ObsAuthFailed),
    (ImportError("no obsws_python"), ObsUnavailable),
])
def test_connection_errors_are_typed(error: Exception, kind: type) -> None:
    client, _, _ = make(error=error)
    with pytest.raises(kind) as raised, client.connection():
        pass
    assert SECRET not in str(raised.value) and raised.value.__cause__ is None


def test_request_errors_are_typed_and_carry_no_secret() -> None:
    obs = FakeObs()
    obs.fail = {"StartRecord": 500, "StopRecord": TIMEOUT, "GetRecordStatus": ConnectionResetError("reset")}
    client, _, _ = make(obs)
    with client.connection() as connection:
        with pytest.raises(ObsRequestFailed) as failed:
            connection.start_record()
        assert failed.value.code == 500
        with pytest.raises(ObsConnectionLost):
            connection.stop_record()
        with pytest.raises(ObsConnectionLost):
            connection.recording_active()


def test_requests_use_obs_websocket_field_names(tmp_path: Path) -> None:
    obs = FakeObs(scenes=("Gameplay", "Just Chatting"), directory=str(tmp_path), start_after_polls=0)
    client, _, _ = make(obs)
    with client.connection() as connection:
        connection.start_record()
        assert connection.recording_active() is True
        assert connection.stop_record() == str(tmp_path / obs.output_name)
        assert connection.scene_names() == ["Gameplay", "Just Chatting"]
        connection.set_scene("Just Chatting")
        assert connection.current_scene() == "Just Chatting"
    assert ("SetCurrentProgramScene", {"sceneName": "Just Chatting"}) in obs.calls
    assert not hasattr(client_module.ObsConnection, "set_record_directory")  # M8-D12: OBS's folder is never changed


# -- secret safety (M8-D3; D16; V-7) ------------------------------------------------------------


def test_connection_is_refused_while_the_library_would_log_the_password() -> None:
    logging.getLogger("obsws_python").setLevel(logging.NOTSET)  # as with KYRON's root logger at INFO
    assert not library_logging_is_safe()
    client = ObsClient(connect=lambda *a: pytest.fail("must not connect"), password=lambda: SECRET)
    with pytest.raises(ObsLoggingUnsafe), client.connection():
        pass


def test_library_logging_is_safe_once_silenced(silent_library) -> None:
    assert library_logging_is_safe()
    for name in LIBRARY_LOGGERS:
        assert not logging.getLogger(name).isEnabledFor(logging.ERROR)


def test_real_library_never_reaches_kyron_logs_when_silenced(silent_library, caplog) -> None:
    """The real ReqClient logs the password at INFO; silenced, nothing is emitted (connection refused port)."""
    caplog.set_level(logging.DEBUG)
    with pytest.raises(Exception):
        client_module.connect_req_client("127.0.0.1", 1, SECRET, 0.5)  # nothing listens on port 1
    assert SECRET not in caplog.text and "obsws_python" not in caplog.text


def test_no_secret_literal_and_no_password_logging_in_the_obs_package() -> None:
    root = Path(client_module.__file__).parent
    for path in root.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "attr", "") in ("debug", "info", "warning", "error",
                                                                                  "exception", "critical"):
                assert not any(isinstance(a, ast.Name) and a.id in ("password", "secret") for a in node.args), path
        assert "print(" not in text, path
        assert not [line for line in text.splitlines() if "password=" in line.replace(" ", "")
                    and ('"' in line.split("password=")[-1][:2] or "'" in line.split("password=")[-1][:2])], path
