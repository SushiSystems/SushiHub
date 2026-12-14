# core_pin.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""Moves the `sushicore` requirement of every module CLI of the workspace, and of this one.

`sushicore` is a Python package, so its pin is the lower-bound requirement in a `cli/pyproject.toml`,
not a `[sushisystems.<name>]` table. The rule is skills/module-install in SushiSkills, boundary 3.
"""

from __future__ import annotations

import re
from pathlib import Path

from .. import console
from ..config import workspace_root
from .module_fragments import present_modules

#: The library name `hub pin` takes for the Python package.
K_LIBRARY = "sushicore"

#: A release number, with or without the leading `v` of its tag.
K_VERSION = re.compile(r"v?(\d+\.\d+\.\d+)")

#: The `sushicore` requirement with any extras and operator: group 1 version, group 2 bound.
K_REQUIREMENT = re.compile(
    r'"sushicore(?:\[[^\]"]*\])?\s*(?:==|>=|<=|~=|>|<)\s*([0-9][^"\s,;]*)(?:\s*,\s*<\s*([0-9][^"\s,;]*))?"')

#: The extras of a `sushicore` requirement, such as `[release]`: group 1.
K_EXTRAS = re.compile(r'"sushicore(\[[^\]"]*\])')

#: Where a module keeps the requirements of its CLI.
K_PYPROJECT = Path("cli") / "pyproject.toml"

#: Where a repository names the lowest sushicore its tools need; it equals the requirement's bound.
K_SETTINGS = Path("tools") / "settings.py"

#: The `K_TOOLING_MINIMUM_VERSION` line: group 1 the name and `=`, group 2 the quote.
K_MINIMUM = re.compile(r"^(K_TOOLING_MINIMUM_VERSION\s*=\s*)(['\"])[^'\"]*\2", re.MULTILINE)


def moved_requirement(version: str, extras: str = "") -> str:
    """Return the quoted requirement a `sushicore` pin becomes at *version*: the lower bound only.

    An upper bound forces a release on every sushicore release, so no form keeps one.

    Args:
        version: The release the requirement names.
        extras: The extras the requirement keeps, such as `[release]`; none when empty.
    """
    return f'"sushicore{extras}>={version}"'


def moved_match(found: re.Match[str], version: str) -> str:
    """Return the requirement *found*, a match of :data:`K_REQUIREMENT`, becomes at *version*."""
    extras = K_EXTRAS.match(found.group(0))
    return moved_requirement(version, extras.group(1) if extras else "")


def rewrite_requirement(text: str, version: str) -> str:
    """Return a `pyproject.toml` text with its `sushicore` requirement moved to *version*.

    Raises:
        ValueError: When the text has no `sushicore` requirement.
    """
    if K_REQUIREMENT.search(text) is None:
        raise ValueError("no sushicore requirement")
    return K_REQUIREMENT.sub(lambda found: moved_match(found, version), text)


def move_minimum(checkout: Path, version: str) -> None:
    """Set `K_TOOLING_MINIMUM_VERSION` in *checkout*'s `tools/settings.py` to *version*, when it sets one."""
    settings = checkout / K_SETTINGS
    if not settings.is_file():
        return
    text = settings.read_bytes().decode("utf-8")
    moved = K_MINIMUM.sub(lambda found: f"{found.group(1)}{found.group(2)}{version}{found.group(2)}", text)
    if moved != text:
        settings.write_bytes(moved.encode("utf-8"))


def move_core_pin(root: Path, version: str, dry_run: bool) -> list[tuple[str, str]]:
    """Move the `sushicore` lower bound, and the tools minimum that names it, to *version* in the CLI of every module at *root* and the hub.

    Returns:
        Each project whose requirement changed and the requirement it moved from.
    """
    checkouts = {"sushihub": root, **present_modules(root)}
    moved: list[tuple[str, str]] = []
    for name, checkout in checkouts.items():
        pyproject = checkout / K_PYPROJECT
        if not pyproject.is_file():
            continue
        text = pyproject.read_bytes().decode("utf-8")
        found = K_REQUIREMENT.search(text)
        if found is None or found.group(0) == moved_match(found, version):
            continue
        if not dry_run:
            pyproject.write_bytes(rewrite_requirement(text, version).encode("utf-8"))
            move_minimum(checkout, version)
        moved.append((name, found.group(0).strip('"')))
    return moved


def pin(version: str, dry_run: bool) -> int:
    """Move `sushicore` to *version* in every module CLI of the workspace. Returns the exit code."""
    parsed = K_VERSION.fullmatch(version)
    if parsed is None:
        console.error(f"sushicore: '{version}' is not a release number such as 0.9.8 or v0.9.8.")
        return 1
    number = parsed.group(1)
    moved = move_core_pin(workspace_root(), number, dry_run)
    if not moved:
        console.info(f"sushicore: no CLI of the workspace requires another version than {number}.")
        return 0
    verb = "would move" if dry_run else "moved"
    for name, old in moved:
        console.info(f"{name}: {verb} {old} to sushicore>={number}.")
    if not dry_run:
        console.success(f"{len(moved)} CLI(s) now require sushicore>={number}; commit each module.")
    return 0
