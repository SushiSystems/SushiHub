# customize.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""Runs the interactive component picker behind `hub install --customize`.

Keys are read directly (msvcrt on Windows, termios on Unix) and rows drawn with rich. A
non-interactive stdin falls back to the selection the picker opened on. The key bindings are
in cli/README.md, "Notes on the source".
"""

from __future__ import annotations

import sys

from rich.align import Align
from rich.console import Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .. import console
from sushicore.provision.selection import components, enabled_keys, selection_of
from sushicore.provision.toolchain_selection import ToolchainSelection


def _getch() -> tuple[str, str]:
    """Read one keypress as (kind, value): kind is 'char' or 'arrow'.

    Arrow values are normalised to 'left'|'right'|'up'|'down'.
    """
    try:
        import msvcrt  # Windows
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):  # arrow / function key prefix
            code = msvcrt.getwch()
            return ("arrow", {"K": "left", "M": "right", "H": "up", "P": "down"}.get(code, ""))
        return ("char", ch)
    except ImportError:
        import termios
        import tty
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            ch = sys.stdin.read(1)
            if ch == "\x1b":  # escape — could be a bare ESC or an arrow sequence
                seq = sys.stdin.read(2)
                return ("arrow", {"[D": "left", "[C": "right", "[A": "up", "[B": "down"}.get(seq, "esc"))
            return ("char", ch)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)


def _row(key: str, label: str, checked: bool, focused: bool) -> Table:
    pointer = Text("›", style=f"bold {console.accent}") if focused else Text(" ")
    box = Text("●" if checked else "○", style="bold green" if checked else "grey50")
    name = Text(key, style=f"bold {console.accent}" if focused else "bold")
    desc = Text(label, style="dim")

    row = Table.grid(padding=(0, 1))
    row.add_column(width=1)
    row.add_column(width=1)
    row.add_column(width=13)
    row.add_column()
    row.add_row(pointer, box, name, desc)
    return row


def _render(items, checked, focus):
    rows = Group(*(_row(k, lbl, checked[i], i == focus) for i, (k, lbl) in enumerate(items)))
    head = Text("Select the components to install", style=f"bold {console.accent}")
    foot = Text("↑/↓ move    space toggle    enter continue    esc cancel", style="dim")
    body = Group(head, Text(""), rows, Text(""), foot)
    panel = Panel(body, padding=(1, 2), border_style="grey37", title="hub install --customize",
                  title_align="left")
    return Align.center(panel)


def _selection_from_checked(items, checked) -> ToolchainSelection:
    """Return the selection of the checked boxes."""
    return selection_of([key for (key, _label), on in zip(items, checked) if on])


def _confirm(items, checked) -> bool:
    chosen = [(items[i][0], items[i][1]) for i in range(len(items)) if checked[i]]
    console.console.print()
    if chosen:
        console.console.print("[bold]The following dependencies will be downloaded:[/bold]")
        for key, label in chosen:
            console.console.print(f"  [success]•[/success] [success]{key}[/success] — {label}")
        console.console.print()
    else:
        console.warn("Nothing selected — this installs no toolchains.")
    return console.prompt("Are you sure? (y/N)", "n").strip().lower() in ("y", "yes")


def _initial_checks(items, defaults: ToolchainSelection | None) -> list[bool]:
    """Return the box states the picker opens on, one per component; all on without defaults."""
    if defaults is None:
        return [True] * len(items)
    enabled = enabled_keys(defaults)
    return [key in enabled for key, _label in items]


def choose_components(defaults: ToolchainSelection | None = None) -> ToolchainSelection | None:
    """Run the picker. Return the selection, or None if the user cancelled.

    Args:
        defaults: The selection to open on, typically the one the present modules imply.
    """
    from rich.live import Live

    items = [(component.key, component.label) for component in components()]
    checked = _initial_checks(items, defaults)
    if not sys.stdin.isatty():
        console.warn("Not a TTY; --customize needs an interactive terminal. "
                     "Proceeding with the selection it would have opened on.")
        return _selection_from_checked(items, checked)

    focus = 0
    while True:  # selection -> confirm; loop back if not confirmed
        with Live(_render(items, checked, focus), console=console.console,
                  auto_refresh=False, screen=True) as live:
            while True:
                kind, val = _getch()
                if kind == "arrow" and val == "up":
                    focus = (focus - 1) % len(items)
                elif kind == "arrow" and val == "down":
                    focus = (focus + 1) % len(items)
                elif kind == "char" and val == " ":
                    checked[focus] = not checked[focus]
                elif kind == "char" and val in ("\r", "\n"):
                    break  # continue to confirmation
                elif (kind == "char" and val in ("\x1b", "q")) or (kind == "arrow" and val == "esc"):
                    return None
                live.update(_render(items, checked, focus), refresh=True)
        if _confirm(items, checked):
            return _selection_from_checked(items, checked)
        # not confirmed: drop back into the picker so they can adjust.
