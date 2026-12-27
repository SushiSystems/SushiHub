# test_customize.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""`hub install --customize` opens on the selection the present modules imply."""

from __future__ import annotations

import io
from types import SimpleNamespace

import pytest
from sushicore.console_memory import RecordingConsole
from sushicore.provision.selection import selection_of

from sushihub.services import customize


@pytest.mark.small
def test_a_job_without_a_terminal_keeps_the_selection_it_was_given(monkeypatch):
    """The input of this process is asked, and the console of the command says what happens."""
    out = RecordingConsole()
    monkeypatch.setattr("sys.stdin", io.StringIO())
    monkeypatch.setattr(customize, "console", SimpleNamespace(current=lambda: out))

    assert customize.choose_components(selection_of(["oneapi"])) == selection_of(["oneapi"])
    assert len(out.texts("warn")) == 1
