# test_devices_command.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""`hub devices` and what `hub install` does with the levels it stores."""

from __future__ import annotations

from pathlib import Path

import pytest
from sushicore.command_surface.devices_service import DevicesRequest
from sushicore.console_memory import RecordingConsole
from sushicore.devices import (
    DeviceKind, DeviceLevel, DeviceSelection, MachineDevice, MakerToolkit, SelectedDevice,
)
from sushicore.devices.device_toolkits_memory import InMemoryDeviceToolkits
from sushicore.provision.install_context import InstallContext
from sushicore.provision.toolchain_selection import ToolchainSelection

from sushihub.services import customize
from sushihub.services import setup as setup_svc
from sushihub.services.devices import HubDevices

pytestmark = pytest.mark.small

K_RADEON = MachineDevice(DeviceKind.CARD, "AMD Radeon RX 9060 XT", "amd", "gfx1200")


class _Service:
    """The shared service, recording what it was asked and answering one code."""

    def __init__(self, code: int = 0) -> None:
        """Start with nothing asked; *code* is what every request ends with."""
        self.code = code
        self.asked: list[DevicesRequest] = []

    def devices(self, request: DevicesRequest) -> int:
        """Record *request* and return the fixed code."""
        self.asked.append(request)
        return self.code


@pytest.mark.parametrize("code", [0, 1])
def test_the_command_ends_with_one_result_event(code):
    """A machine reader waits for that event, as it does after every hub command."""
    service, out = _Service(code), RecordingConsole(machine=True)
    assert HubDevices(service, out).devices(DevicesRequest("9060", "off")) == code
    assert [call.args for call in out.calls if call.kind == "result"] == [(code == 0, {})]
    assert service.asked == [DevicesRequest("9060", "off")]


@pytest.mark.parametrize(("interactive", "asked"), [(True, 1), (False, 0)])
def test_customize_opens_the_devices_only_for_a_person(monkeypatch, interactive, asked):
    """An unattended run keeps the stored choice."""
    service = _Service()
    monkeypatch.setattr("sys.stdin.isatty", lambda: interactive, raising=False)
    assert customize.choose_devices(service) == 0
    assert service.asked == [DevicesRequest(choose=True)] * asked


class _Pipeline:
    """An install pipeline that records the context it was run with."""

    def __init__(self) -> None:
        """Start without a run."""
        self.ran: list[InstallContext] = []

    def run(self, ctx: InstallContext, show_progress: bool = True) -> bool:
        """Record *ctx* and succeed."""
        self.ran.append(ctx)
        return True


@pytest.mark.parametrize(("gpu", "makers"), [(True, ("amd",)), (False, ())])
def test_an_install_follows_the_devices_of_the_machine(monkeypatch, fake_cfg, gpu, makers):
    """The levels reach the steps, and a run that serves no GPU reads no driver."""
    pipeline = _Pipeline()
    ctx = InstallContext(cfg=fake_cfg, selection=ToolchainSelection(gpu=gpu))
    monkeypatch.setattr(setup_svc, "build_pipeline", lambda **options: (pipeline, ctx))
    machine = DeviceSelection((SelectedDevice(K_RADEON, DeviceLevel.USE),))

    assert setup_svc.run("detect", read_devices=lambda platform, warn: machine) == 0

    assert pipeline.ran[0].devices.makers() == makers


@pytest.mark.parametrize(("folder", "named"), [(None, True), (Path("rocm"), False)])
def test_an_install_names_only_the_toolkits_it_brings(monkeypatch, fake_cfg, folder, named):
    """A toolkit that is here and serves the card is not announced as an install."""
    ctx = InstallContext(cfg=fake_cfg, selection=ToolchainSelection(gpu=True))
    out = RecordingConsole()
    monkeypatch.setattr(setup_svc, "build_pipeline", lambda **options: (_Pipeline(), ctx))
    monkeypatch.setattr(setup_svc, "console", out)
    toolkits = InMemoryDeviceToolkits(amd=MakerToolkit("ROCm", folder))
    monkeypatch.setattr(setup_svc, "RegisteredToolkits", lambda cfg, dependency_home: toolkits)
    machine = DeviceSelection((SelectedDevice(K_RADEON, DeviceLevel.USE),))

    setup_svc.run("provision", dry_run=True, read_devices=lambda platform, warn: machine)

    assert any("ROCm" in line for line in out.texts("info")) is named
