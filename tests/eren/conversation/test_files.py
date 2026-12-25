"""Web M5-B3: which sentences are requests about files."""

from __future__ import annotations

import pytest

from eren.conversation import apps, sound, windows
from eren.conversation.files import understand


@pytest.mark.parametrize("text, what, name, workspace", [
    ("Find budget", "perhaps", "budget", ""), ("find report in the E workspace", "perhaps", "report", "E"),
    ("Find files named report in the E workspace.", "find", "report", "E"), ("find a file named taxes 2026", "find", "taxes 2026", ""),
    ("EREN, please find the budget file", "find", "budget", ""), ("where is budget.pdf?", "find", "budget.pdf", ""),
    ("find holiday photos folder", "find", "holiday photos", ""), ("open budget.pdf", "open", "budget.pdf", ""),
    ('open "my plan.docx"', "open", "my plan.docx", ""), ("Open the file budget", "open", "budget", ""),
    ("open the budget file in my C workspace", "open", "budget", "C"), ("play song.mp3", "open", "song.mp3", ""),
    ("open the photos folder", "open", "photos", ""), ("open my C workspace", "workspace", "", "C"),
    ("open workspace E", "workspace", "", "E"), ("open the workspace folder", "workspace", "", ""),
    ("show recent files", "recent", "", ""), ("recent files in my E workspace", "recent", "", "E")])
def test_requests(text, what, name, workspace):
    wish = understand(text)
    assert (wish.what, wish.name.lower(), wish.workspace) == (what, name, workspace)
    assert [part.understand(text) for part in (apps, sound, windows)] == [None] * 3


@pytest.mark.parametrize("text, ending", [
    ("Find my PDF files", ".pdf"), ("find videos", ".mp4"), ("show my pictures", ".png"), ("search for blender files", ".blend"),
    ("list all word files", ".docx"), ("find python files", ".py"), ("show recent pictures", ".jpg"), ("find jpg files", ".jpeg")])
def test_kinds(text, ending):
    wish = understand(text)
    assert ending in wish.extensions and not wish.folders and not wish.name


@pytest.mark.parametrize("text, number", [("Open 2", 2), ("open the second file", 2), ("open file 12", 12), ("view number 3", 3)])
def test_numbers(text, number):
    assert (understand(text).what, understand(text).number) == ("number", number)


@pytest.mark.parametrize("text", ["open the folder of 2", "show me the folder of number 2", "show the location of the second file"])
def test_the_folder_of_a_number(text):
    assert (understand(text).what, understand(text).number) == ("folder of", 2)


@pytest.mark.parametrize("text", [
    "Find a recipe for pancakes", "Search Google for pdf files", "search for the meaning of life", "find the bug",
    "find me a good movie", "how do I open a file", "Open budget", "open the door", "open a new file",
    "write a script to find pdf files", "find the error in my file", "open youtube", "find pictures of cats",
    "show me videos about space", "find a way to delete a file", "delete 2", "delete budget.pdf", "rename budget.pdf to x.pdf",
    "copy budget.pdf to E", "what is in budget.pdf", "find C:\\Windows", "open ..\\secret.pdf", "open C:\\secret.pdf",
    "open //server/secret.pdf", "open python.org", "open the second window", "show my windows", "close 2", "volume up", ""])
def test_other_sentences_are_left_alone(text):
    assert understand(text) is None
