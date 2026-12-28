"""Compose EREN for KYRON Web with its own data only (M1 step 2).

The stores take an optional path and, without one, use the original KYRON's folder. So every path is
checked here **before** any store is made: it must be exactly the one planned for that store. A missing
or different path stops the composition, and nothing falls back. The guard must already be on and the
folders held (``start_paths()``).

Composed: the Brain, missions, user memory, file search, the briefing date and, since M4, the local AI models with
EREN's one Ollama manager (``eren.ai.web``). Since Web M5-A also the executor that opens the approved applications,
and the listed web sites and searches in Brave, and since M5-B1 the one that manages open windows. Since M5-B4 also
the one for the system volume, and since M5-B3 the one that opens files of the two workspaces, and since M5-B2 the one
that types into Notepad. Since M5-B5 also the one for shutdown and sleep, and since M5-E1 the one that sorts
downloads. Since M5-F1 EREN also reads how busy the computer is, which needs no executor,
and since M5-F2 it notices games. Since VO1 a recording can become text, and since VO2 EREN can speak, which needs no executor either. Left out, so that this EREN cannot reach them: the executors that control Blender, Godot, Premiere and OBS.
A command for them becomes a mission that is refused; what is no command is answered by the local model.

EREN writes to named loggers only (ADR-011 D16). The application attaches the log files and reads the
application settings, with ``paths.logs`` and ``paths.settings``.

The desktop composition in ``eren.core.facade`` is separate and unchanged.
"""

from __future__ import annotations

from collections.abc import Callable
import os
import tempfile
from pathlib import Path

from eren.ai.web import WebAIService, WebRuntime, create_web_ai
from eren.conversation.continuity import BriefingDateStore
from eren.conversation.handler import RequestHandler
from eren.conversation.modes import GAMING
from eren.core.web_choices import Choices
from eren.core.facade import _LazyBrain
from eren.core.web_apps import AppControl
from eren.core.web_backups import ManagedBackups
from eren.core.web_data import protected_files
from eren.core.web_details import DetailControl
from eren.core.web_downloads import DownloadControl
from eren.core.web_experience import Experience, ExperienceControl
from eren.core.web_facade import WebFacade
from eren.core.web_flashcards import FlashcardControl
from eren.core.web_files import FileControl
from eren.core.web_guess import Guesser
from eren.core.web_health import Health, Parts
from eren.core.web_interrupted import Interrupted
from eren.core.web_keeper import KeeperControl
from eren.core.web_knowledge import KnowledgeControl
from eren.core.web_code import CodeControl
from eren.core.web_computer import ComputerControl
from eren.core.web_modes import ModeControl
from eren.core.web_notifications import Notifications
from eren.core.web_new_plan import NewPlan, Pick
from eren.core.web_notes import NoteControl
from eren.core.web_places import PlaceControl
from eren.core.web_plans import PlanControl
from eren.core.web_power import PowerControl
from eren.core.web_programs import ProgramControl
from eren.core.web_projects import ProjectControl
from eren.core.web_quick import QuickMessages
from eren.core.web_recording import RecordControl
from eren.core.web_research import Research
from eren.core.web_sound import SoundControl
from eren.core.web_steps import StepControl
from eren.core.web_typing import TypingControl
from eren.core.web_windows import WindowControl
from eren.engines.apps import Applications
from eren.engines.details import ComputerDetails
from eren.engines.downloads import Downloads
from eren.engines.flashcards import Flashcards
from eren.engines.files import SystemFiles
from eren.engines.keeper import Keeper
from eren.engines.code import CodeProjects
from eren.engines.code_runs import CodeRuns
from eren.engines.computer import Computer
from eren.engines.knowledge import SystemKnowledge
from eren.engines.games import GameWatch
from eren.engines.power import SystemPower
from eren.engines.notes import Notes
from eren.engines.programs import Programs
from eren.engines.projects import UserProjects
from eren.engines.recorder import Recorder
from eren.engines.recording_files import RecordingFiles
from eren.engines.sound import SystemSound
from eren.engines.system import SystemState
from eren.engines.typing import SystemTyping
from eren.engines.windows import OpenWindows
from eren.execution.history import MissionStore
from eren.execution.mission_manager import MissionManager
from eren.execution.registry import ExecutorRegistry
from eren.files.finder import Finder
from eren.files.folders import FolderStore
from eren.files.kinds import CATEGORIES
from eren.files.knowledge import RECORDINGS, SHARED
from eren.files.service import FileDiscovery
from eren.learning.extract import Learner
from eren.learning.monitor import Monitor
from eren.memory.user_memory import UserMemory
from eren.voice.alerts import Alerts
from eren.voice.speaking import Speaking
from shared.configuration.experimental_paths import ExperimentalPaths
from shared.configuration.original_guard import PathIsolationError, guard_is_active
from shared.storage.downloads import DownloadSettingStore
from shared.storage.experience import ExperienceStore
from shared.storage.knowledge import KnowledgeStore
from shared.storage.choices import ChoiceStore
from shared.storage.collections import CollectionStore
from shared.storage.flashcards import FlashcardStore
from shared.storage.plans import PlanStore
from shared.storage.projects import ProjectStore
from shared.storage.quick import QuickStore
from shared.storage.recordings import RecordingStore
from shared.storage.user_projects import CardStore
from shared.storage.file_index import FileIndex
from shared.storage.games import GameListStore
from shared.storage.notifications import NotificationStore
from shared.storage.voice import VoiceSettingStore


def create_ai() -> tuple[WebRuntime | None, WebAIService | None]:
    """Return the Ollama manager and the AI service. A test replaces this function, so that none reaches Ollama."""
    return create_web_ai()


def create_applications(settings: Path) -> Applications:
    """Return the approved applications. A test replaces this function, so that none starts a real one."""
    return Applications(settings)


def create_windows() -> OpenWindows:
    """Return the open windows. A test replaces this function, so that none reads or changes a real one."""
    return OpenWindows()


def create_sound() -> SystemSound:
    """Return the system sound. A test replaces this function, so that none reads or changes the real one."""
    return SystemSound()


def create_files() -> SystemFiles:
    """Return the files of the workspaces. A test replaces this function, so that none reads or opens a real one."""
    return SystemFiles()


def create_knowledge(files: SystemFiles) -> SystemKnowledge:
    """Return what lies behind the galaxy. A test replaces this function, so that none reads or changes a real folder."""
    return SystemKnowledge(files)


def create_keeper(galaxy: SystemKnowledge, cards: Path) -> Keeper:
    """Return what changes EREN's own space. A test replaces this function, so that none starts Defender."""
    return Keeper(galaxy.shelves, KnowledgeStore(cards))


def create_code(projects: Path, applications: Applications) -> CodeProjects:
    """Return the user's code projects. A test replaces this function, so that none starts Visual Studio Code."""
    return CodeProjects(ProjectStore(projects), applications.show_code)


def create_code_runs(projects: CodeProjects) -> CodeRuns:
    """Return what runs code. A test replaces this function to use the real lock."""
    return CodeRuns(projects)


def create_computer(files: SystemFiles, kyron: Path) -> Computer:
    """Return what tells about storage, startup apps and the network. In tests its layer to Windows is locked, and the places are stand-ins."""
    home = Path(os.environ.get("USERPROFILE", str(Path.home())))
    spaces = {f"{one.letter} workspace": Path(one.path) for one in files.workspaces}
    others = {"Downloads": Path(r"E:\Downloads"), "KYRON": kyron, "Backups of KYRON": Path(r"E:\KYRON_WEB_BACKUPS"),
              "AI models": Path(os.environ.get("OLLAMA_MODELS") or home / ".ollama" / "models"), "Temporary files": Path(tempfile.gettempdir())}
    return Computer(spaces if os.environ.get("KYRON_TEST_NO_PROGRAMS") else {**spaces, **others})


def create_details(logs: Path) -> ComputerDetails:
    """Return what tells about this computer itself. In tests its layer to Windows is locked."""
    return ComputerDetails(logs, Path(r"E:\KYRON_WEB_BACKUPS") if not os.environ.get("KYRON_TEST_NO_PROGRAMS") else logs)


def create_recorder(applications: Applications, recordings: Path) -> Recorder:
    """Return what records with OBS. In tests its line to OBS is locked. Nothing connects unless KYRON's start has silenced the library, which would log the password."""
    return Recorder(applications, RecordingStore(recordings), files=RecordingFiles(Path(SHARED.path, RECORDINGS[0]) if not os.environ.get("KYRON_TEST_NO_PROGRAMS") else None))


def create_notes(files: SystemFiles, collections: Path) -> Notes:
    """Return the user's notes in the C workspace. The workspaces of a test are stand-ins, so none reads or writes a real note."""
    place = next((Path(one.path) for one in files.workspaces if one.letter == "C"), None)
    return Notes(lambda: place, CollectionStore(collections))


def create_shared() -> SystemFiles:
    """Return the files of the Shared Workspace, which are only looked for. In tests there are none."""
    return SystemFiles(None if os.environ.get("KYRON_TEST_NO_PROGRAMS") else Finder((SHARED,)))


def create_typing(applications: Applications) -> SystemTyping:
    """Return typing in Notepad, only while it is ON. A test replaces this function, so that none types for real."""
    return SystemTyping(lambda: applications.is_on("notepad"))


def create_power() -> SystemPower:
    """Return shutdown and sleep. A test replaces this function, so that none ends the real Windows."""
    return SystemPower()


def create_downloads(notify: Callable[[int], None]) -> Downloads:
    """Return the downloads. A test replaces this function, so that none reads or moves a real file."""
    return Downloads(notify=notify)


def create_system() -> SystemState:
    """Return how busy the computer is. A test replaces this function, so that none depends on the real one."""
    return SystemState()


def create_games(own_list: Path, system: SystemState) -> GameWatch:
    """Return what notices games. A test replaces this function, so that none looks at the user's programs."""
    return GameWatch(GameListStore(own_list), system.values)


def create_speaking(folder: Path, setting: Path, gaming: Callable[[], bool]) -> Speaking:
    """Return EREN's voice. A test replaces this function, so that none starts the real program."""
    return Speaking(folder, VoiceSettingStore(setting, otherwise=True), gaming=gaming)


def create_web_facade(paths: ExperimentalPaths) -> WebFacade:
    """Return EREN for KYRON Web, not started yet; reads only what the checks need and writes nothing.

    Args:
        paths: The checked paths from ``start_paths()``.

    Raises:
        PathIsolationError: If the guard is off, the folders are not held, a path is missing or not the
            planned one, or the runtime folder holds something that is not certainly KYRON Web's own.
    """
    if not guard_is_active():
        raise PathIsolationError("The guard for the original KYRON is not on.")
    if not isinstance(paths, ExperimentalPaths):
        raise PathIsolationError("EREN needs the checked paths of KYRON Web.")
    if not paths.held:
        raise PathIsolationError("The runtime folders are not protected against replacement.")
    planned = ExperimentalPaths(_present(paths, "runtime"))
    memory = _required(paths, planned, "memory")
    missions = _required(paths, planned, "missions")
    briefing = _required(paths, planned, "briefing")
    notifications = _required(paths, planned, "notifications")
    cards = _required(paths, planned, "knowledge")
    learned = _required(paths, planned, "experience")
    code_file = _required(paths, planned, "projects")
    plan_file = _required(paths, planned, "plans")
    cards_file = _required(paths, planned, "user_projects")
    collection_file = _required(paths, planned, "collections")
    flashcard_file = _required(paths, planned, "flashcards")
    recording_file = _required(paths, planned, "recordings")
    choice_file = _required(paths, planned, "choices")
    files = _required(paths, planned, "files_root")
    _required(paths, planned, "backups")
    _required(paths, planned, "forgotten")
    _required(paths, planned, "backup_config")
    applications = create_applications(_required(paths, planned, "apps_config"))
    sites = _required(paths, planned, "web_config")
    own_games = _required(paths, planned, "games_config")
    sorting = _required(paths, planned, "downloads_config")
    voice_setting = _required(paths, planned, "voice_config")
    quick = _required(paths, planned, "quick_config")
    alert_setting = _required(paths, planned, "alerts_config")
    protected = protected_files(paths)  # so that no crash and no recovery brings deleted data back
    paths.verify()
    runtime, chat = create_ai()
    experience = Experience(ExperienceStore(learned))
    learner = Learner(experience)
    registry = ExecutorRegistry(watch=Monitor(learner).watch)
    registry.add(applications.executor)
    windows = create_windows()
    registry.add(windows.executor)
    sound = create_sound()
    registry.add(sound.executor)
    workspace_files = create_files()
    registry.add(workspace_files.executor)
    galaxy = create_knowledge(workspace_files)
    registry.add(galaxy.executor)
    keeper = create_keeper(galaxy, cards)
    registry.add(keeper.executor)
    typing = create_typing(applications)
    registry.add(typing.executor)
    power = create_power()
    registry.add(power.executor)
    projects = create_code(code_file, applications)
    code_runs = create_code_runs(projects)
    registry.add(code_runs)
    computer = create_computer(workspace_files, paths.runtime.parent)
    registry.add(computer.executor)
    details = create_details(paths.logs)
    registry.add(details.executor)
    recorder = create_recorder(applications, recording_file)
    registry.add(recorder.executor)
    centre = Notifications(NotificationStore(notifications))
    downloads = create_downloads(centre.download_ready)
    registry.add(downloads.executor)
    manager = MissionManager(registry, MissionStore(missions, protected=protected["missions"]))
    apps = AppControl(applications, manager, sites)
    system = create_system()
    modes = ModeControl(system, apps.answer, runtime, games=create_games(own_games, system), notes=centre)
    speaking = create_speaking(paths.speaker, voice_setting, lambda: modes.mode == GAMING or recorder.recording)  # so that EREN is in no recording (CR-15)
    file_control = FileControl(workspace_files, manager)
    own_space = KeeperControl(keeper, galaxy, workspace_files, file_control, manager, chat, gaming=lambda: modes.rests,
                              other_change=lambda: downloads.done_at, tell=centre.shared_ready)
    code = CodeControl(projects, code_runs, manager)
    written = Programs(projects)
    programs = ProgramControl(written, code_runs, code, chat, lambda: modes.rests, explorer=workspace_files.show_folder)
    code.programs = programs
    known = KnowledgeControl(galaxy, workspace_files, manager, words_of=own_space.words_of)
    places = PlaceControl(known, own_space.show_star)
    places.in_develop = programs.which
    interrupted = Interrupted(manager)
    kept = UserProjects(CardStore(cards_file), written, projects, workspace_files, old=PlanStore(plan_file))
    plans = PlanControl(PlanStore(plan_file), kept, places, chat, lambda: modes.rests, missions=manager, interrupted=interrupted.found,
                        shared=lambda: len(keeper.waiting().files))
    programs.unfinished = plans.program
    own_projects = ProjectControl(kept, written, projects, code, places, workspace_files, lambda: modes.rests, explorer=workspace_files.show_folder)
    own_projects.step_of = plans.begun_in
    programs.done = own_projects.worked
    own_notes = NoteControl(create_notes(workspace_files, collection_file), places, workspace_files, chat, lambda: modes.rests)
    own_cards = FlashcardControl(Flashcards(FlashcardStore(flashcard_file)), places, chat, lambda: modes.rests)
    own_cards.text_of, plans.cards_due = own_notes.text_of, own_cards.due
    places.in_notes, own_projects.open_note = own_notes.about_open, own_notes.file_of_open
    recording = RecordControl(recorder, apps, manager, projects=kept, explorer=workspace_files.show_folder)
    own_projects.recordings_of = recording.recordings_of
    recording.tell = centre.recording_told
    modes.prepare = recording.answer
    plans.names = written.names
    plans.new_plan = NewPlan(kept, plans, written.names, lambda: _picked(recording), _finding(workspace_files, create_shared()), ChoiceStore(choice_file))
    plans.show_files = lambda footage: recording.show_files(footage)
    return WebFacade(
        RequestHandler(_LazyBrain()),
        missions=manager,
        apps=apps,
        windows=WindowControl(windows, manager),
        sound=SoundControl(sound, manager),
        workspace_files=file_control,
        knowledge=known,
        places=places,
        plans=plans,
        projects=own_projects,
        own_notes=own_notes,
        own_cards=own_cards,
        computer=ComputerControl(computer, manager),
        details=DetailControl(details, manager),
        recording=recording,
        choices=Choices(),
        keeper=own_space,
        code=code,
        programs=programs,
        experience=ExperienceControl(experience, learner=learner, research=Research(experience, chat, lambda: modes.rests), open_web=apps.open_web,
                                     show=own_space.show_star),
        typing=TypingControl(typing, manager),
        power=PowerControl(power, windows, manager),
        steps=StepControl(),
        notifications=centre,
        downloads=DownloadControl(downloads, manager, notes=centre, setting=DownloadSettingStore(sorting),
                                  gaming=lambda: modes.rests),
        modes=modes,
        interrupted=interrupted,
        speaking=speaking,
        quick=QuickMessages(QuickStore(quick)),
        guesser=Guesser(chat, lambda: modes.rests),
        alerts=Alerts(centre, VoiceSettingStore(alert_setting), speaking, gaming=lambda: modes.mode == GAMING or recorder.recording),
        health=Health(Parts(chat, lambda: modes.rests, speaking.problem, apps.view,
                            lambda: str(centre.view()["problem"]), memory, missions)),
        files=FileDiscovery(FileIndex(files / "index.sqlite3"),
                            FolderStore(files / "folders.json", protected=protected["folders"])),
        memory=UserMemory(memory, protected=protected["memory"], backups=ManagedBackups(paths)),
        briefings=BriefingDateStore(briefing),
        runtime=runtime,
        chat=chat,
    )


def _picked(recording: RecordControl) -> tuple[Pick, ...]:
    """Return the newest recordings as files that can be edited."""
    return tuple(Pick(one.name or Path(one.file).stem, f"recording:{one.number}", recording.about(one)) for one in recording.newest())


def _finding(workspaces: SystemFiles, shared: SystemFiles) -> Callable[[str, str], tuple[Pick, ...]]:
    """Return what looks for files of one kind in the workspaces and in the Shared Workspace, the newest first. OBS's recordings are offered apart."""
    def find(words: str, kind: str) -> tuple[Pick, ...]:
        found = []
        for files in (workspaces, shared):
            for one in files.search(words, extensions=frozenset(f".{ending}" for ending in CATEGORIES[kind].split()), folders=False).files:
                behind = files.behind(one.key)
                if behind is not None and not (files is shared and f"\\{RECORDINGS[0]}\\".casefold() in behind.record.path.casefold()):
                    found.append((one.changed, Pick(one.name, behind.record.path, one.place, behind if files is workspaces else None)))
        found.sort(key=lambda one: -one[0])
        return tuple(pick for _, pick in found)
    return find


def _present(paths: ExperimentalPaths, name: str) -> Path:
    """Return the path called ``name``; never ``None``, which a store would read as "use the original's"."""
    path = getattr(paths, name, None)
    if not isinstance(path, Path):
        raise PathIsolationError(f"The path for {name} is missing.")
    return path


def _required(paths: ExperimentalPaths, planned: ExperimentalPaths, name: str) -> Path:
    """Return the path called ``name`` if it is the planned one and really inside the runtime folder."""
    path = _present(paths, name)
    if path != getattr(planned, name):
        raise PathIsolationError(f"The path for {name} is not the planned one.")
    return paths.require_inside(path)
