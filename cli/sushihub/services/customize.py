# customize.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""Runs the two questions of `hub install --customize`: the devices, then the components."""

from __future__ import annotations

import sys

from sushicore.command_surface.devices_service import DevicesRequest, DevicesService
from sushicore.provision.toolchain_selection import ToolchainSelection

from .. import console
from .component_picker import ComponentPicker


def choose_devices(service: DevicesService) -> int:
    """Let the person set what each device is used for, and return the exit code.

    Without an interactive terminal nothing is asked and the stored choice stays.
    """
    return service.devices(DevicesRequest(choose=True)) if sys.stdin.isatty() else 0


def choose_components(defaults: ToolchainSelection | None = None) -> ToolchainSelection | None:
    """Return the components the person picked, or None when they cancelled.

    Args:
        defaults: The selection to open on, typically the one the present modules imply.
    """
    return ComponentPicker(console.current()).pick(defaults)
