"""KYRON workspace names, in navigation order.

The V1 workspaces recorded in the Master Context (§F.1): Home, Create,
Develop, Record, Learn, Projects and System. Only Home has content in M2;
the others are placeholders until their own modules.
"""

from __future__ import annotations

HOME = "Home"
CREATE = "Create"
DEVELOP = "Develop"
RECORD = "Record"
LEARN = "Learn"
PROJECTS = "Projects"
SYSTEM = "System"

WORKSPACES: tuple[str, ...] = (HOME, CREATE, DEVELOP, RECORD, LEARN, PROJECTS, SYSTEM)
