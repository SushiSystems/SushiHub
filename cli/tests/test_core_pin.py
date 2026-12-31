# test_core_pin.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""How `hub pin sushicore` sets the lower-bound requirement in every module CLI of the workspace."""

from __future__ import annotations

import pytest

from sushihub.services import core_pin, pins

K_TEXT = ('[project]\nname = "x"\ndependencies = [\n    "typer>=0.12",\n    "sushicore{operator}",\n]\n')


def _project(path, requirement, crlf=False):
    """Write a CLI `pyproject.toml` that requires sushicore as *requirement*."""
    path.parent.mkdir(parents=True)
    text = K_TEXT.format(operator=requirement)
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    return path


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """A real workspace: two cloned modules and the hub itself, each requiring sushicore in another form."""
    monkeypatch.setenv("SUSHISTACK_HOME", str(tmp_path))
    checkouts = {"sushilog": tmp_path / "sushilog", "sushiai": tmp_path / "sushiai"}
    _project(checkouts["sushilog"] / "cli" / "pyproject.toml", "==0.9.7")
    _project(checkouts["sushiai"] / "cli" / "pyproject.toml", ">=0.9.5", crlf=True)
    _project(tmp_path / "cli" / "pyproject.toml", ">=0.9.5")
    for checkout in checkouts.values():
        (checkout / ".git").mkdir()
    return checkouts


@pytest.mark.small
@pytest.mark.parametrize("operator", [">=0.9.5", "==0.9.7", "~=0.9", ">=0.10.4,<0.11"])
def test_rewrite_sets_the_lower_bound_whatever_the_form_was(operator):
    """Every form, an upper bound included, becomes `>=<version>`; the other requirements stay."""
    text = K_TEXT.format(operator=operator)
    assert core_pin.rewrite_requirement(text, "0.9.8") == K_TEXT.format(operator=">=0.9.8")


@pytest.mark.small
def test_rewrite_keeps_the_extras_of_the_requirement():
    """`sushicore[release]>=0.24.0` becomes `sushicore[release]>=0.25.0`."""
    text = K_TEXT.replace("sushicore{operator}", "sushicore[release]{operator}").format(operator=">=0.24.0")
    assert '"sushicore[release]>=0.25.0"' in core_pin.rewrite_requirement(text, "0.25.0")


@pytest.mark.small
def test_a_range_requirement_is_read_with_its_lower_bound():
    """`>=0.10.4,<0.11` is found and reads 0.10.4."""
    text = K_TEXT.format(operator=">=0.10.4,<0.11")
    assert core_pin.K_REQUIREMENT.search(text).group(1) == "0.10.4"


@pytest.mark.medium
def test_move_named_versions_sets_the_settings_value_and_keeps_the_rest(tmp_path):
    """K_TOOLING_MINIMUM_VERSION follows the bound; a repository without it is left alone."""
    (tmp_path / "tools").mkdir()
    settings = tmp_path / "tools" / "settings.py"
    settings.write_text("K_A = 1\nK_TOOLING_MINIMUM_VERSION = '0.10.2'\nK_B = 2\n", encoding="utf-8")
    core_pin.move_named_versions(tmp_path, "0.19.2")
    assert settings.read_text(encoding="utf-8") == (
        "K_A = 1\nK_TOOLING_MINIMUM_VERSION = '0.19.2'\nK_B = 2\n")
    core_pin.move_named_versions(tmp_path / "elsewhere", "0.19.2")


@pytest.mark.medium
def test_move_named_versions_sets_the_release_ci_installs(tmp_path):
    """The constraint of CI follows the bound, and the other lines of its file stay."""
    constraints = tmp_path / ".github" / "constraints.txt"
    constraints.parent.mkdir()
    constraints.write_bytes(b"# sushicore==0.1.0 is old\r\nsushicore==0.10.2\r\npytest==8.0.0\r\n")
    core_pin.move_named_versions(tmp_path, "0.19.2")
    assert constraints.read_bytes() == (
        b"# sushicore==0.1.0 is old\r\nsushicore==0.19.2\r\npytest==8.0.0\r\n")


@pytest.mark.small
def test_rewrite_refuses_a_file_without_the_requirement():
    """A pyproject that does not require sushicore is an error, not a silent no-op."""
    with pytest.raises(ValueError):
        core_pin.rewrite_requirement('[project]\ndependencies = ["typer"]\n', "0.9.8")


@pytest.mark.medium
def test_pin_rewrites_every_module_and_the_hub_itself(workspace, tmp_path):
    """Both modules and the hub move to the lower bound, and CRLF stays CRLF."""
    assert pins.pin("sushicore", "v0.9.8", None, dry_run=False) == 0
    for pyproject in (workspace["sushilog"] / "cli" / "pyproject.toml",
                      workspace["sushiai"] / "cli" / "pyproject.toml",
                      tmp_path / "cli" / "pyproject.toml"):
        assert b'"sushicore>=0.9.8"' in pyproject.read_bytes()
    assert b"\r\n" in (workspace["sushiai"] / "cli" / "pyproject.toml").read_bytes()
    assert b"\r\n" not in (workspace["sushilog"] / "cli" / "pyproject.toml").read_bytes()


@pytest.mark.medium
def test_a_dry_run_writes_nothing(workspace, tmp_path):
    """--dry-run reports the moves and leaves every file as it was."""
    assert len(core_pin.move_core_pin(tmp_path, "0.9.8", dry_run=True)) == 3
    assert b'"sushicore==0.9.7"' in (workspace["sushilog"] / "cli" / "pyproject.toml").read_bytes()


@pytest.mark.medium
def test_a_project_already_on_the_version_is_not_reported(workspace, tmp_path):
    """Only the projects that change are listed, and the second run changes none."""
    core_pin.move_core_pin(tmp_path, "0.9.8", dry_run=False)
    assert core_pin.move_core_pin(tmp_path, "0.9.8", dry_run=False) == []


@pytest.mark.small
@pytest.mark.parametrize("version", ["latest", "0.9", "v1.2.3.4", "0.9.8rc1"])
def test_a_version_that_is_not_a_release_number_is_refused(version):
    """The version is three numbers, with or without the leading v."""
    assert pins.pin("sushicore", version, None, dry_run=False) == 1
