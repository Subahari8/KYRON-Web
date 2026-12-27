# KYRON Web: Python for the programs that EREN writes

Programs of EREN run in a Windows AppContainer (`integrations/code/lock.py`). They may read only this Python, `C:\KYRON_WEB\python`, and change only
their own folder. It lies outside the repository.

It is a copy of the user's Python 3.12.10 for Windows x64 from python.org (licence: PSF, `LICENSE.txt` lies beside it): `python.exe`, `python3.dll`,
`python312.dll`, `vcruntime140*.dll`, `DLLs`, `Lib` and `tcl`. Left out: `site-packages`, `test`, `tests`, `idlelib`, `ensurepip`, `turtledemo`, `venv`, `lib2to3`,
`pydoc_data`, `_test*.pyd`, `tcl/nmake`, `*.lib`, `*.ico`, `*.cat`, `*.pyi`. Also left out: `ctypes` (`Lib/ctypes`, `_ctypes*.pyd`,
`libffi-8.dll`), because a program could use it to take a picture of the screen, which the container does not forbid. Then its own `compileall` has made the compiled files.

All 2,336 files together have the checksum `02c74c1664b4cbf59bc17eccd4794ed132c280f6f1cabc8f9037a467525c94e2` (`digest_of` in `integrations/code/lock.py`). KYRON
compares it once in every run, before the first program. KYRON itself never uses this Python.
