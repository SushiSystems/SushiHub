# component_picker.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""Asks a person in the terminal which components `hub install --customize` installs."""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Any, final

from rich.align import Align
from rich.console import Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from sushicore.key_reader import Key, KeyReader, current_key_reader
from sushicore.provision.toolchain_selection import ToolchainSelection
from sushicore.theme import Theme

from .component_checklist import ComponentChecklist

#: The line under the components.
K_KEYS = "↑/↓ move    space toggle    enter continue    esc cancel"


@final
class ComponentPicker:
    """Draws one row to a component, follows the keys and asks once more before it returns.

    Args:
        console: The CLI's console; its ``console`` is drawn on in the colours of its ``theme``.
        keys: Reads the keys; those of this terminal when None.
        reads_keys: Tells whether the standard input is a terminal; asks it when None. Windows says
            yes for an empty input too, so the drawing has to go to a terminal as well.
    """

    def __init__(self, console: Any, keys: KeyReader | None = None,
                 reads_keys: Callable[[], bool] | None = None) -> None:
        """Store what is drawn on and what reads the keys."""
        self._console = console
        self._keys = keys or current_key_reader()
        self._reads_keys = reads_keys or sys.stdin.isatty

    def pick(self, defaults: ToolchainSelection | None = None) -> ToolchainSelection | None:
        """Return the selection, or None when the person cancelled.

        Without a terminal nothing is asked, and the selection is the one the boxes open on.

        Args:
            defaults: The selection to open on; every component when None.
        """
        checklist = ComponentChecklist(defaults)
        if not (self._reads_keys() and self._console.console.is_terminal):
            self._console.warn("Not a TTY; --customize needs an interactive terminal. "
                               "Proceeding with the selection it would have opened on.")
            return checklist.selection()
        while self._follow_keys(checklist):
            if self._confirms(checklist):
                return checklist.selection()
        return None

    def _follow_keys(self, checklist: ComponentChecklist) -> bool:
        """Change *checklist* until enter, and report False when the person left instead."""
        theme = self._console.theme
        steps: dict[Key | str, Callable[[], None]] = {
            Key.UP: lambda: checklist.move(-1), Key.DOWN: lambda: checklist.move(1),
            " ": checklist.toggle,
        }
        with Live(_view(checklist, theme), console=self._console.console, auto_refresh=False,
                  screen=True) as live:
            while (key := self._keys.read()) not in (Key.ENTER, Key.ESCAPE, "q"):
                steps.get(key, lambda: None)()
                live.update(_view(checklist, theme), refresh=True)
        return key is Key.ENTER

    def _confirms(self, checklist: ComponentChecklist) -> bool:
        """Name what will be downloaded and report whether the person agrees."""
        chosen = checklist.checked()
        if chosen:
            self._console.info("These dependencies will be downloaded:")
            for key, label in chosen:
                self._console.info(f"  {key}: {label}")
        else:
            self._console.warn("Nothing selected — this installs no toolchains.")
        answer = self._console.prompt("Are you sure? (y/N)", "n")
        return answer.strip().lower() in ("y", "yes")


def _view(checklist: ComponentChecklist, theme: Theme) -> Align:
    """Return the drawing of *checklist*: a title, one row to a component, and the keys."""
    rows = Table.grid(padding=(0, 1))
    for index, (key, label) in enumerate(checklist.rows):
        is_focused, is_checked = index == checklist.focus, checklist.is_checked(key)
        rows.add_row(
            Text("›" if is_focused else " ", style=theme.header),
            Text("●" if is_checked else "○",
                 style=theme.success if is_checked else theme.muted),
            Text(key, style=theme.header if is_focused else "bold"),
            Text(label, style=theme.muted))
    body = Group(Text("Select the components to install", style=theme.header), Text(""), rows,
                 Text(""), Text(K_KEYS, style=theme.muted))
    return Align.center(Panel(body, padding=(1, 2), border_style=theme.muted))
