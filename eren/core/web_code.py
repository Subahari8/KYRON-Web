"""The code projects for the page (Web V1). Called on the threads of the page's server.

``do`` understands a few fixed words with numbers that the page was given. What the user types is only ever a folder to choose,
a name for something new, or the text of a file. Everything here is done by the user on the page, not by EREN.
"""

from __future__ import annotations

import re
from dataclasses import asdict

from eren.engines.code import CodeProblem, CodeProjects

_NUMBER = r"([1-9][0-9]{0,8})"
_SAVE = re.compile(_NUMBER + r" ([0-9a-f]{64})\n(.*)", re.DOTALL)
_NAMED = re.compile(_NUMBER + r" (.{1,200})")
_LINE = re.compile(_NUMBER + r" ([0-9]{1,7})")
_PLAIN = re.compile(_NUMBER)
NOT_NOW: dict[str, object] = {"problem": "This is not possible now.", "projects": [], "recent": []}


class CodeControl:
    """What the page may do with the user's code projects."""

    def __init__(self, projects: CodeProjects) -> None:
        self._projects = projects

    def do(self, what: str) -> dict[str, object]:
        """Do one thing and return its result, or a ``problem`` in words for the user.

        Raises:
            ValueError: If ``what`` is not understood.
        """
        word, _, rest = what.partition(" ")
        try:
            return self._do(word, rest)
        except CodeProblem as problem:
            return {"problem": str(problem)}

    def _do(self, word: str, rest: str) -> dict[str, object]:
        projects = self._projects
        if word == "show" and not rest:
            return self._state()
        if word == "add" and rest:
            projects.add(rest)
            return self._state()
        if word == "new" and rest:
            projects.make(rest)
            return self._state()
        if word == "save" and (match := _SAVE.fullmatch(rest)):
            return {"mark": projects.save(int(match[1]), match[2], match[3])}
        if word == "file" and (match := _NAMED.fullmatch(rest)):
            return {"key": projects.new_file(int(match[1]), match[2])}
        if word == "vscode" and (match := _LINE.fullmatch(rest)):
            projects.in_vscode(int(match[1]), int(match[2]))
            return {}
        if match := _PLAIN.fullmatch(rest):
            key = int(match[1])
            if word == "folder":
                lines, more = projects.look(key)
                return {"lines": [asdict(line) for line in lines], "more": more}
            if word == "open":
                return asdict(projects.read(key))
            if word == "project":
                projects.use(key)
                return self._state()
            if word == "forget":
                projects.forget(key)
                return self._state()
        raise ValueError("not understood")

    def _state(self) -> dict[str, object]:
        """The projects, the present one first, and its files opened last."""
        now = self._projects.projects()
        number = self._projects.number
        return {"projects": [{"key": number(one.folder), "name": one.folder.rpartition("\\")[2], "folder": one.folder} for one in now],
                "recent": [{"key": number(now[0].folder, way), "name": way.rpartition("\\")[2], "way": way} for way in now[0].recent] if now else []}
