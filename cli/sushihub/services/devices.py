# devices.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""Runs sushicore's `devices` service with the `result` event every hub command ends with."""

from __future__ import annotations

from typing import Any, final

from sushicore.command_surface.devices_service import DevicesRequest, DevicesService


@final
class HubDevices:
    """The devices of this machine, as `hub devices` lists and chooses them.

    Args:
        service: Lists and chooses the devices.
        console: The console the ``result`` event goes to.
    """

    def __init__(self, service: DevicesService, console: Any) -> None:
        """Store the service and the console."""
        self._service = service
        self._console = console

    def devices(self, request: DevicesRequest) -> int:
        """List or choose as *request* says, report the outcome and return the exit code."""
        code = self._service.devices(request)
        self._console.result(code == 0, {})
        return code
