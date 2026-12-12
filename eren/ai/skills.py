"""EREN prompts as skills (AI-010 FR-AI-05, FR-AI-08; A-4 R6 row 7).

A skill is a name, the task whose configured model it uses (``chat``,
``code`` or ``vision``) and a fixed system prompt. M9 ships one skill,
``chat``. The mechanism allows later skills; none is added here.

The ``chat`` prompt is written for KYRON. ErenAI ``Engines/ai_engine.py``
(snapshot S-ERN-1) was used as a reference for tone only; its screen and code
prompts are not carried forward (functionality register R-03).
"""

from __future__ import annotations

from dataclasses import dataclass

from eren.ai.config import TASKS
from eren.ai.provider import Message


@dataclass(frozen=True)
class Skill:
    """A named prompt bound to a task's model."""

    name: str
    task: str
    system_prompt: str

    def __post_init__(self) -> None:
        if self.task not in TASKS:
            raise ValueError("Unknown skill task.")

    def messages(self, history: list[Message], user_text: str) -> list[Message]:
        """Return the system prompt, then ``history``, then the new user message (FR-AI-08)."""
        return [Message("system", self.system_prompt), *history, Message("user", user_text)]


CHAT = Skill(
    name="chat",
    task="chat",
    system_prompt=(
        "You are EREN, the assistant inside KYRON, a personal desktop application. "
        "Answer clearly and briefly in plain text. "
        "If you do not know something, say so instead of guessing. "
        "You cannot run commands, open applications or change files: if the user asks for that, "
        "say that you can only talk here and that commands are typed as commands, "
        "and never claim that you did something."
    ),
)
