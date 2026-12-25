# test_customize.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""The picker opens on the selection it is given and returns it where no terminal answers."""

import io

import pytest
from sushicore.provision.selection import components, selection_of
from sushicore.provision.toolchain_selection import ToolchainSelection

from sushihub.services import customize


@pytest.fixture(autouse=True)
def _no_terminal(monkeypatch):
    """Answer from an input that is no terminal."""
    monkeypatch.setattr("sys.stdin", io.StringIO())


@pytest.mark.small
@pytest.mark.parametrize("keys", [(), ("oneapi",), ("sushisycl", "gpu")])
def test_the_picker_opens_on_the_selection_it_is_given(keys):
    assert customize.choose_components(selection_of(keys)) == selection_of(keys)


@pytest.mark.small
def test_the_picker_without_a_selection_opens_with_every_component_on():
    everything = selection_of([component.key for component in components()])
    assert customize.choose_components() == everything != ToolchainSelection()
