# KYRON Web: EREN's voice

KittenTTS 0.8 (mini), voice "Bruno", in a program of its own (`integrations/speech/speaker_program.py`). The files lie in
`C:\KYRON_WEB\speaker`: the packages below, unpacked into `lib`, and the voice in `model`. KYRON never downloads them.

| Files | Source | Licence |
|---|---|---|
| `kitten_tts_mini_v0_8.onnx`, `voices.npz` | https://huggingface.co/KittenML/kitten-tts-mini-0.8 | Apache 2.0 |
| onnxruntime 1.32.0, numpy 2.5.5, protobuf 7.37.1, flatbuffers 26.12.11, packaging 26.4 | PyPI, for Python 3.12 on Windows x64 | MIT, BSD, Apache 2.0 |
| espeakng-loader 0.2.4 with eSpeak NG | PyPI | GPL 3 (eSpeak NG); used only by the separate program |

Left out of the packages: `tests` folders, `numpy/f2py`, `onnxruntime/tools`, `onnxruntime/transformers`, `onnxruntime/quantization`, and files that end
with `.pyi`, `.lib`, `.a` or `.h`. All 721 files together have the checksum
`f20ee7da63261310fdfeb04914daf5cddb4868addf8ec13f02ebae07b794843b` (`digest_of` in `integrations/speech/speaker.py`), which is compared before
every start.

KYRON has no voice input since 2026-12-27 (Owner decision QM-1): messages are written or sent with a button, and the page itself forbids the microphone.
