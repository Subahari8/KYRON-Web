"""The add-on's copy of the KYRON Blender contract (M6; ADR-005 r9 §4.7).

Blender's own Python cannot import KYRON, so these values are copied from
``shared/contracts/blender.py``. A KYRON test (the drift test) parses this file
and fails if any value differs. Standard library only.
"""

from __future__ import annotations

CONTRACT_VERSION = "2"
UNDO_UNAVAILABLE = "Undo may not be available for this command."
OPERATIONS = ("CREATE",)
PRIMITIVES = ("CUBE", "SPHERE", "CYLINDER", "CONE", "PLANE")
COLORS = ("RED", "GREEN", "BLUE", "BLACK", "WHITE", "YELLOW", "ORANGE", "PURPLE", "PINK", "GRAY", "BROWN")
MATERIAL_KINDS = ("METAL", "WOOD", "GLASS", "PLASTIC", "RUBBER", "STONE", "CONCRETE", "MARBLE", "GOLD", "SILVER")
MAX_QUANTITY = 20
REASON_CODES = ("expired", "unsupported_version", "unsupported_operation", "invalid_parameters", "precheck_failed")
ERROR_CODES = ("operator_error", "internal_error", "postcheck_error", "postcondition_mismatch")
UNKNOWN_REASONS = ("postcheck_failed", "unclassified_changes")


def material_preset_is_valid(preset: str) -> bool:
    """Return whether ``preset`` is ``COLOR``, ``KIND`` or ``COLOR_KIND`` from the allow-lists."""
    if preset in COLORS or preset in MATERIAL_KINDS:
        return True
    color, _, kind = preset.partition("_")
    return color in COLORS and kind in MATERIAL_KINDS


def create_parameters_problem(parameters: object) -> str | None:
    """Return why CREATE ``parameters`` are invalid, or ``None`` (same rules as KYRON's contract)."""
    if not isinstance(parameters, dict):
        return "parameters must be an object"
    if set(parameters) - {"primitive", "quantity", "material"}:
        return "unknown parameter"
    if parameters.get("primitive") not in PRIMITIVES:
        return "primitive not in the allow-list"
    quantity = parameters.get("quantity")
    if not isinstance(quantity, int) or isinstance(quantity, bool) or not 1 <= quantity <= MAX_QUANTITY:
        return f"quantity must be 1 to {MAX_QUANTITY}"
    material = parameters.get("material")
    if material is not None and (not isinstance(material, str) or not material_preset_is_valid(material)):
        return "material not in the allow-list"
    return None
