"""Understand what the user says about their projects (Web PR-1 to PR-6). Fixed rules, no model. "The snake project" and "project snake" are the same."""

from __future__ import annotations

import re
from dataclasses import dataclass

from eren.conversation.control import _TO_EREN

_BEFORE = r"(?:(?:please|now|ok|okay)[ ,]+)*(?:(?:can|could|will|would) (?:you|we) |let'?s |i (?:want|would like|'d like) to )?(?:please )?"
_END = r"(?: (?:now|please|for me))*[ .!?]*"
_NAME = r"[^?!\"\n]{1,60}?"


def _project(group: str = "") -> str:
    """The pattern for one project; its name is in the groups ``a`` or ``b``, both empty for "my project"."""
    return rf"(?:(?:the|my|this|our|present|current) )*(?:project (?:(?:called|named) )?(?P<a{group}>(?!(?:on hold|as|is|was|to|from|off)\b){_NAME})|(?P<b{group}>(?!(?:the|my|this|our|a|an|new|all)\b){_NAME}) project|project)"


_LIST = re.compile(rf"{_BEFORE}(?:(?:show|list|see|open)(?: me)?(?: all)? (?:of )?(?:my|our|the|all)(?: my)?(?: open| finished)? projects|(?:what|which) projects (?:do i have|are there|are open|have i)){_END}", re.IGNORECASE)
_NEW = re.compile(rf"{_BEFORE}(?:(?:make|create|begin|add)(?: me)? (?:a |another )?(?:new )?project|(?:start )?(?:a )?new project)(?:[ :,]+(?:called |named |for |about )?(?P<name>{_NAME}))?{_END}", re.IGNORECASE)
_ADD = re.compile(rf"{_BEFORE}(?:add|put|link|connect|save) (?:this|it|that)(?: (?:file|picture|image|photo|video|document|program|game|one))? (?:to|into|in|with) {_project()}{_END}", re.IGNORECASE)
_LEFT = re.compile(rf"(?:what (?:is|'s) (?:still )?(?:left|open|missing|to do)(?: to do)? (?:in|for|with)|how far (?:is|are we with|am i with)|(?:show|tell)(?: me)? (?:the )?(?:plan|steps|state|status) (?:of|for)) {_project()}{_END}", re.IGNORECASE)
_STATE = re.compile(rf"{_project()} (?:is|was) (?:now )?(?P<state>finished|done|complete|completed|ready|on hold|paused|active|open|not finished)(?: again| now| yet)?{_END}", re.IGNORECASE)
_DO_STATE = re.compile(rf"{_BEFORE}(?P<do>finish|complete|pause|reopen|resume|put|mark) {_project()}(?: (?P<how>on hold|as (?:done|finished|complete)))?{_END}", re.IGNORECASE)
_REMOVE = re.compile(rf"{_BEFORE}(?:remove|delete|take|drop|forget) {_project()}(?: (?:from|off)(?: (?:the|my))? (?:list|projects))?{_END}", re.IGNORECASE)
_RENAME = re.compile(rf"{_BEFORE}(?:rename {_project()} (?:to|into|as)|call {_project('2')}) (?P<new>[^?!\"\n]{{1,60}}?){_END}", re.IGNORECASE)
_FAVOURITE = re.compile(rf"(?:{_BEFORE}(?:mark|add|set) {_project()} (?:as|to) (?:a |my )?favou?rites?|{_project('2')} is (?P<no>not |no longer )?(?:a |my )?favou?rite){_END}", re.IGNORECASE)
_DEVELOP = re.compile(rf"{_BEFORE}(?:open|show)(?: me)? (?:the )?(?:program|code|game|app) (?:of|in|from) {_project()}{_END}", re.IGNORECASE)
_IN_DEVELOP = re.compile(rf"{_BEFORE}(?:open|show|go to)(?: me)? {_project()} in develop{_END}", re.IGNORECASE)
_IT_IN_DEVELOP = re.compile(rf"{_BEFORE}(?:press |click )?(?:open|show)(?: (?:it|this|that|the (?:program|code|game)))? in develop{_END}", re.IGNORECASE)
_FILES = re.compile(rf"(?:{_BEFORE}(?:show|list|open)(?: me)? (?:all )?(?:the |my )?(?:files|assets|pictures|videos|things) (?:of|in|from) {_project()}|(?:what|which files) (?:is|are|belongs?) (?:in|to) {_project('2')}|"
                    rf"what does {_project('3')} (?:have|hold|contain)){_END}", re.IGNORECASE)
_SHOW_THEM = re.compile(rf"{_BEFORE}(?:press |click )?(?:show|list)(?: me)? (?:them|these|it|(?:the |my )?(?:project )?assets){_END}", re.IGNORECASE)
_FOLDER = re.compile(rf"{_BEFORE}(?:open|show)(?: me)? (?:the )?folder (?:of|for) {_project()}{_END}", re.IGNORECASE)
_OPEN = re.compile(rf"{_BEFORE}(?:open|show(?: me)?|go to|switch to|change to|continue(?: with)?|go on with|work on|load|resume) {_project()}{_END}", re.IGNORECASE)
_STATES = {"on hold": "hold", "paused": "hold", "active": "active", "open": "active", "not finished": "active"}


@dataclass(frozen=True)
class ProjectWish:
    """``list``, ``new`` (``name``), ``open``, ``add`` (what is chosen), ``left``, ``state`` (``to``: ``done``, ``hold``, ``active``), ``remove``, ``rename`` (``to``), ``favourite`` (``to``: ``yes``,
    ``no``), ``develop``, ``folder``, ``files``. An empty ``name`` is the present project. ``only_after``: this can only mean a project if the talk was about one."""

    what: str
    name: str = ""
    to: str = ""
    only_after: bool = False


def understand(text: str) -> ProjectWish | None:
    """Return the wish about a project that ``text`` is, or ``None``."""
    sentence = " ".join(_TO_EREN.sub("", text.replace("\u2019", "'").strip(), count=1).split())
    for pattern, what in ((_IT_IN_DEVELOP, "develop"), (_SHOW_THEM, "files")):
        if pattern.fullmatch(sentence):
            return ProjectWish(what, only_after="project" not in sentence.casefold())
    if "project" not in sentence.casefold() or len(sentence) > 300:
        return None
    if _LIST.fullmatch(sentence):
        return ProjectWish("list")
    if match := _NEW.fullmatch(sentence):
        name = (match["name"] or "").strip()
        return None if re.match(r"(?:plan|file|folder|template)\b", name, re.IGNORECASE) else ProjectWish("new", name)
    for pattern, what in ((_ADD, "add"), (_LEFT, "left"), (_DEVELOP, "develop"), (_IN_DEVELOP, "develop"), (_FILES, "files"), (_FOLDER, "folder")):
        if match := pattern.fullmatch(sentence):
            return ProjectWish(what, _named(match))
    if match := _RENAME.fullmatch(sentence):
        return ProjectWish("rename", _named(match), match["new"].strip())
    if match := _FAVOURITE.fullmatch(sentence):
        return ProjectWish("favourite", _named(match), "no" if match["no"] else "yes")
    if (match := _STATE.fullmatch(sentence)) and "?" not in sentence:
        return ProjectWish("state", _named(match), _STATES.get(match["state"].casefold(), "done"))
    if match := _DO_STATE.fullmatch(sentence):
        do, how = match["do"].casefold(), (match["how"] or "").casefold()
        if do in ("put", "mark") and not how:
            return None
        return ProjectWish("state", _named(match), "hold" if do == "pause" or how == "on hold" else "active" if do in ("reopen", "resume") else "done")
    for pattern, what in ((_REMOVE, "remove"), (_OPEN, "open")):
        if match := pattern.fullmatch(sentence):
            return ProjectWish(what, _named(match))
    return None


def _named(match: re.Match[str]) -> str:
    return next((one.strip(" '") for name, one in match.groupdict().items() if name[0] in "ab" and one), "")
