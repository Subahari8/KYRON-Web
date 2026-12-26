# KYRON Web: the speech program

KYRON turns a recording into text with whisper.cpp, on this computer only. The files lie in `C:\KYRON_WEB\speech`, outside the
repository. KYRON never downloads them. It compares their checksums (`integrations/speech/whisper.py`) before every start.

| Files | Source | Licence |
|---|---|---|
| `whisper-server.exe`, `whisper.dll`, `ggml*.dll` | https://github.com/ggml-org/whisper.cpp/releases/tag/b5907, `whisper-bin-x64.zip`, SHA-256 `ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b` | MIT |
| `ggml-small.en-q5_1.bin` | https://huggingface.co/ggerganov/whisper.cpp, SHA-256 `bfdff4894dcb76bbf647d56263ea2a96645423f1669176f4844a1bf8e478ad30` | MIT |

To install them again: download both from there, compare the checksums, let Windows Defender check them, and copy only the files named
in `FILES` into the folder. No other `.exe` or `.dll` may lie there. The programs are not signed.
