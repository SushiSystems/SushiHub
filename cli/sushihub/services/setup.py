# setup.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""`hub install` service: thin wrapper that runs the installer pipeline.

The CLI command parses flags, this builds the pipeline via the composition root,
runs it, and maps success to an exit code. All the real logic lives in the
``sushihub.setup`` package.
"""

from __future__ import annotations

from collections.abc import Callable

from sushicore.devices import DeviceSelection

from .. import console
from ..setup import build_pipeline, build_uninstall_pipeline
from sushicore.provision.install_context import InstallContext
from sushicore.provision.machine_devices import machine_selection
from sushicore.provision.registered_toolkits import RegisteredToolkits
from sushicore.provision.selection import enabled_keys
from sushicore.provision.toolchain_selection import ToolchainSelection
from sushicore.provision.toolchains.adaptivecpp import ADAPTIVECPP, LLVM_WINDOWS_VERSION


def _missing_toolkits(ctx: InstallContext) -> list[str]:
    """Return the name of each toolkit the GPUs of the run need and this machine lacks."""
    toolkits = RegisteredToolkits(ctx.cfg, dependency_home=ctx.home)
    needed = (toolkits.toolkit_of(maker, ctx.devices.architectures(maker))
              for maker in ctx.devices.makers())
    return [toolkit.name for toolkit in needed if toolkit is not None and toolkit.folder is None]


def _machine_devices(platform: str, warn: Callable[[str], None]) -> DeviceSelection:
    """Return the devices of this machine with the levels a person or the automatic rule gave."""
    return machine_selection(platform, warn).read()


def run(step: str = "provision", dry_run: bool = False,
        selection: ToolchainSelection | None = None, assume_yes: bool = False,
        refresh_toolchains: bool = False, with_data: bool = True, *,
        read_devices: Callable[[str, Callable[[str], None]], DeviceSelection] = _machine_devices,
        ) -> int:
    """Run one step, or all of them as ``provision``, and return a process exit code.

    What the present modules declare is provisioned; ``selection`` (from
    --customize) is installed in its place. The GPU toolkits follow the levels
    ``hub devices`` lists, which ``read_devices`` returns for a platform.
    ``assume_yes`` pre-answers the LLVM-download consent prompt so unattended runs
    (CI, scripted installs) don't need a TTY to proceed. ``with_data`` is false for ``--no-data``, which skips the
    modules' data packages.
    """
    detect_only = step == "detect"
    console.header("SushiHub Doctor" if detect_only else "SushiHub Install")
    if dry_run:
        console.info("Dry-run: showing actions without changing the system.")

    try:
        pipeline, ctx = build_pipeline(only=step, selection=selection, dry_run=dry_run,
                                      refresh_toolchains=refresh_toolchains, data=with_data)
    except (ValueError, FileNotFoundError) as exc:
        console.error(str(exc))
        return 1

    if ctx.selection.gpu:
        ctx.devices = read_devices(ctx.cfg.platform, console.warn)
    if not detect_only:
        names = [*enabled_keys(ctx.selection), *_missing_toolkits(ctx)]
        console.info(f"Installing: {', '.join(names) or 'base tools only'}.")

    # Consent for the Windows LLVM download precedes the progress spinner; see cli/README.md.
    if (not dry_run and step in ("install", "provision")
            and ctx.selection.includes(ADAPTIVECPP.key) and ctx.cfg.is_windows):
        from sushicore.provision.llvm_plans.windows import find_windows_llvm
        if find_windows_llvm() is None:
            if assume_yes:
                console.info("--yes: proceeding with the LLVM download without prompting.")
                ctx.assume_acpp_llvm = True
            else:
                console.warn(f"AdaptiveCpp needs LLVM {LLVM_WINDOWS_VERSION} "
                             "(a ~2-3 GB download) to build on Windows.")
                answer = console.prompt("Install it now into the deps folder? (y/N)", "n")
                ctx.assume_acpp_llvm = answer.strip().lower() in ("y", "yes")
            if not ctx.assume_acpp_llvm:
                console.info("Skipping the LLVM download. Re-run `hub install` to retry, "
                             "or `hub install --customize` and deselect AdaptiveCpp.")

    # sudo is primed here, on Linux, while its prompt still owns the terminal; see cli/README.md.
    if not dry_run and not detect_only and not ctx.cfg.is_windows:
        from ..setup.sudo_prompt import prime_sudo
        prime_sudo()

    ok = pipeline.run(ctx, show_progress=not detect_only)
    if ok:
        console.success("Inventory complete." if detect_only else "Install completed.")
        if step in ("provision", "configure"):
            console.info("Next: `hub add sushiruntime` then build it with `sr build`, "
                         "or `hub status` to see what is installed.")
        return 0
    console.error("Inventory failed." if detect_only else "Install did not complete. See messages above.")
    return 1


def uninstall(
    gpu: bool = False,
    dry_run: bool = False,
    everything: bool = False,
    assume_yes: bool = False,
) -> int:
    """Remove packages and config files placed by `hub install`. Return exit code."""
    console.header("SushiHub Remove")
    if dry_run:
        console.info("Dry-run: showing actions without changing the system.")
    if everything:
        console.warn(
            "--all wipes the whole shared dependencies/ tree (toolchains, vcpkg, "
            "portable cmake/ninja). Your system git/cmake are NOT touched."
        )
        if not dry_run and not assume_yes:
            if console.prompt("Are you sure? (y/N)", "n").strip().lower() not in ("y", "yes"):
                console.info("Aborted.")
                return 1

    try:
        pipeline, ctx = build_uninstall_pipeline(
            gpu=gpu, dry_run=dry_run, everything=everything,
        )
    except (ValueError, FileNotFoundError) as exc:
        console.error(str(exc))
        return 1

    ok = pipeline.run(ctx)
    if ok:
        console.success("Uninstall completed.")
        return 0
    console.error("Uninstall did not complete cleanly. See messages above.")
    return 1
