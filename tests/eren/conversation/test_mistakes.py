"""Web TM-1: typing mistakes in commands."""

from __future__ import annotations

import pytest

from eren.conversation.control import corrected
from eren.conversation.mistakes import commands, meant
from eren.core.web_steps import _is_step, judge

WRONG = {
    "opne notepad": "open notepad", "open notpad": "open notepad", "open notepda": "open notepad", "opn obs": "open obs",
    "poen notepad": "open notepad", "oepn notepad": "open notepad", "open notepadd": "open notepad", "Open Notpad!": "open notepad",
    "launhc blender": "launch blender", "open blendr": "open blender", "open calculater": "open calculator", "open calclator": "open calculator",
    "open camra": "open camera", "opan youtube": "open youtube", "open youtub": "open youtube", "open gogle": "open google",
    "open visual studio cdoe": "open visual studio code", "open taks manager": "open task manager", "open setings": "open settings",
    "please opne notepad": "open notepad", "hey eren, opne notepad please": "open notepad", "can you opne notepad": "open notepad",
    "increse volume": "increase volume", "increase the volum": "increase volume", "decrase volume": "decrease volume",
    "set volum to 40": "set volume to 40", "set the volume ot 40": None, "set volum to 40%": "set volume to 40%", "unmtue": "unmute",
    "turn up the volmue": "turn up the volume", "increase volum by 10": "increase volume by 10",
    "show my dowloads": "show my downloads", "shwo my downloads": "show my downloads", "organise my downlods": "organise my downloads",
    "sort my downlaods": "sort my downloads", "sort downloads automaticaly": "sort downloads automatically",
    "stop sorting automaticly": "stop sorting automatically",
    "show my windws": "show my windows", "shwo windows": "show my windows", "close this windw": "close this window",
    "minimze brave": "minimize brave", "minimise brvae": "minimise brave", "close brvae": "close brave", "swtich to notepad": "switch to notepad",
    "switch to notpad": "switch to notepad", "maximise notepda": "maximise notepad", "restore notpad": "restore notepad",
    "show recnt files": "show recent files", "open my C workspce": "open my c workspace", "scrol down in notepad": "scroll down in notepad",
    "scroll down in notpad": "scroll down in notepad",
    "shut dwon my pc": "shut down my pc", "shut down my computr": "shut down my computer", "put the pc to slep": "put the pc to sleep",
    "gamming mode": "gaming mode", "gaming mdoe": "gaming mode", "creaton mode": "creation mode", "nomral mode": "normal mode",
    "is a game runing": "is a game running", "quite mode": "quiet mode", "show notifcations": "show my notifications",
    "show my notificatoins": "show my notifications", "clear notificatons": "clear notifications",
    "serch google for blender": "search google for blender", "search gogle for Blender Tutorials": "search google for Blender Tutorials",
    "search youtub for cats": "search youtube for cats", "type Helo Wrld in notpad": "type Helo Wrld in notepad",
    "tpye hello in notepad": "type hello in notepad", "type \"a  and, b\" in notpad": "type \"a  and, b\" in notepad",
}
TALK = """how are you|tell me about youtube|I opened a shop yesterday|what is the volume of a sphere|write a story about windows
the game was fun|show me love|my window is broken|open source is great|should I open youtube|I like sleep|where is my mind
explain mode in statistics|how do I sort a list in python|opening night was fun|what does mute mean|closed doors|close doors
quite good|note that|close the dor|open the door|set the table|show my friends|don't opne notepad|do not opne notepad
never opne notepad|dont shut dwon my pc|never shut dwon my pc|don't shut dwon my pc|I want to opne notepad tomorrow
why did you opne notepad|opne notepad tomorrow|opne notepad or not|start stream|start streams|should I shut dwon my pc
how do I opne notepad|what happens when I opne notepad|my friend said opne notepad|good morning|good night|thank you|thanks a lot
what time is it|tell me a joke|who are you|where are you|are you there|I am tired|I am happy|what is a computer|what is python
explain recursion|what is the capital of France|how old is the universe|write a poem|write a letter|translate hello
summarise this|what should I cook|I need help with my homework|how does a car work|the weather is nice|it is cold|start again
start over|open question|open minded|open wound|close friend|close friends|close call|close enough|restore order|restore peace
minimise risk|minimise the risk|maximise profit|maximise my profit|launch party|launch date|start small|start slowly|switch to tea
switch to coffee|put the kids to sleep|put the baby to sleep|shut up|shut the door|clear skies|clear water|normal people|normal day
creation story|gaming chair|game over|recent news|show business|sort of|sort it|raise children|raise money|lower prices|lower back
turn left|turn right|turn the page|scroll of truth|type of music|types of clouds|search for meaning|search party|find a way
is anyone there|is water wet|my notes|quiet night|quiet people|undo the damage|what do you think|what did you say|this is a gift
set goals to 5|we moved to Bern|find budgt|find recepie|opne budgt|look for my kesy|one two three|yes|no|maybe|ok|hm|a|42|gaming code|show my names|write open source code|make a notepad clone""".replace("\n", "|").split("|")


@pytest.mark.parametrize("text", WRONG)
def test_a_command_with_a_mistake(text):
    assert meant(text, _is_step) == WRONG[text] and (WRONG[text] is None or judge(WRONG[text]))


@pytest.mark.parametrize("text", TALK)
def test_conversation_is_no_mistake(text):
    assert meant(text, _is_step) is None


def test_there_are_enough_examples():
    assert len(WRONG) >= 60 and len(TALK) >= 100


@pytest.mark.parametrize("command", commands())
def test_every_command_of_the_list_is_understood_and_is_no_mistake_itself(command):
    assert _is_step(command) and meant(command, _is_step) is None


@pytest.mark.parametrize("text", ["opne ntoepad pleese", "increse volmue bey 10", "type hello in ntpd", "opne \"notepad\"", "opne\nnotepad",
                                  "please please please please please opne notepad now and then", "o n", "", " ", "." * 50, "opne " * 5000,
                                  "type my password in notpad", "scrol dwon in notpad"])
def test_too_much_is_wrong(text):
    assert meant(text, _is_step) is None


def test_two_commands_that_are_equally_near_are_not_guessed():
    assert meant("quilt mode", _is_step) is None or judge(meant("quilt mode", _is_step))
    assert meant("minimixe brave", _is_step) is None  # minimise or minimize


def test_the_caller_has_the_last_word():
    assert meant("opne notepad", lambda command: False) is None


@pytest.mark.parametrize("text, better", [
    ("opne notepad and mute", "open notepad and mute"), ("open notepad and mtute", "open notepad and mute"),
    ("open notepad, then type helo wrld, unmtue", "open notepad, then type helo wrld, unmute"),
    ("open notepad and type opne in notpad", "open notepad and type opne in notepad"),
    ("find salt and opne youtube", "find salt and open youtube"),
    ("open notepad and mute", None), ("opne notepad and fly away", None), ("I like tea and unmtue", None), ("opne notepad", None),
    ("type \"opne notepad, unmtue\" in notepad and mute", None)])
def test_a_mistake_in_one_of_several_steps(text, better):
    assert corrected(text, _is_step, lambda step: meant(step, _is_step)) == better
