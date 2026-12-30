# test_selection.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""A toolchain is selected because a present module requires it and the machine lacks it."""

import pytest
from sushicore.provision.manifests import base_fragment
from sushicore.provision.selection import enabled_keys
from sushicore.provision.toolchain_selection import ToolchainSelection

from sushihub.setup.dependency_source import SHARED_OWNER, manifest_sources
from sushihub.setup import factory
from sushihub.setup.factory import STEP_NAMES, build_pipeline, derived_selection

from .conftest import MemorySource, dep

K_RUNTIME_TOOLCHAINS = ("intel-llvm", "adaptivecpp", "oneapi")


@pytest.fixture
def workspace(monkeypatch, tmp_path):
    """Point the workspace at an empty temporary directory."""
    monkeypatch.setenv("SUSHISTACK_HOME", str(tmp_path))
    return tmp_path


def _machine_holds(monkeypatch, *names: str) -> None:
    """Report the SYCL toolchains *names* on this machine and no other."""
    monkeypatch.setattr(factory, "toolchain_presence", lambda cfg, home=None: {
        name: name in names for name in K_RUNTIME_TOOLCHAINS})


@pytest.fixture
def bare_machine(monkeypatch):
    """Report no SYCL toolchain on this machine."""
    _machine_holds(monkeypatch)


def _runtime() -> MemorySource:
    """Return a source declaring the runtime's three SYCL toolchains."""
    return MemorySource([dep("cmake")] + [
        dep(name, "sushiruntime", provides="sycl-toolchain")
        for name in K_RUNTIME_TOOLCHAINS])


@pytest.mark.small
def test_empty_workspace_selects_no_toolchain_but_keeps_the_gpu_on(fake_cfg, bare_machine):
    sel = derived_selection(MemorySource([dep("cmake"), dep("ninja")]), fake_cfg)
    assert sel == ToolchainSelection(gpu=True)


@pytest.mark.small
def test_a_bare_install_selects_one_sycl_toolchain(fake_cfg, bare_machine):
    sel = derived_selection(_runtime(), fake_cfg)
    assert (enabled_keys(sel), sel.gpu) == (["intel-llvm"], True)


@pytest.mark.small
def test_a_present_chosen_toolchain_selects_no_download(fake_cfg, monkeypatch):
    _machine_holds(monkeypatch, "oneapi")
    fake_cfg.toolchain = "oneapi"
    sel = derived_selection(_runtime(), fake_cfg)
    assert not sel.toolchains


@pytest.mark.small
def test_the_workspace_choice_is_installed_when_the_machine_holds_another(fake_cfg, monkeypatch):
    _machine_holds(monkeypatch, "intel-llvm")
    fake_cfg.toolchain = "oneapi"
    assert derived_selection(_runtime(), fake_cfg).toolchains == {"oneapi"}


@pytest.mark.small
def test_a_shared_fragment_cannot_select_a_toolchain(fake_cfg, bare_machine):
    sel = derived_selection(MemorySource([dep("intel-llvm", "shared")]), fake_cfg)
    assert not sel.toolchains


@pytest.mark.medium
def test_the_base_fragment_comes_from_sushicore(workspace):
    assert manifest_sources()[0] == (base_fragment(), SHARED_OWNER)


@pytest.mark.medium
def test_a_shipped_fragment_is_owned_by_the_name_in_its_filename(workspace):
    owners = {path.name: owner for path, owner in manifest_sources()}
    assert owners["gui.deps.toml"] == "gui"


@pytest.mark.medium
def test_build_pipeline_defaults_to_the_derived_selection(fake_cfg, bare_machine, workspace):
    src = MemorySource([dep("cmake"), dep("intel-llvm", "sushiruntime")])
    _pipeline, ctx = build_pipeline(only="detect", cfg=fake_cfg, source=src, managers=[])
    assert (enabled_keys(ctx.selection), ctx.gpu) == (["intel-llvm"], True)


@pytest.mark.medium
def test_build_pipeline_installs_an_explicit_selection_in_place_of_the_derived_one(
        fake_cfg, bare_machine, workspace):
    src = MemorySource([dep("intel-llvm", "sushiruntime")])
    _p, ctx = build_pipeline(only="detect", cfg=fake_cfg, source=src, managers=[],
                             selection=ToolchainSelection(frozenset({"oneapi"})))
    assert enabled_keys(ctx.selection) == ["oneapi"]


@pytest.mark.medium
def test_build_pipeline_keeps_the_toolchain_of_the_workspace(fake_cfg, bare_machine, workspace):
    fake_cfg.toolchain = "sushisycl"
    _p, ctx = build_pipeline(only="configure", cfg=fake_cfg, source=_runtime(), managers=[])
    assert ctx.active_toolchain == "sushisycl"


@pytest.mark.medium
def test_build_pipeline_serves_no_gpu_when_the_selection_says_so(
        fake_cfg, bare_machine, workspace):
    src = MemorySource([dep("intel-llvm", "sushiruntime")])
    _p, ctx = build_pipeline(only="detect", cfg=fake_cfg, source=src, managers=[],
                             selection=ToolchainSelection(frozenset({"intel-llvm"})))
    assert not ctx.gpu


@pytest.mark.medium
@pytest.mark.parametrize("step", ["verify", "all"])
def test_build_pipeline_knows_no_step_that_builds_a_module(fake_cfg, bare_machine, workspace, step):
    """The verify and all steps are gone from the names and refused by the factory."""
    assert step not in STEP_NAMES
    with pytest.raises(ValueError):
        build_pipeline(only=step, cfg=fake_cfg, source=MemorySource([dep("cmake")]), managers=[])


@pytest.mark.medium
@pytest.mark.parametrize("step", STEP_NAMES)
def test_every_named_step_builds_a_pipeline(fake_cfg, bare_machine, workspace, step):
    """Each name in STEP_NAMES yields a pipeline."""
    pipeline, _ctx = build_pipeline(only=step, cfg=fake_cfg,
                                    source=MemorySource([dep("cmake")]), managers=[])
    assert pipeline is not None
