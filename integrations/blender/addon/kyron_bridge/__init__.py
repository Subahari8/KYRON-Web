"""KYRON Bridge — Blender add-on for KYRON Desktop V1 (M6, experimental, CREATE only).

Install it once in Blender 5.1 (Edit > Preferences > Add-ons > Install from Disk)
and keep it enabled. While Blender runs, it creates primitive objects that KYRON
asks for through ``%LOCALAPPDATA%\\KYRON\\blender``. It never deletes, saves,
quits, renders or runs scripts.
"""

bl_info = {
    "name": "KYRON Bridge",
    "author": "KYRON",
    "version": (1, 0, 0),
    "blender": (5, 1, 0),
    "location": "Runs in the background",
    "description": "Creates primitive objects requested by KYRON (CREATE only)",
    "category": "System",
}


def register() -> None:
    """Start the Bridge Server timer."""
    import bpy

    from . import bridge_server

    if not bpy.app.timers.is_registered(bridge_server.tick):
        bpy.app.timers.register(bridge_server.tick, first_interval=1.0, persistent=True)


def unregister() -> None:
    """Stop the Bridge Server timer."""
    import bpy

    from . import bridge_server

    if bpy.app.timers.is_registered(bridge_server.tick):
        bpy.app.timers.unregister(bridge_server.tick)
