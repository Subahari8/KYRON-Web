"""Which kind a downloaded file is, by its ending **and** its first bytes (Web M5-E1).

An ending is only a name. A web page that calls itself "film.mp4", or a program that calls itself "photo.jpg", does not
fit and is not sorted. Kinds that can hide a program (scripts, macro documents, Java) are in no category on purpose.
"""

from __future__ import annotations

HEAD = 1024  # bytes that are looked at

CATEGORIES: dict[str, str] = {
    "Documents": "pdf docx xlsx pptx doc xls ppt txt md csv rtf odt ods odp epub",
    "Images": "png jpg jpeg gif bmp webp svg tif tiff ico psd heic",
    "Videos": "mp4 mkv mov avi webm m4v wmv mpg mpeg",
    "Audio": "mp3 wav flac m4a ogg aac opus wma aif aiff",
    "Installers": "exe msi msix msixbundle appx",
    "Archives": "zip rar 7z gz tgz tar bz2 xz iso",
    "Development": "py js ts json html htm css xml yaml yml java c cpp h cs go rs sql ipynb toml",
    "Blender": "blend fbx obj glb gltf stl usdz abc hdr exr",
}
_CATEGORY = {ending: category for category, endings in CATEGORIES.items() for ending in endings.split()}

_STARTS = (  # what a file begins with
    ("pdf", b"%PDF-"), ("png", b"\x89PNG\r\n\x1a\n"), ("jpeg", b"\xff\xd8\xff"), ("gif", b"GIF8"), ("bmp", b"BM"),
    ("tiff", b"II*\x00"), ("tiff", b"MM\x00*"), ("psd", b"8BPS"), ("ico", b"\x00\x00\x01\x00"), ("matroska", b"\x1a\x45\xdf\xa3"),
    ("asf", b"\x30\x26\xb2\x75\x8e\x66\xcf\x11"), ("mpeg", b"\x00\x00\x01"), ("flac", b"fLaC"), ("ogg", b"OggS"), ("mp3", b"ID3"),
    ("program", b"MZ"), ("ole", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"), ("zip", b"PK\x03\x04"), ("zip", b"PK\x05\x06"),
    ("rar", b"Rar!\x1a\x07"), ("7z", b"7z\xbc\xaf\x27\x1c"), ("gzip", b"\x1f\x8b"), ("bzip2", b"BZh"), ("xz", b"\xfd7zXZ\x00"),
    ("rtf", b"{\\rtf"), ("blend", b"BLENDER"), ("zstd", b"\x28\xb5\x2f\xfd"), ("fbx", b"Kaydara FBX"), ("glb", b"glTF"),
    ("abc", b"Ogawa"), ("hdr", b"#?R"), ("exr", b"\x76\x2f\x31\x01"))
_MUST_BE: dict[str, frozenset[str]] = {}
for _endings, _kinds in (
        ("pdf", "pdf"), ("docx xlsx pptx odt ods odp epub msix msixbundle appx zip usdz", "zip"), ("doc xls ppt msi", "ole"),
        ("rtf", "rtf"), ("png", "png"), ("jpg jpeg", "jpeg"), ("gif", "gif"), ("bmp", "bmp"), ("webp", "webp"), ("tif tiff", "tiff"),
        ("ico", "ico"), ("psd", "psd"), ("mp4 mov m4v m4a heic", "mp4"), ("mkv webm", "matroska"), ("avi", "avi"), ("wmv wma", "asf"),
        ("mpg mpeg", "mpeg"), ("mp3", "mp3 frames"), ("aac", "frames mp3"), ("wav", "wav"), ("flac", "flac"), ("ogg opus", "ogg"),
        ("aif aiff", "aiff"), ("exe", "program"), ("rar", "rar"), ("7z", "7z"), ("gz tgz", "gzip"), ("bz2", "bzip2"), ("xz", "xz"),
        ("tar", "tar"), ("blend", "blend gzip zstd"), ("fbx", "fbx text"), ("glb", "glb"), ("abc", "abc other"), ("hdr", "hdr"),
        ("exr", "exr"), ("svg txt md csv obj gltf", "text"), (CATEGORIES["Development"], "text"), ("stl iso", "text other")):
    _MUST_BE.update(dict.fromkeys(_endings.split(), frozenset(_kinds.split())))


def category_of(ending: str) -> str:
    """Return the category for files with this ``ending`` (".pdf"), or an empty text."""
    return _CATEGORY.get(ending.lower().lstrip("."), "")


def fits(ending: str, head: bytes) -> bool:
    """Whether a file that begins with ``head`` can be what its ``ending`` says."""
    return sniff(head) in _MUST_BE.get(ending.lower().lstrip("."), frozenset())


def sniff(head: bytes) -> str:
    """Return what a file with this beginning is, as far as it can be told: a kind, ``text`` or ``other``."""
    for kind, start in _STARTS:
        if head.startswith(start):
            return kind
    if head[4:8] == b"ftyp":
        return "mp4"
    if head[:4] == b"RIFF" and head[8:12] in (b"WAVE", b"AVI ", b"WEBP"):
        return {b"WAVE": "wav", b"AVI ": "avi", b"WEBP": "webp"}[head[8:12]]
    if head[:4] == b"FORM" and head[8:12] in (b"AIFF", b"AIFC"):
        return "aiff"
    if head[257:262] == b"ustar":
        return "tar"
    if len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0 and head[:2] not in (b"\xff\xfe", b"\xff\xff"):
        return "frames"  # of MP3 or AAC
    if head.startswith((b"\xff\xfe", b"\xfe\xff")) or (head and b"\x00" not in head):
        return "text" if _is_text(head) else "other"
    return "other"


def _is_text(head: bytes) -> bool:
    if head.startswith((b"\xff\xfe", b"\xfe\xff")):
        return True
    strange = sum(byte < 32 and byte not in (9, 10, 12, 13, 27) for byte in head)
    return strange == 0
