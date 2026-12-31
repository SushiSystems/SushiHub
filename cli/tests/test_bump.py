# test_bump.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""How `hub bump` moves a library in every module that takes it, lowest tier first."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from sushihub import cli, console
from sushihub.services import bump
from sushihub.services.catalog import CATALOG
from sushihub.services.memory.git import InMemoryGit

from .support.workspace_files import workspace_at

K_OLD = "0123456789abcdef0123456789abcdef01234567"
K_NEW = "89abcdef0123456789abcdef0123456789abcdef"
K_LOG_REPO = CATALOG["sushilog"].repo


class FakeRunner:
    """Records every command and answers with scripted exit codes."""

    def __init__(self, failing: str = "") -> None:
        self.calls: list[tuple[list[str], Path]] = []
        self._failing = failing

    def run(self, args: list[str], cwd: Path) -> tuple[int, str]:
        """Record the call; fail the check of the module named *failing*."""
        self.calls.append((args, cwd))
        if cwd.name == self._failing and args[1:] == ["-m", "sushicore.tools", "check", "."]:
            return 1, "ok line\nFAIL: changelog entry missing\n"
        return 0, ""


def _module(root: Path, name: str, depends_on: list[str], check: bool = True) -> Path:
    """Write a cloned module pinning sushilog at the old commit."""
    checkout = root / name
    (checkout / ".git").mkdir(parents=True)
    (checkout / "cli").mkdir()
    deps = ", ".join(f'"{d}"' for d in ["sushilog", *depends_on])
    (checkout / "cli" / "sushistack.deps.toml").write_text(
        f'[module]\ndepends_on = [{deps}]\n\n'
        f'[sushisystems.sushilog]\nversion = "v0.1.0"\ncommit = "{K_OLD}"\n', encoding="utf-8")
    if check:
        (checkout / "tools").mkdir()
        (checkout / "tools" / "settings.py").write_text("", encoding="utf-8")
    return checkout


@pytest.fixture
def three_tiers(tmp_path, monkeypatch):
    """ai builds on blas, blas on runtime; all three pin sushilog v0.1.0."""
    root = workspace_at(tmp_path, monkeypatch)
    _module(root, "sushiai", ["sushiblas"])
    _module(root, "sushiblas", ["sushiruntime"])
    _module(root, "sushiruntime", [])
    return root


def _git() -> InMemoryGit:
    """Return a git that knows sushilog v0.2.0."""
    return InMemoryGit().tag(K_LOG_REPO, "v0.2.0", K_NEW)


@pytest.mark.medium
def test_bump_moves_pins_lowest_tier_first(three_tiers):
    """runtime moves before blas, blas before ai, and every fragment carries the new pin."""
    runner = FakeRunner()
    results = bump.bump(three_tiers, "sushilog", "v0.2.0", False, _git(), runner)
    assert [r.module for r in results] == ["sushiruntime", "sushiblas", "sushiai"]
    assert [cwd.name for _, cwd in runner.calls] == ["sushiruntime", "sushiblas", "sushiai"]
    for name in ("sushiruntime", "sushiblas", "sushiai"):
        text = (three_tiers / name / "cli" / "sushistack.deps.toml").read_text(encoding="utf-8")
        assert f'version = "v0.2.0"\ncommit = "{K_NEW}"' in text
    assert all(r.check_passed and r.old_pin == "v0.1.0" for r in results)


@pytest.mark.medium
def test_bump_dry_run_writes_and_runs_nothing(three_tiers):
    """A dry run returns the plan and leaves every file and process alone."""
    before = {p: p.read_bytes() for p in three_tiers.rglob("*.toml")}
    runner = FakeRunner()
    results = bump.bump(three_tiers, "sushilog", "v0.2.0", True, _git(), runner)
    assert [r.module for r in results] == ["sushiruntime", "sushiblas", "sushiai"]
    assert runner.calls == []
    assert {p: p.read_bytes() for p in three_tiers.rglob("*.toml")} == before


@pytest.mark.medium
def test_bump_reports_a_failing_check(three_tiers):
    """A red check is a result with its first failing line, not an exception."""
    results = bump.bump(three_tiers, "sushilog", "v0.2.0", False, _git(), FakeRunner("sushiblas"))
    failed = [r for r in results if r.check_passed is False]
    assert [(r.module, r.detail) for r in failed] == [
        ("sushiblas", "FAIL: changelog entry missing")]


@pytest.mark.medium
def test_bump_says_which_module_nothing_checked(tmp_path, monkeypatch):
    """A module without the settings of the checkers is moved and not called passed."""
    root = workspace_at(tmp_path, monkeypatch)
    _module(root, "sushiruntime", [], check=False)
    runner = FakeRunner()
    (result,) = bump.bump(root, "sushilog", "v0.2.0", False, _git(), runner)
    assert result.check_passed is None
    assert "nothing checked it" in result.detail
    assert runner.calls == []


@pytest.mark.medium
def test_bump_rejects_an_unknown_tag(three_tiers):
    """A tag the library does not have stops the bump before any file changes."""
    with pytest.raises(bump.BumpError):
        bump.bump(three_tiers, "sushilog", "v9.9.9", False, _git(), FakeRunner())


@pytest.mark.medium
def test_core_bump_pins_every_repository_without_a_sync(tmp_path, monkeypatch):
    """sushicore moves each CLI requirement to a lower bound, the tools minimum with it, and syncs nothing."""
    root = workspace_at(tmp_path, monkeypatch)
    (root / "cli").mkdir()
    (root / "cli" / "pyproject.toml").write_text(
        'dependencies = ["sushicore==0.9.0"]\n', encoding="utf-8")
    runtime = _module(root, "sushiruntime", [], check=False)
    (runtime / "cli" / "pyproject.toml").write_text(
        'dependencies = ["sushicore==0.9.0"]\n', encoding="utf-8")
    (runtime / "tools").mkdir()
    (runtime / "tools" / "settings.py").write_text("K_TOOLING_MINIMUM_VERSION = '0.9.0'\n",
                                                   encoding="utf-8")
    blas = _module(root, "sushiblas", ["sushiruntime"], check=False)
    (blas / "tools").mkdir()
    (blas / "tools" / "settings.py").write_text('K_TOOLING_PACKAGE = "sushicore"\n',
                                                encoding="utf-8")
    runner = FakeRunner()
    results = bump.bump(root, "sushicore", "v0.9.8", False, InMemoryGit(), runner)
    assert {r.module for r in results} == {"sushihub", "sushiruntime", "sushiblas"}
    assert not any("shared_tools" in " ".join(args) for args, _ in runner.calls)
    assert '"sushicore>=0.9.8"' in (runtime / "cli" / "pyproject.toml").read_text(encoding="utf-8")
    assert "K_TOOLING_MINIMUM_VERSION = '0.9.8'" in (
        runtime / "tools" / "settings.py").read_text(encoding="utf-8")


@pytest.mark.medium
def test_hub_bump_dry_run_lists_every_module_and_writes_nothing(three_tiers, monkeypatch, capsys):
    """`hub bump sushilog v0.2.0 --dry-run` exits 0, names each module and leaves each fragment."""
    monkeypatch.setattr(cli, "_git", _git)
    monkeypatch.setattr(sys, "argv", ["hub", "bump", "sushilog", "v0.2.0", "--dry-run"])
    with pytest.raises(SystemExit) as caught:
        cli.main()
    out = capsys.readouterr().out
    console.set_machine(False)
    assert caught.value.code == 0
    assert all(name in out for name in ("sushiruntime", "sushiblas", "sushiai"))
    text = (three_tiers / "sushiai" / "cli" / "sushistack.deps.toml").read_text(encoding="utf-8")
    assert f'commit = "{K_OLD}"' in text

@pytest.mark.medium
def test_bump_skip_and_only_leave_other_modules_untouched(three_tiers):
    """--skip leaves a module's pin and checks alone; --only moves just the modules named."""
    runner = FakeRunner()
    results = bump.bump(three_tiers, "sushilog", "v0.2.0", False, _git(), runner,
                        skip=frozenset({"sushiblas"}))
    rows = {r.module: r.detail for r in results}
    assert rows["sushiblas"] == "skipped"
    blas = (three_tiers / "sushiblas" / "cli" / "sushistack.deps.toml").read_text(encoding="utf-8")
    assert f'commit = "{K_OLD}"' in blas
    assert all(cwd.name != "sushiblas" for _, cwd in runner.calls)
    results = bump.bump(three_tiers, "sushilog", "v0.2.0", True, _git(), FakeRunner(),
                        only=frozenset({"sushiai"}))
    assert {r.module: r.detail for r in results} == {
        "sushiruntime": "skipped", "sushiblas": "skipped", "sushiai": "planned"}


@pytest.mark.medium
def test_core_bump_finds_tools_only_repositories_beside_the_modules(tmp_path, monkeypatch):
    """A repository that is no module but takes its tools from sushicore is a tools-only row."""
    root = workspace_at(tmp_path, monkeypatch)
    _module(root, "sushiruntime", [], check=False)
    skills = root.parent / "sushiskills" / "tools"
    skills.mkdir(parents=True)
    (skills / "settings.py").write_text('K_TOOLING_PACKAGE = "sushicore"\n', encoding="utf-8")
    other = root.parent / "unrelated" / "tools"
    other.mkdir(parents=True)
    (other / "settings.py").write_text('K_TOOLING_PACKAGE = "other"\n', encoding="utf-8")
    results = bump.bump(root, "sushicore", "v0.9.8", True, InMemoryGit(), FakeRunner())
    rows = {r.module: (r.old_pin, r.new_pin) for r in results}
    assert rows["sushiskills"] == ("tools only", "tools 0.9.8")
    assert "unrelated" not in rows


@pytest.mark.medium
def test_core_bump_prints_the_lower_bound_it_writes(tmp_path, monkeypatch):
    """A range requirement shows the lower bound it becomes, with no upper bound."""
    root = workspace_at(tmp_path, monkeypatch)
    (root / "cli").mkdir()
    (root / "cli" / "pyproject.toml").write_text(
        'dependencies = ["sushicore>=0.9.0,<0.10"]\n', encoding="utf-8")
    results = bump.bump(root, "sushicore", "v0.9.8", True, InMemoryGit(), FakeRunner())
    assert {r.module: r.new_pin for r in results}["sushihub"] == "sushicore>=0.9.8"
