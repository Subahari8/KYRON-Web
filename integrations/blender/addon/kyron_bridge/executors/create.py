"""CREATE executor: make primitive objects through Blender's data API (r9 §4.7 rule 0c).

No ``bpy.ops`` scene operators are used, so selection, active object and mode
do not change. Every Blender call is counted as a scene-changing call and any
error from inside Blender is raised as :class:`BlenderCallError`.

Reworked from ErenAI ``Engines/BlenderBridge/Executors/create_executor.py`` and
``material_executor.py`` (snapshot S-ERN-1): ``bpy.ops`` primitive operators and
name-based lookups are replaced by data-API creation and identities.
"""

from __future__ import annotations

from typing import Any  # bpy and bmesh exist only inside Blender, so no precise type is available

COLOR_RGBA = {
    "RED": (0.8, 0.05, 0.05, 1.0), "GREEN": (0.05, 0.6, 0.1, 1.0), "BLUE": (0.05, 0.15, 0.8, 1.0),
    "BLACK": (0.02, 0.02, 0.02, 1.0), "WHITE": (0.9, 0.9, 0.9, 1.0), "YELLOW": (0.9, 0.8, 0.05, 1.0),
    "ORANGE": (0.9, 0.35, 0.02, 1.0), "PURPLE": (0.4, 0.05, 0.6, 1.0), "PINK": (0.9, 0.4, 0.6, 1.0),
    "GRAY": (0.4, 0.4, 0.4, 1.0), "BROWN": (0.35, 0.18, 0.06, 1.0),
}
# kind -> (default colour, metallic, roughness)
KIND_SURFACE = {
    "METAL": ((0.6, 0.6, 0.62, 1.0), 1.0, 0.3), "WOOD": ((0.45, 0.28, 0.12, 1.0), 0.0, 0.7),
    "GLASS": ((0.85, 0.9, 0.95, 1.0), 0.0, 0.05), "PLASTIC": ((0.8, 0.8, 0.8, 1.0), 0.0, 0.4),
    "RUBBER": ((0.1, 0.1, 0.1, 1.0), 0.0, 0.9), "STONE": ((0.45, 0.44, 0.42, 1.0), 0.0, 0.85),
    "CONCRETE": ((0.55, 0.55, 0.53, 1.0), 0.0, 0.9), "MARBLE": ((0.92, 0.92, 0.9, 1.0), 0.0, 0.2),
    "GOLD": ((1.0, 0.77, 0.34, 1.0), 1.0, 0.25), "SILVER": ((0.95, 0.95, 0.97, 1.0), 1.0, 0.2),
}
SPACING = 2.5  # metres between objects created by one command


class BlenderCallError(Exception):
    """An error raised from inside a Blender call (error_code operator_error)."""


def material_name(preset: str) -> str:
    """Return the Blender material name for a preset."""
    return f"KYRON {preset}"


def surface(preset: str) -> tuple[tuple[float, float, float, float], float, float]:
    """Return (colour, metallic, roughness) for ``COLOR``, ``KIND`` or ``COLOR_KIND``."""
    if preset in COLOR_RGBA:
        return COLOR_RGBA[preset], 0.0, 0.5
    if preset in KIND_SURFACE:
        return KIND_SURFACE[preset]
    color, _, kind = preset.partition("_")
    _, metallic, roughness = KIND_SURFACE[kind]
    return COLOR_RGBA[color], metallic, roughness


class Creator:
    """Run one CREATE command; counts scene-changing calls and remembers what it made."""

    def __init__(self, bpy: Any, bmesh: Any) -> None:
        self.bpy, self.bmesh = bpy, bmesh
        self.scene_changing_calls = 0
        self.primitive_of: dict[int, str] = {}  # object identity -> primitive it was created as

    def _call(self, function: Any, *args: Any, **kwargs: Any) -> Any:
        self.scene_changing_calls += 1
        try:
            return function(*args, **kwargs)
        except Exception as error:  # noqa: BLE001 - any error from inside Blender
            raise BlenderCallError(type(error).__name__) from error

    def _mesh(self, primitive: str) -> Any:
        bmesh = self.bmesh
        mesh = self._call(self.bpy.data.meshes.new, f"KYRON {primitive.title()}")
        bm = bmesh.new()
        try:
            if primitive == "CUBE":
                self._call(bmesh.ops.create_cube, bm, size=2.0)
            elif primitive == "SPHERE":
                self._call(bmesh.ops.create_uvsphere, bm, u_segments=32, v_segments=16, radius=1.0)
            elif primitive == "CYLINDER":
                self._call(bmesh.ops.create_cone, bm, cap_ends=True, cap_tris=False, segments=32,
                           radius1=1.0, radius2=1.0, depth=2.0)
            elif primitive == "CONE":
                self._call(bmesh.ops.create_cone, bm, cap_ends=True, cap_tris=False, segments=32,
                           radius1=1.0, radius2=0.0, depth=2.0)
            elif primitive == "PLANE":
                self._call(bmesh.ops.create_grid, bm, x_segments=1, y_segments=1, size=1.0)
            self._call(bm.to_mesh, mesh)
        finally:
            bm.free()
        return mesh

    def _material(self, preset: str) -> Any:
        name = material_name(preset)
        existing = self.bpy.data.materials.get(name)
        if existing is not None:
            return existing
        material = self._call(self.bpy.data.materials.new, name)
        color, metallic, roughness = surface(preset)
        self._call(setattr, material, "diffuse_color", color)
        self._call(setattr, material, "metallic", metallic)
        self._call(setattr, material, "roughness", roughness)
        tree = getattr(material, "node_tree", None)
        nodes = getattr(tree, "nodes", None) if tree is not None else None
        if nodes is not None:
            for node in nodes:
                if getattr(node, "type", "") == "BSDF_PRINCIPLED":
                    inputs = node.inputs
                    self._call(setattr, inputs["Base Color"], "default_value", color)
                    self._call(setattr, inputs["Metallic"], "default_value", metallic)
                    self._call(setattr, inputs["Roughness"], "default_value", roughness)
        return material

    def run(self, parameters: dict) -> None:
        """Create ``quantity`` objects of ``primitive`` with the optional material preset."""
        primitive, quantity = parameters["primitive"], parameters["quantity"]
        preset = parameters.get("material")
        material = self._material(preset) if preset is not None else None
        collection = self.bpy.context.scene.collection
        for index in range(quantity):
            mesh = self._mesh(primitive)
            if material is not None:
                self._call(mesh.materials.append, material)
            obj = self._call(self.bpy.data.objects.new, f"KYRON {primitive.title()}", mesh)
            self.primitive_of[obj.session_uid] = primitive
            self._call(setattr, obj, "location", (index * SPACING, 0.0, 0.0))
            self._call(collection.objects.link, obj)
