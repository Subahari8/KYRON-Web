"""Web K1: small pictures from Windows. The real Windows is asked only on request (``KYRON_REAL_WINDOWS=1``), about invented pictures."""

from __future__ import annotations

import os
import struct
import zlib

import pytest

from integrations.windows.previews import SIDE, Previews, png

REAL = pytest.mark.skipif(os.environ.get("KYRON_REAL_WINDOWS") != "1", reason="reads from the real Windows, only on request")


def pixels(data: bytes) -> tuple[int, int, bytes]:
    width, height = struct.unpack(">II", data[16:24])
    at = data.index(b"IDAT")
    return width, height, zlib.decompress(data[at + 4:at + 4 + struct.unpack(">I", data[at - 4:at])[0]])


def test_a_png_holds_the_right_colours():
    data = png(2, 2, bytes((1, 2, 3, 0, 4, 5, 6, 0, 7, 8, 9, 0, 10, 11, 12, 0)))  # blue, green, red, unused
    assert data.startswith(b"\x89PNG\r\n\x1a\n") and pixels(data) == (2, 2, bytes((0, 3, 2, 1, 6, 5, 4, 0, 9, 8, 7, 12, 11, 10)))


def test_an_automated_test_asks_no_windows(tmp_path):
    (tmp_path / "a.png").write_bytes(png(8, 8, bytes(256)))
    assert os.environ.get("KYRON_TEST_NO_PROGRAMS") and Previews().picture(str(tmp_path / "a.png")) == b""


@REAL
def test_the_real_windows(tmp_path, monkeypatch):
    monkeypatch.delenv("KYRON_TEST_NO_PROGRAMS")
    (tmp_path / "Bild ü.png").write_bytes(png(640, 360, bytes((10, 20, 200, 0)) * (640 * 360)))
    (tmp_path / "broken.png").write_bytes(b"\x89PNG\r\n\x1a\nbroken")
    width, height, colours = pixels(Previews().picture(str(tmp_path / "Bild ü.png")))
    assert (width, height) == (SIDE, SIDE * 360 // 640) and abs(colours[1] - 200) < 4 and abs(colours[3] - 10) < 4
    assert Previews().picture(str(tmp_path / "broken.png")) == Previews().picture(str(tmp_path / "none.png")) == b""
