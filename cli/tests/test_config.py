# test_config.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""The workspace names its SYCL toolchain, and only a name sushicore knows is accepted."""

import pytest
from sushicore.provision.toolchains.registry import UnknownToolchainError

from sushihub.config import load_config, workspace_file


def _write_tool(root, toolchain: str) -> None:
    """Write a workspace file that chooses *toolchain*."""
    target = workspace_file(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f'[tool]\ntoolchain = "{toolchain}"\n', encoding="utf-8")


@pytest.mark.small
def test_the_workspace_file_chooses_the_toolchain(workspace):
    _write_tool(workspace, "sushisycl")
    assert load_config().toolchain == "sushisycl"


@pytest.mark.small
def test_a_variable_of_sushiruntime_does_not_choose_for_the_workspace(workspace, monkeypatch):
    monkeypatch.setenv("SR_SYCL_TOOLCHAIN", "oneapi")
    _write_tool(workspace, "sushisycl")
    assert load_config().toolchain == "sushisycl"


@pytest.mark.small
def test_an_unknown_toolchain_stops_with_the_known_names(workspace):
    _write_tool(workspace, "dpcpp")
    with pytest.raises(UnknownToolchainError, match="intel-llvm"):
        load_config()
