"""Small pictures of files, as File Explorer shows them (Web K1).

Windows makes them, with the same parts and the same store as File Explorer; nothing is installed for this and the file is only
read. Which files may be looked at is decided in ``eren.engines.knowledge``. Nothing here logs a name or a path.
"""

from __future__ import annotations

import ctypes
import os
import struct
import zlib
from ctypes import POINTER, WINFUNCTYPE, byref, c_long, c_void_p, wintypes

SIDE = 192  # pixels at most, for the longer side
_ONLY_A_PICTURE = 0x8  # SIIGBF_THUMBNAILONLY: no icon of the program instead
_OK = 0


class _Guid(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]


class _Size(ctypes.Structure):
    _fields_ = [("cx", c_long), ("cy", c_long)]


class _Bitmap(ctypes.Structure):
    _fields_ = [("type", c_long), ("width", c_long), ("height", c_long), ("row", c_long), ("planes", wintypes.WORD),
                ("bits", wintypes.WORD), ("data", c_void_p)]


class _Header(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("width", c_long), ("height", c_long), ("planes", wintypes.WORD), ("bits", wintypes.WORD),
                ("rest", wintypes.DWORD * 6)]


_FACTORY = _Guid(0xBCC18B79, 0xBA16, 0x442F, (ctypes.c_ubyte * 8)(0x80, 0xC4, 0x8A, 0x59, 0xC3, 0x0C, 0x46, 0x3B))
_RELEASE = WINFUNCTYPE(wintypes.ULONG, c_void_p)
_GET_IMAGE = WINFUNCTYPE(c_long, c_void_p, _Size, ctypes.c_int, POINTER(c_void_p))


class Previews:
    """Asks Windows for one small picture at a time per thread."""

    def picture(self, path: str, side: int = SIDE) -> bytes:
        """Return a PNG picture of the file at ``path``, at most ``side`` pixels long, or nothing if Windows has none."""
        if os.environ.get("KYRON_TEST_NO_PROGRAMS"):
            return b""  # an automated test must not make Windows read a real file
        ole = ctypes.windll.ole32
        ole.CoInitializeEx.argtypes = [c_void_p, wintypes.DWORD]
        begun = ole.CoInitializeEx(None, 0x2) in (0, 1)  # on this thread only
        try:
            return _picture(path, side)
        finally:
            if begun:
                ole.CoUninitialize()


def _picture(path: str, side: int) -> bytes:
    make = ctypes.windll.shell32.SHCreateItemFromParsingName
    make.argtypes = [wintypes.LPCWSTR, c_void_p, POINTER(_Guid), POINTER(c_void_p)]
    item, bitmap = c_void_p(), c_void_p()
    if make(path, None, byref(_FACTORY), byref(item)) != _OK or not item:
        return b""
    table = ctypes.cast(ctypes.cast(item, POINTER(c_void_p))[0], POINTER(c_void_p))
    try:
        if _GET_IMAGE(table[3])(item, _Size(side, side), _ONLY_A_PICTURE, byref(bitmap)) != _OK or not bitmap:
            return b""
    finally:
        _RELEASE(table[2])(item)
    try:
        return _png(bitmap, side)
    finally:
        ctypes.windll.gdi32.DeleteObject(bitmap)


def _png(bitmap: c_void_p, side: int) -> bytes:
    gdi, user = ctypes.windll.gdi32, ctypes.windll.user32
    facts = _Bitmap()
    gdi.GetObjectW.argtypes = [c_void_p, ctypes.c_int, c_void_p]
    if not gdi.GetObjectW(bitmap, ctypes.sizeof(facts), byref(facts)):
        return b""
    width, height = facts.width, abs(facts.height)
    if not 0 < width <= 2 * side or not 0 < height <= 2 * side:
        return b""
    header = _Header(ctypes.sizeof(_Header), width, -height, 1, 32)  # the first line first
    pixels = ctypes.create_string_buffer(width * height * 4)
    user.GetDC.restype, user.GetDC.argtypes = c_void_p, [c_void_p]
    user.ReleaseDC.argtypes = [c_void_p, c_void_p]
    gdi.GetDIBits.argtypes = [c_void_p, c_void_p, wintypes.UINT, wintypes.UINT, c_void_p, c_void_p, wintypes.UINT]
    screen = user.GetDC(None)
    try:
        if gdi.GetDIBits(screen, bitmap, 0, height, pixels, byref(header), 0) != height:
            return b""
    finally:
        user.ReleaseDC(None, screen)
    return png(width, height, pixels.raw)


def png(width: int, height: int, pixels: bytes) -> bytes:
    """Return ``pixels`` (blue, green, red, unused; the first line first) as a PNG picture without see-through parts."""
    colours = bytearray(width * height * 3)
    colours[0::3], colours[1::3], colours[2::3] = pixels[2::4], pixels[1::4], pixels[0::4]
    row = width * 3
    lines = b"".join(b"\0" + colours[at:at + row] for at in range(0, len(colours), row))

    def part(name: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    return (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + part(b"IDAT", zlib.compress(lines, 6)) + part(b"IEND", b""))
