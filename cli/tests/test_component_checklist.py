# test_component_checklist.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""The boxes of the picker open on a selection and give the changed one back."""

from __future__ import annotations

import pytest
from sushicore.provision.selection import components, selection_of
from sushicore.provision.toolchain_selection import ToolchainSelection

from sushihub.services.component_checklist import ComponentChecklist

pytestmark = pytest.mark.small


@pytest.mark.parametrize("keys", [(), ("oneapi",), ("sushisycl", "intel-llvm")])
def test_it_opens_on_the_selection_it_is_given(keys):
    """Nothing was changed yet."""
    assert ComponentChecklist(selection_of(keys)).selection() == selection_of(keys)


def test_it_opens_with_every_component_when_nothing_is_given():
    """A person then clears what they do not want."""
    everything = selection_of([component.key for component in components()])
    assert ComponentChecklist().selection() == everything != ToolchainSelection()


@pytest.mark.parametrize("gpu", [True, False])
def test_a_change_leaves_whether_the_run_serves_gpus(gpu):
    """The devices are chosen elsewhere."""
    checklist = ComponentChecklist(selection_of([], gpu=gpu))
    checklist.toggle()
    assert checklist.selection() == selection_of([components()[0].key], gpu=gpu)


def test_the_focus_goes_around_the_ends():
    """One step up from the first row is the last one."""
    checklist = ComponentChecklist()
    checklist.move(-1)
    assert checklist.focus == len(components()) - 1
    checklist.move(1)
    assert checklist.focus == 0


def test_a_second_toggle_clears_the_box():
    """Checked and cleared again, the component is not in the list."""
    checklist, first = ComponentChecklist(selection_of([])), components()[0]
    checklist.toggle()
    assert checklist.is_checked(first.key)
    assert checklist.checked() == ((first.key, first.label),)
    checklist.toggle()
    assert checklist.checked() == ()
