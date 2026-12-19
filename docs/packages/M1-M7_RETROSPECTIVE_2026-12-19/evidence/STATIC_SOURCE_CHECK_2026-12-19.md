# Static Source Check at the As-built Commits (retrospective, 2026-12-19)

Read-only analysis of the source text from Git. **No KYRON code and no test was executed.**

**Checked:** layer direction; `eren` only through `eren.core`; Qt only in `desktop`; `bpy` only in the add-on; third-party imports in `shared` and `integrations`; type hints on every function; module docstrings; TODO comments; `print`, `eval`, `exec`, `os.system`, `os._exit`; `terminate`, `kill`; logging handler changes; bare `except`; line endings.

**Not checked:** readability, duplicated or dead code, naming, consistent formatting. These need a reviewer.

~~~~text
M1: 5 source files, 32 functions, 49 test functions, findings 0
M2: 9 source files, 23 functions, 53 test functions, findings 0
M3: 10 source files, 84 functions, 64 test functions, findings 0
M4: 6 source files, 50 functions, 66 test functions, findings 0
M5: 6 source files, 49 functions, 61 test functions, findings 0
M6: 16 source files, 159 functions, 156 test functions, findings 10
    integrations/blender/addon/kyron_bridge/adapter.py:50 snapshot: missing hints ['bpy']
    integrations/blender/addon/kyron_bridge/adapter.py:112 push_undo: missing hints ['bpy']
    integrations/blender/addon/kyron_bridge/adapter.py:123 _undo_step: missing hints ['bpy']
    integrations/blender/addon/kyron_bridge/adapter.py:132 handle: missing hints ['bpy', 'bmesh']
    integrations/blender/addon/kyron_bridge/adapter.py:176 _after_changes: missing hints ['bpy']
    integrations/blender/addon/kyron_bridge/bridge_server.py:78 process_one: missing hints ['bpy', 'bmesh']
    integrations/blender/addon/kyron_bridge/executors/create.py:54 __init__: missing hints ['bpy', 'bmesh']
    integrations/blender/addon/kyron_bridge/executors/create.py:59 _call: missing hints ['function', 'args', 'kwargs'] return
    integrations/blender/addon/kyron_bridge/executors/create.py:66 _mesh: missing hints [] return
    integrations/blender/addon/kyron_bridge/executors/create.py:88 _material: missing hints [] return
M7: 4 source files, 46 functions, 73 test functions, findings 0
~~~~

"Test functions" counts functions in the module's file list. One function can run as several tests.
