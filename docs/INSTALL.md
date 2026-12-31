# Installing

Running KYRON has been done only on the author's PC. On another PC, expect parts not to work.

1. Windows 11 and Python 3.12 (64 bit).
2. Put this repository in exactly `C:\KYRON_WEB\app`.
3. In PowerShell:

```powershell
Set-Location C:\KYRON_WEB\app
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes --only-binary :all: -r requirements-experimental.lock.txt
```

4. For the AI, install [Ollama](https://ollama.com) and get the models:

```powershell
ollama pull qwen3.5:4b-q4_K_M
ollama pull qwen2.5-coder:7b
```

5. KYRON checks its data folders before the first start. With an empty installation, look at them and accept them:

```powershell
.\.venv\Scripts\python.exe -m webui.maintenance folders show
.\.venv\Scripts\python.exe -m webui.maintenance folders accept
```

6. Start it, and open the link within 60 seconds:

```powershell
.\.venv\Scripts\python.exe -m webui
```

Optional: EREN's voice ([docs/speech](speech/README.md)), Python for EREN's programs ([docs/python](python/README.md)), and OBS Studio (see the manual). Without them, only these parts are missing.

Fixed folders such as `E:\Downloads`, `E:\Shared Workspace` and `C:\Kyron WorkSpace D-C` are written in the code. The prompt book has a prompt for changing that.
