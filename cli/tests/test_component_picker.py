# test_component_picker.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""The picker follows the keys, asks once more, and never waits without a terminal."""

from __future__ import annotations

import io

import pytest
from rich.console import Console as RichConsole
from sushicore.console_memory import RecordingConsole
from sushicore.key_reader import Key
from sushicore.key_reader_memory import InMemoryKeyReader
from sushicore.provision.selection import components, selection_of
from sushicore.provision.toolchain_selection import ToolchainSelection
from sushicore.theme import Theme

from sushihub.services.component_picker import ComponentPicker

pytestmark = pytest.mark.small

K_FIRST, K_SECOND = (component.key for component in components()[:2])


class _Terminal(RecordingConsole):
    """A console whose drawing goes to a text in memory and whose questions have fixed answers."""

    def __init__(self, *answers: str, draws: bool = True) -> None:
        """Keep the answers, and whether the drawing goes to a terminal."""
        super().__init__()
        self.output = io.StringIO()
        self.console = RichConsole(file=self.output, force_terminal=draws, width=120, height=30,
                                   color_system=None)
        self.theme = Theme()
        self.asked: list[str] = []
        self._replies = iter(answers)

    def prompt(self, message: str, default: str | None = None) -> str:
        """Record the question and return the next answer."""
        self.asked.append(message)
        return next(self._replies)


def _pick(terminal: _Terminal, *keys: Key | str,
          reads_keys: bool = True) -> ToolchainSelection | None:
    """Open the picker with nothing checked and press *keys*."""
    picker = ComponentPicker(terminal, InMemoryKeyReader(*keys), lambda: reads_keys)
    return picker.pick(selection_of([]))


def test_the_checked_components_are_returned_after_a_yes():
    """Checks the first two rows, and an unknown key changes nothing."""
    terminal = _Terminal("y")
    picked = _pick(terminal, " ", Key.DOWN, "x", " ", Key.ENTER)
    assert picked == selection_of([K_FIRST, K_SECOND])
    assert all(any(key in line for line in terminal.texts("info")) for key in (K_FIRST, K_SECOND))


@pytest.mark.parametrize("key", [Key.ESCAPE, "q"])
def test_leaving_returns_nothing_and_asks_nothing(key):
    """The command then installs nothing."""
    terminal = _Terminal()
    assert _pick(terminal, " ", key) is None
    assert terminal.asked == []


def test_a_no_goes_back_to_the_boxes_as_they_were():
    """Checks the first row, declines, checks the second row too and agrees."""
    terminal = _Terminal("", "yes")
    picked = _pick(terminal, " ", Key.ENTER, Key.DOWN, " ", Key.ENTER)
    assert picked == selection_of([K_FIRST, K_SECOND])
    assert len(terminal.asked) == 2


def test_an_empty_choice_is_called_one():
    """A person who checks nothing hears it before the question."""
    terminal = _Terminal("y")
    assert _pick(terminal, Key.ENTER) == selection_of([])
    assert len(terminal.texts("warn")) == 1


def test_every_component_and_the_keys_are_drawn():
    """A person sees what can be picked and how."""
    terminal = _Terminal()
    _pick(terminal, Key.ESCAPE)
    drawn = terminal.output.getvalue()
    assert all(component.key in drawn for component in components())
    assert "space toggle" in drawn


@pytest.mark.parametrize(("reads_keys", "draws"), [(False, True), (True, False)],
                         ids=["no input", "no output"])
def test_a_job_without_a_terminal_gets_what_the_boxes_open_on(reads_keys, draws):
    """No key is read, and the warning says so."""
    terminal = _Terminal(draws=draws)
    assert _pick(terminal, reads_keys=reads_keys) == selection_of([])
    assert (len(terminal.texts("warn")), terminal.asked) == (1, [])
