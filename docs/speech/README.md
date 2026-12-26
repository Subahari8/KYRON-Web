# KYRON Web: the speech program

KYRON turns a recording into text with whisper.cpp, on this computer only. The files lie in `C:\KYRON_WEB\speech`, outside the
repository. KYRON never downloads them. It compares their checksums (`integrations/speech/whisper.py`) before every start.

| Files | Source | Licence |
|---|---|---|
| `whisper-server.exe`, `whisper.dll`, `ggml*.dll` | https://github.com/ggml-org/whisper.cpp/releases/tag/b5907, `whisper-bin-x64.zip`, SHA-256 `ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b` | MIT |
| `ggml-small.en-q5_1.bin` | https://huggingface.co/ggerganov/whisper.cpp, SHA-256 `bfdff4894dcb76bbf647d56263ea2a96645423f1669176f4844a1bf8e478ad30` | MIT |

To install them again: download both from there, compare the checksums, let Windows Defender check them, and copy only the files named
in `FILES` into the folder. No other `.exe` or `.dll` may lie there. The programs are not signed.

# EREN's voice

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
