"""Web K1: the galaxy in EREN as it is composed: looking, opening, small pictures and making the folders. All files are invented."""

from __future__ import annotations

import json
import threading
import time

import pytest

from eren.core import web_composition, web_knowledge
from eren.engines.knowledge import SystemKnowledge
from eren.files.finder import Workspace
from eren.files.knowledge import INSIDE, Shelves
from tests.eren.ai.fake_ollama_server import stop_all
from tests.eren.core.test_web_composition import guarded, paths  # noqa: F401 - fixtures
from tests.eren.test_m5_integration import Everything

PNG = b"\x89PNG\r\n\x1a\ninvented"
NAME = "zebrafinch"


class FakePreviews:
    def __init__(self) -> None:
        self.asked: list[str] = []
        self.gate: threading.Event | None = None
        self.now = self.most = 0
        self.error = False

    def picture(self, path: str) -> bytes:
        self.asked.append(path)
        self.now += 1
        self.most = max(self.most, self.now)
        try:
            if self.gate is not None:
                self.gate.wait(5)
            if self.error:
                raise OSError("invented")
            return b"small " + str(len(self.asked)).encode()
        finally:
            self.now -= 1


@pytest.fixture
def made(guarded, paths, monkeypatch, tmp_path):  # noqa: F811
    small = FakePreviews()
    shared = tmp_path / "shared"
    shared.mkdir()

    def knowledge(files):
        return SystemKnowledge(files, Shelves(files.workspaces, Workspace("Shared", str(shared.resolve()))), small)
    monkeypatch.setattr(web_composition, "create_knowledge", knowledge)
    one = Everything(monkeypatch, paths, tmp_path / "stand-ins")
    one.small, one.shared = small, shared
    one.eren.start()
    yield one
    stop_all([one.eren])


def lines(made, place: str = "", key: int = 0) -> dict[str, dict]:
    return {line["name"]: line for line in made.eren.knowledge(place, key)["lines"]}


def picture(made, name: str, content: bytes = PNG):
    path = made.space.add(f"e/Images/{name}")
    path.write_bytes(content)
    return path


def test_the_folders_are_made_only_after_a_yes_and_nothing_is_overwritten(made):
    kept = made.space.add("e/Images/mine.png")
    (made.space.e / "Resources").write_text("a file is in the way")
    assert made.eren.knowledge("References")["incomplete"] and not (made.space.e / "References").exists()
    told = made.eren.make_folders()["told"]
    assert told.startswith("37 folders were made. 3 could not") and kept.read_text() == "invented"
    assert (made.space.e / "Resources").read_text() == "a file is in the way"
    assert (made.space.e / "References" / "Colour grading" / "Pictures").is_dir() and list(made.space.c.iterdir()) == []
    (made.space.e / "Resources").unlink()
    assert made.eren.make_folders()["told"] == "4 folders were made."
    assert made.eren.make_folders()["told"] == "All folders are there already." and not made.eren.knowledge("Videos")["incomplete"]
    assert all((made.space.e / place).is_dir() for place in INSIDE)


def test_the_executor_needs_the_yes_itself(made):
    from eren.engines.knowledge import ENGINE, MAKE_FOLDERS, KnowledgeExecutor
    from eren.planning.plan import Action
    executor = KnowledgeExecutor(Shelves(made.space.files.workspaces, None))
    assert executor.execute(Action(ENGINE, MAKE_FOLDERS)).outcome.value == "refused"
    executor.agree()
    assert executor.execute(Action(ENGINE, MAKE_FOLDERS, (("where", "C:\\"),))).outcome.value == "refused"
    assert executor.execute(Action(ENGINE, MAKE_FOLDERS)).outcome.value == "refused" and list(made.space.e.iterdir()) == []


def test_a_file_is_opened_by_the_rules_that_hold_everywhere(made):
    picture(made, "a.png")
    for name in ("b.docx", "c.exe", "d.txt"):
        made.space.add(f"e/Images/{name}")
    found = lines(made, "Images")
    assert made.eren.open_item(found["a.png"]["key"], False)["told"].startswith("The file is open in Photo Viewer")
    asked = made.eren.open_item(found["b.docx"]["key"], False)
    assert asked == {"told": "", "ask": "Invented Chat"} and len(made.space.opening.started) == 1
    assert "is open" in made.eren.open_item(found["b.docx"]["key"], True)["told"]
    assert made.eren.open_item(found["c.exe"]["key"], True)["told"] == web_knowledge.NEVER and len(made.space.opening.started) == 2
    assert made.eren.open_item(99_999, True)["told"] == web_knowledge.GONE


def test_a_changed_file_is_not_opened_and_a_folder_opens_in_explorer(made):
    made.space.add("e/Images/d.txt")
    look = made.eren.knowledge("Images")
    made.space.add("e/Images/d.txt", text="longer than before")
    assert made.eren.open_item(look["lines"][0]["key"], False)["told"] == web_knowledge.GONE and made.space.opening.started == []
    assert "The folder is open" in made.eren.open_item(look["key"], False)["told"]
    assert made.space.opening.started == [str(made.space.e / "Images") + "\\"]


def test_a_folder_below_is_reached_by_its_number_only(made):
    made.space.add("c/Notes/deep/a.md")
    spaces = lines(made, "Folders")
    assert set(spaces) == {"C workspace", "E workspace", "Shared Workspace"}
    notes = lines(made, key=spaces["C workspace"]["key"])["Notes"]
    assert set(lines(made, key=notes["key"])) == {"deep"} and made.eren.knowledge("", 99_999)["names"] == []
    file = lines(made, key=lines(made, key=notes["key"])["deep"]["key"])["a.md"]
    assert made.eren.knowledge("", file["key"])["names"] == []  # a file is no folder


def test_small_pictures_only_of_what_really_is_one(made):
    picture(made, "a.png")
    picture(made, "wrong.png", b"MZ a program")
    made.space.add("e/Images/text.txt")
    found = lines(made, "Images")
    assert made.eren.picture(found["a.png"]["key"]) == b"small 1" == made.eren.picture(found["a.png"]["key"])  # kept
    assert made.eren.picture(lines(made, "Images")["a.png"]["key"]) == b"small 1"  # also under its next number
    assert made.eren.picture(found["wrong.png"]["key"]) == made.eren.picture(found["text.txt"]["key"]) == made.eren.picture(12345) == b""
    assert len(made.small.asked) == 1
    picture(made, "a.png", PNG + b" changed")
    assert made.eren.picture(found["a.png"]["key"]) == b"small 1"  # what was shown then
    assert made.eren.picture(lines(made, "Images")["a.png"]["key"]) == b"small 2"


def test_a_picture_that_cannot_be_made_is_no_error(made):
    picture(made, "a.png")
    made.small.error = True
    assert made.eren.picture(lines(made, "Images")["a.png"]["key"]) == b""


def test_only_a_few_pictures_are_made_at_once(made):
    for number in range(8):
        picture(made, f"{number}.png")
    made.small.gate = threading.Event()
    threads = [threading.Thread(target=made.eren.picture, args=(line["key"],)) for line in lines(made, "Images").values()]
    for thread in threads:
        thread.start()
    time.sleep(0.3)
    assert made.small.most == 3
    made.small.gate.set()
    for thread in threads:
        thread.join(5)
    assert len(made.small.asked) == 8 and made.small.most == 3


def test_the_page_gets_no_path_and_nothing_gets_into_missions_or_the_log(made, paths, tmp_path, caplog):  # noqa: F811
    caplog.set_level("DEBUG")
    made.eren.make_folders()
    made.space.add(f"e/References/Colour grading/{NAME}/{NAME}.txt")
    top = lines(made, "References/Colour grading")
    below = made.eren.knowledge("", top[NAME]["key"])
    assert list(below["names"]) == ["Folders", "E workspace", "References", "Colour grading", NAME]
    made.eren.open_item(below["lines"][0]["key"], False)
    made.eren.open_item(below["key"], False)
    everything = json.dumps([made.eren.knowledge("References"), below, made.eren.knowledge("Folders"), made.eren.knowledge_counts()])
    assert str(tmp_path).replace("\\", "\\\\") not in everything and "space e" not in everything
    assert NAME not in paths.missions.read_text(encoding="utf-8") and NAME not in caplog.text and "Colour grading" not in caplog.text
    missions = {one["what"] for one in made.eren.mission_list()["ended"]}
    assert missions == {"Make the folders of the galaxy", "Open a file", "Open a folder"}


def test_the_stars_are_counted(made):
    picture(made, "a.png")
    made.space.add("e/References/Sound and music/Other files/a.txt")
    counts = made.eren.knowledge_counts()
    assert (counts["Images"], counts["References"], counts["References/Sound and music"], counts["Folders"], counts["Videos"]) == (1, 1, 1, 2, 0)


def test_after_the_end_nothing_is_opened_or_made(made):
    picture(made, "a.png")
    key = lines(made, "Images")["a.png"]["key"]
    made.eren.stop()
    assert made.eren.make_folders()["told"] == web_knowledge.NOT_NOW
    assert made.eren.open_item(key, False)["told"] in (web_knowledge.NOT_NOW, web_knowledge.GONE) and made.space.opening.started == []


def test_without_stand_ins_a_test_sees_no_real_folder():
    from eren.engines.files import SystemFiles
    real = SystemKnowledge(SystemFiles())
    assert real.look("Images").lines == () and real.look("Folders").lines == () and not real.incomplete()


def test_no_folder_is_made_behind_a_link(made, tmp_path):
    import subprocess
    outside = tmp_path / "outside"
    outside.mkdir()
    subprocess.run(["cmd", "/c", "mklink", "/J", str(made.space.e / "References"), str(outside)], check=True, capture_output=True)
    assert "could not be made" in made.eren.make_folders()["told"] and list(outside.iterdir()) == []


def test_while_kyron_stops_nothing_new_begins(made):
    picture(made, "a.png")
    key = lines(made, "Images")["a.png"]["key"]
    made.eren._knowledge._closing.set()  # the missions still run in this moment
    assert made.eren.make_folders()["told"] == made.eren.open_item(key, False)["told"] == web_knowledge.NOT_NOW
    assert made.space.opening.started == [] and not (made.space.e / "References").exists()
