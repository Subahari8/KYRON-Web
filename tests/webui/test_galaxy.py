"""Web K1: real folders behind the galaxy, over the local server and on the page. EREN is a stand-in; all files are invented."""

from __future__ import annotations

import json
import time

import pytest

from integrations.windows.previews import png
from tests.webui.test_page import SIZES, brave, choose, press, seen, site, size, tab, until, way  # noqa: F401 - fixtures
from tests.webui.test_server import place  # noqa: F401 - the fixture

FOREIGN = '<img src=x onerror="document.title=1">.png'
TILES = "[...document.querySelectorAll('#folder-items li > button:first-child')].map(e => [e.querySelector('span').textContent, e.querySelector('small').textContent])"
HINT = "document.getElementById('folder-hint').textContent"
ROUTES = (("stars", {"show": "all"}), ("knowledge", {"open": "References"}), ("knowledge", {"open": "7"}), ("picture", {"key": 7}),
          ("open-item", {"item": "7"}), ("open-item", {"item": "7 yes"}), ("make-folders", {"agreed": "yes"}), ("describe", {"item": "7 fast cuts"}))


def line(key: int, name: str, kind: str = "Images", *, folder: bool = False, files: int | None = None) -> dict:
    return {"key": key, "name": name, "place": "", "folder": folder, "kind": "" if folder else kind, "ending": name.rpartition(".")[2] if not folder else "",
            "size": 2_500_000, "changed": 1.0, "files": files, "own": "", "words": ""}


def shelf(names: list[str], *lines: dict, key: int = 900, total: int | None = None) -> dict:
    return {"names": names, "key": key, "lines": list(lines), "total": len(lines) if total is None else total, "unreadable": False, "incomplete": False}


def colour(red: int, green: int, blue: int, width: int = 192, height: int = 108) -> bytes:
    return png(width, height, bytes((blue, green, red, 0)) * (width * height))


# -- the server ----------------------------------------------------------------------------------------------------------


def test_everything_needs_the_key(place):  # noqa: F811
    for route, content in ROUTES:
        assert place.post(f"/api/{route}", content)[0] == 401, route
    assert not any(hasattr(place.eren, what) for what in ("opened", "pictured", "items", "made", "counted"))


def test_what_the_server_passes_on(place):  # noqa: F811
    place.signed_in()
    place.eren.pictures = {7: b"small"}
    for route, content in ROUTES:
        assert place.post(f"/api/{route}", content)[0] == 200, route
    assert place.eren.opened == ["References", 7] and place.eren.items == [(7, False), (7, True)] and place.eren.made == 1
    status, headers, body = place.post("/api/picture", {"key": 7})
    assert (status, body) == (200, b"small") and headers["content-type"] == "image/png"


@pytest.mark.parametrize("route, content", [
    ("stars", {"show": "me"}), ("knowledge", {"open": 7}), ("knowledge", {}), ("picture", {"key": "7"}), ("picture", {"key": -1}),
    ("open-item", {"item": "0"}), ("open-item", {"item": "C:\\Windows\\notepad.exe"}), ("open-item", {"item": "7 yes yes"}), ("open-item", {"item": 7}),
    ("open-item", {"item": "7\n"}), ("describe", {"item": "fast cuts"}), ("describe", {"item": "7 " + "x" * 301}), ("describe", {"item": "0 x"}), ("make-folders", {"agreed": "C:\\"}), ("make-folders", {"agreed": "no"})])
def test_bad_content_does_nothing(place, route, content):  # noqa: F811
    place.signed_in()
    assert place.post(f"/api/{route}", content)[0] == 400
    assert not any(hasattr(place.eren, what) for what in ("opened", "pictured", "items", "made", "described"))


def test_an_unknown_place_is_told_and_no_error(place):  # noqa: F811
    place.signed_in()
    status, _, body = place.post("/api/knowledge", {"open": "..\\..\\Windows"})
    assert status == 200 and json.loads(body)["names"] == []


# -- the page ------------------------------------------------------------------------------------------------------------


@pytest.fixture
def learn(tab, site):  # noqa: F811
    size(tab, 1920, 1080)
    site.eren.incomplete = False
    site.eren.counts = {"References": 3, "Images": 1234, "Videos": 0, "References/Self content": 1, "Folders": 5, "Resources": 0}
    site.eren.shelves = {
        "Images": shelf(["Images"], line(20, "Trips", folder=True, files=2), line(21, "red.png"), line(22, "clip.mp4", "Videos"),
                        line(23, "list.txt", "Documents"), line(24, FOREIGN)),
        20: shelf(["Folders", "E workspace", "Images", "Trips"], line(30, "sea.png"))}
    site.eren.pictures = {21: colour(255, 0, 0), 22: colour(0, 0, 255, 108, 192)}
    way(tab, "learn")
    return tab


def test_the_stars_show_how_much_they_hold(learn):
    count = "Object.fromEntries([...document.querySelectorAll('.star[data-count]')].map(e => [e.textContent.trim(), e.dataset.count]))"
    learn.until("document.querySelectorAll('.star[data-count]').length === 4")
    assert learn.run(count) == {"References": "3", "Images": "999+", "Self content": "1", "Folders": "5"}
    choose(learn, "Images")
    assert learn.text("galaxy-about").endswith("1234 files.")
    choose(learn, "Resources")
    assert learn.text("galaxy-about").endswith("Empty.") and "Coming soon" not in learn.text("galaxy-about")


def test_a_folder_shows_names_types_sizes_and_small_pictures(learn, site):  # noqa: F811
    choose(learn, "Images")
    learn.until(TILES + ".length === 5")
    assert learn.run(TILES)[:4] == [["Trips", "2 files"], ["red.png", "PNG, 2.4 MB"], ["clip.mp4", "MP4, 2.4 MB"], ["list.txt", "TXT, 2.4 MB"]]
    learn.until("document.querySelectorAll('#folder-items canvas').length === 2")
    red = "[...document.querySelector('[data-key=\"21\"] canvas').getContext('2d').getImageData(50, 50, 1, 1).data].slice(0, 3)"
    found = learn.run(red)  # Brave changes read pictures a little, to protect from tracking
    assert found[0] > 250 and max(found[1:]) < 5 and sorted(site.eren.pictured) == [21, 22, 24]  # not of a text
    assert learn.run(HINT) == "4 files" and not learn.run("document.querySelector('#folder .soon').getClientRects().length")
    assert learn.run("document.querySelectorAll('#folder :is(img, a, iframe)').length") == 0 and learn.run("document.title") != "1"
    assert learn.run(TILES)[4][0] == FOREIGN


def test_down_and_back(learn, site):  # noqa: F811
    choose(learn, "Images")
    learn.until(TILES + ".length === 5")
    learn.run("document.querySelector('#folder-items button').click()")
    learn.until(TILES + ".length === 1")
    assert learn.text("folder-path") == "Images › Trips" and learn.run(TILES)[0][0] == "sea.png"
    learn.run("document.getElementById('folder-back').click()")
    learn.until(TILES + ".length === 5")
    assert site.eren.opened == ["Images", 20, "Images"]


def test_opening_a_file_with_and_without_a_question(learn, site):  # noqa: F811
    choose(learn, "Images")
    learn.until(TILES + ".length === 5")
    learn.run("document.querySelector('[data-key=\"21\"]').click()")
    learn.until(HINT + " === 'The file is open in Invented now.'")
    site.eren.asks = "Invented Chat"
    learn.run("document.querySelector('[data-key=\"23\"]').click()")
    learn.until(HINT + " === 'Open it with Invented Chat?'")
    assert learn.run("document.activeElement.id") == "folder-yes"
    learn.run("document.getElementById('folder-no').click()")
    assert learn.run(HINT) == "Nothing was opened." and not seen(learn, "#folder-yes")
    learn.run("document.querySelector('[data-key=\"23\"]').click()")
    learn.until("document.getElementById('folder-yes').getClientRects().length > 0")
    learn.run("document.getElementById('folder-yes').click()")
    learn.until(HINT + " === 'The file is open in Invented now.'")
    assert site.eren.items == [(21, False), (23, False), (23, False), (23, True)]
    site.eren.asks = ""
    learn.run("document.getElementById('folder-show').click()")
    assert until(lambda: site.eren.items[-1] == (900, False))


def test_missing_folders_are_made_only_by_the_button(learn, site):  # noqa: F811
    site.eren.incomplete = True
    choose(learn, "References")
    learn.until("document.getElementById('folder-make').getClientRects().length > 0")
    assert not hasattr(site.eren, "made") and learn.run(TILES)[0] == ["Gameplay", "Empty"]
    site.eren.shelves["References"] = shelf(["References"], line(40, "Self content", folder=True, files=1))
    learn.run("document.getElementById('folder-make').click()")
    learn.until(HINT + " === '39 folders were made.'")
    assert site.eren.made == 1 and learn.run(TILES) == [["Self content", "1 file"]] and not seen(learn, "#folder-make")


def test_what_was_put_there_meanwhile_is_shown_on_return(learn, site):  # noqa: F811
    choose(learn, "Images")
    learn.until(TILES + ".length === 5")
    learn.run("document.querySelector('[data-key=\"23\"]').focus()")
    site.eren.shelves["Images"] = shelf(["Images"], line(51, "new.png"), line(52, "list.txt", "Documents"))
    learn.run("document.dispatchEvent(new Event('visibilitychange'))")
    learn.until(TILES + ".length === 2")
    assert learn.run("document.activeElement.title") == "list.txt"  # the keyboard is still there


def test_a_folder_that_has_gone_and_a_lost_connection(learn, site):  # noqa: F811
    choose(learn, "Images")
    learn.until(TILES + ".length === 5")
    del site.eren.shelves[20]
    learn.run("document.querySelector('#folder-items button').click()")
    learn.until(HINT + ".startsWith('This folder is not there any more')")
    site.server.stop()
    learn.run("document.getElementById('folder-back').click()")
    # which one depends on whether the page has heard of the stop already; both say that nothing can be asked now
    learn.until("['No connection to KYRON.', \"Not signed in. Press Enter in KYRON's window for a new link.\"].includes(" + HINT + ")")


def test_a_late_answer_changes_nothing(learn, site):  # noqa: F811
    real = site.eren.knowledge
    site.eren.knowledge = lambda place="", key=0: (time.sleep(0.6) if place == "Images" else None, real(place, key))[1]
    choose(learn, "Images")
    choose(learn, "Videos")
    learn.run("new Promise(done => setTimeout(done, 1000))")
    assert learn.text("folder-name") == "Videos" and learn.run(TILES) == []


def test_many_files_stay_fast_and_only_visible_pictures_are_asked_for(learn, site):  # noqa: F811
    site.eren.shelves["Images"] = shelf(["Images"], *(line(100 + at, f"picture {at}.png") for at in range(500)), total=730)
    site.eren.pictures = {100 + at: colour(at % 256, 80, 90) for at in range(500)}
    began = learn.run("performance.now()")
    choose(learn, "Images")
    learn.until(TILES + ".length === 500")
    assert learn.run("performance.now()") - began < 2500
    learn.until("document.querySelectorAll('#folder-items canvas').length >= 4")
    learn.run("new Promise(done => setTimeout(done, 600))")
    assert len(site.eren.pictured) < 80 and learn.run(HINT) == "The first 500 of 730 are shown."
    learn.run("document.getElementById('folder-items').scrollTop = 1e6")
    learn.until("document.querySelector('[data-key=\"599\"] canvas') !== null")
    assert len(site.eren.pictured) < 160


@pytest.mark.parametrize("width, height", SIZES)
def test_a_full_folder_fits_every_window(learn, site, width, height):  # noqa: F811
    site.eren.shelves["Images"] = shelf(["Images"], *(line(100 + at, "a very long name without any space_" * 3 + f"{at}.png") for at in range(40)))
    site.eren.pictures = {100 + at: colour(200, 80, 90, 108, 192) for at in range(40)}
    site.eren.asks = "A program with quite a long name"
    size(learn, width, height)
    choose(learn, "Images")
    learn.until("document.querySelectorAll('#folder-items canvas').length >= 1")
    learn.run("document.querySelector('[data-key=\"100\"]').click()")
    learn.until("document.getElementById('folder-yes').getClientRects().length > 0")
    for lines in ("folder-list", "folder-grid"):
        learn.run(f"document.getElementById('{lines}').click()")
        assert learn.run("[document.getElementById('folder'), document.getElementById('folder-items'), document.getElementById('folder-foot'), "
                         "...document.querySelectorAll('#folder-items button')].every(e => e.scrollWidth <= e.clientWidth + 1)"), lines
    assert all(seen(learn, one) for one in ("#folder-yes", "#folder-no", "#folder-close"))


def test_a_star_with_a_page_of_its_own_opens_no_folder(learn, site):  # noqa: F811
    choose(learn, "Notes")
    assert not seen(learn, "#folder") and seen(learn, "#jot-new") and not hasattr(site.eren, "opened")
    learn.run("document.getElementById('tab-galaxy').click()")
    choose(learn, "Projects")
    learn.until("document.body.dataset.place === 'projects'")
    assert not hasattr(site.eren, "opened")


# -- descriptions and what EREN wants to show (Web K2) -----------------------------------------------------------------------


ABOUT = "document.querySelectorAll('#folder-items .about')"


def test_a_description_is_read_written_and_removed(learn, site):  # noqa: F811
    seen_by = {**line(21, "red.png"), "words": "vertical, a red picture " + FOREIGN}
    site.eren.shelves["Images"] = shelf(["Images"], seen_by, line(23, "list.txt", "Documents"), line(20, "Trips", folder=True))
    choose(learn, "Images")
    learn.until(ABOUT + ".length === 2")  # a folder has none
    learn.run(ABOUT + "[0].click()")
    assert seen(learn, "#about-words") and learn.run("document.activeElement.id") == "about-words"
    assert learn.text("about-seen") == "EREN sees: vertical, a red picture " + FOREIGN and learn.run("document.querySelectorAll('#folder img').length") == 0
    learn.run("document.getElementById('about-words').value = '  fast cuts, 7 zooms '")
    learn.key("Enter")
    learn.until(HINT + " === 'Saved.'")
    assert site.eren.described == [(21, "fast cuts, 7 zooms")] and not seen(learn, "#folder-about")
    assert learn.run(ABOUT + "[0].title") == "Description: fast cuts, 7 zooms" and learn.run("document.activeElement.className") == "about"
    learn.run(ABOUT + "[0].click()")
    learn.run("document.getElementById('about-words').value = ''")
    learn.run("document.querySelector('#folder-about [type=submit]').click()")
    learn.until(HINT + " === 'Your description was removed.'")
    assert site.eren.described[-1] == (21, "") and not hasattr(site.eren, "items")


def test_a_description_that_was_not_saved_stays_open(learn, site):  # noqa: F811
    site.eren.refuses_words = "It could not be saved."
    choose(learn, "Images")
    learn.until(ABOUT + ".length === 4")
    learn.run(ABOUT + "[0].click(); document.getElementById('about-words').value = 'kept'")
    learn.run("document.querySelector('#folder-about [type=submit]').click()")
    learn.until(HINT + " === 'It could not be saved.'")
    learn.run("document.dispatchEvent(new Event('visibilitychange')); new Promise(done => setTimeout(done, 300))")
    assert seen(learn, "#about-words") and learn.run("document.getElementById('about-words').value") == "kept"
    learn.run("document.getElementById('about-close').click()")
    assert not seen(learn, "#folder-about")


def test_eren_shows_a_place_only_when_it_is_asked_now(tab, site):  # noqa: F811
    size(tab, 1920, 1080)
    site.eren.show_place("References/Self content")
    tab.until("document.getElementById('folder-name').textContent === 'Self content' && " + "document.body.dataset.place === 'learn'")
    assert tab.text("folder-path") == "References › Self content"
    site.eren.show_place("")
    tab.until("!document.getElementById('folder').getClientRects().length")
    way(tab, "home")
    tab.run("location.reload()")
    tab.until("document.getElementById('core').innerText.includes('Ready')")
    tab.run("new Promise(done => setTimeout(done, 300))")
    assert tab.run("document.body.dataset.place") == "home"  # what was shown before is no news


@pytest.mark.parametrize("width, height", SIZES)
def test_the_description_fits_every_window(learn, site, width, height):  # noqa: F811
    site.eren.shelves["Images"] = shelf(["Images"], *({**line(100 + at, f"file {at}.png"), "words": "many words of the model " * 12} for at in range(9)))
    size(learn, width, height)
    choose(learn, "Images")
    learn.until(ABOUT + ".length === 9")
    learn.run(ABOUT + "[0].click()")
    assert all(seen(learn, one) for one in ("#about-words", "#about-close", "#folder-close"))
    assert learn.run("[document.getElementById('folder'), document.getElementById('folder-about')].every(e => e.scrollWidth <= e.clientWidth + 1)")
