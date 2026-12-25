"""Web M5-E1: kinds of files by ending and first bytes."""

from __future__ import annotations

import pytest

from eren.files.kinds import _CATEGORY, _MUST_BE, category_of, fits, sniff

GOOD = {
    ".pdf": b"%PDF-1.4", ".docx": b"PK\x03\x04", ".xls": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", ".txt": b"hello", ".csv": b"\xff\xfea\x00",
    ".jpg": b"\xff\xd8\xff\xe0", ".webp": b"RIFF0000WEBP", ".heic": b"\0\0\0\x18ftypheic", ".mp4": b"\0\0\0\x18ftypisom", ".mov": b"\0\0\0\x14ftypqt  ",
    ".mkv": b"\x1a\x45\xdf\xa3", ".avi": b"RIFF0000AVI ", ".mp3": b"ID3\x04", ".wav": b"RIFF0000WAVE", ".flac": b"fLaC", ".exe": b"MZ\x90",
    ".msi": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", ".zip": b"PK\x03\x04", ".rar": b"Rar!\x1a\x07\x01", ".7z": b"7z\xbc\xaf\x27\x1c", ".tar": b"a" * 257 + b"ustar",
    ".py": b"print(1)", ".blend": b"BLENDER-v300", ".glb": b"glTF\x02", ".iso": b"\0" * 1024, ".stl": b"\0" * 84}


@pytest.mark.parametrize("ending", GOOD)
def test_what_fits(ending):
    assert category_of(ending) and fits(ending, GOOD[ending]) and fits(ending.upper(), GOOD[ending])


@pytest.mark.parametrize("ending", sorted(set(_CATEGORY) - {"exe"}))
def test_a_program_fits_no_other_ending(ending):
    assert not fits(ending, b"MZ\x90\x00" + b"\0" * 60)


@pytest.mark.parametrize("ending", [".mp4", ".zip", ".pdf", ".jpg", ".exe", ".mp3", ".docx", ".blend"])
def test_an_error_page_or_nothing_does_not_fit(ending):
    assert not fits(ending, b"<!DOCTYPE html><html>404") and not fits(ending, b"") and not fits(ending, b"\0" * 1024)


@pytest.mark.parametrize("ending", ["", ".bat", ".cmd", ".ps1", ".vbs", ".jar", ".lnk", ".scr", ".docm", ".xlsm", ".reg", ".com", ".hta", ".unknown"])
def test_what_has_no_category(ending):
    assert category_of(ending) == "" and not fits(ending, b"hello")


def test_every_ending_of_a_category_has_a_rule():
    assert set(_CATEGORY) == set(_MUST_BE) and sniff(b"\x01\x02") == "other"
