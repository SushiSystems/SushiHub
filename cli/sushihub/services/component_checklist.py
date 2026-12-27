# component_checklist.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""Holds what a person checked in the picker of `hub install --customize`."""

from __future__ import annotations

from typing import final

from sushicore.provision.selection import components, enabled_keys, selection_of
from sushicore.provision.toolchain_selection import ToolchainSelection


@final
class ComponentChecklist:
    """One box to a component, and the row the keys act on.

    Args:
        defaults: The selection the boxes show at first; every box is checked when None.
    """

    def __init__(self, defaults: ToolchainSelection | None = None) -> None:
        """Check the boxes of *defaults* and put the focus on the first row."""
        self.rows = tuple((component.key, component.label) for component in components())
        self.focus = 0
        self._checked = set(key for key, _label in self.rows) if defaults is None else (
            set(enabled_keys(defaults)))
        self._gpu = defaults is None or defaults.gpu

    def move(self, step: int) -> None:
        """Move the focus by *step* rows, around the ends."""
        self.focus = (self.focus + step) % len(self.rows)

    def toggle(self) -> None:
        """Check the box in focus, or clear it."""
        self._checked ^= {self.rows[self.focus][0]}

    def is_checked(self, key: str) -> bool:
        """Report whether the box of *key* is checked."""
        return key in self._checked

    def checked(self) -> tuple[tuple[str, str], ...]:
        """Return the key and the label of each checked box."""
        return tuple(row for row in self.rows if row[0] in self._checked)

    def selection(self) -> ToolchainSelection:
        """Return the checked components; the run serves GPUs where the defaults did."""
        return selection_of([key for key, _label in self.checked()], gpu=self._gpu)
