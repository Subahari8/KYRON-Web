"""The Brain's structured understanding of one request: a Thought.

Reconstructed from ErenAI ``Engines/Brain/semantic_engine.py`` (commit
``3509a41``), which combined every extractor result into one dictionary. The
same twelve fields are kept, as an immutable value; ``as_dict`` returns the
source dictionary shape and key order.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Thought:
    """Everything the Brain extracted from one request; ``None`` means not found."""

    engine: str | None = None
    action: str | None = None
    target: str | None = None
    obj: str | None = None
    quantity: int | None = None
    color: str | None = None
    material: str | None = None
    modifier: str | None = None
    direction: str | None = None
    unit: str | None = None
    file_type: str | None = None
    project_type: str | None = None
    name: str | None = None  # M8 (M8-D4): a free-text name (OBS series or scene); not part of the source shape

    def as_dict(self) -> dict[str, str | int | None]:
        """Return the thought in the ErenAI source shape (key ``object`` for ``obj``)."""
        return {
            "engine": self.engine,
            "action": self.action,
            "target": self.target,
            "object": self.obj,
            "quantity": self.quantity,
            "color": self.color,
            "material": self.material,
            "modifier": self.modifier,
            "direction": self.direction,
            "unit": self.unit,
            "file_type": self.file_type,
            "project_type": self.project_type,
        }

    def found(self) -> tuple[tuple[str, str | int], ...]:
        """Return the ``(field, value)`` pairs that were found, in field order."""
        pairs = tuple((key, value) for key, value in self.as_dict().items() if value is not None)
        return pairs + ((("name", self.name),) if self.name is not None else ())
