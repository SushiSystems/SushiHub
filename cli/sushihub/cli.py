# cli.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""Declares the `hub` Typer application: one function per subcommand, and :func:`main`.

Commands parse arguments and delegate to ``sushihub.services``. Every command ends through
:func:`_finish`, which emits the one ``result`` event ``contract/README.md`` requires; a
command registered from sushicore returns instead, and :func:`_finish_returned` ends it.
What `hub` owns and what a module CLI owns is in cli/README.md, "Notes on the source".
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import List, Optional

import typer
from sushicore import entry
from sushicore.command_surface import register_devices_command, register_records_commands
from sushicore.docs_bundle import register_docs_commands
from sushicore.machine_device_chooser import machine_device_chooser
from sushicore.root_options import version_line, version_option
from sushicore.typer_help import help_group
from sushicore.workspace import has_marker, walk_up

from . import DISTRIBUTION, console
from .config import deps_dir, find_workspace_root, upgrade_workspace, workspace_root
from .describe import catalogue
from .errors import HubError
from .services.catalog import CATALOG, library_repo
from .services.ports import GitClient, Ports
from .services import bump as bump_svc
from .services.devices import HubDevices
from .services import fetched_sources as fetched_sources_svc
from .services import gui as gui_svc
from .services import migrate as migrate_svc
from .services import modules as modules_svc
from .services import pin_report
from .services import pins as pins_svc
from .services import setup as setup_svc
from .services import status_report

K_WORKSPACE = "Workspace"
K_MODULES = "Modules"
K_DEPENDENCIES = "Dependencies"
K_DESKTOP_APP = "Desktop app"
K_ACCOUNT = "Account"

K_PUBLISH_LIST = "docs/publish.toml"
K_NO_CHECKOUT = ("hub docs bundle builds the documentation of a SushiHub checkout "
                 "and must be run inside one.")

_help_group = help_group(console.current)
_device_chooser = machine_device_chooser("hub", console, setup="install")


def _finish_returned(_value: object, **_options: object) -> None:
    """Ends a command that returned without exiting: one ok ``result`` event, exit code 0."""
    _finish(0)


app = typer.Typer(
    name="hub",
    cls=_help_group,
    help="SushiHub CLI — one shared dependency tree and module manager for the stack.",
    rich_markup_mode="rich",
    result_callback=_finish_returned,
)


@app.callback(invoke_without_command=True)
def _root(
    ctx: typer.Context,
    json_output: bool = typer.Option(
        False, "--json", is_eager=True,
        help="One JSON event per line on stdout; nothing else there."),
    describe: bool = typer.Option(
        False, "--describe", is_eager=True,
        help="Print the command catalogue as JSON and exit."),
    show_version: Optional[bool] = version_option(lambda: [version_line(DISTRIBUTION)]),
) -> None:
    """Select the output mode before any command body runs."""
    console.set_machine(json_output)
    if describe:
        # The catalogue is UTF-8 whatever the console's code page, like every JSON event.
        text = json.dumps(catalogue(app), ensure_ascii=False)
        sys.stdout.buffer.write(text.encode("utf-8"))
        sys.stdout.buffer.write(b"\n")
        sys.stdout.buffer.flush()
        raise typer.Exit(0)
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())
        raise typer.Exit(0)
    _upgrade_if_old()


def _upgrade_if_old() -> None:
    """Convert a pre-2026-09-22 workspace before the subcommand body runs.

    Outside a workspace there is nothing to convert, and `hub init` must still
    run there, so an unresolved root is not an error.
    """
    root = find_workspace_root()
    if root is not None:
        upgrade_workspace(root)


def _finish(rc: int, payload: dict | None = None) -> None:
    """Emit the result event and exit with *rc*.

    Args:
        rc: The exit code; zero is the ``ok`` the result event reports.
        payload: What the command computed, an empty object when it computed nothing.

    Raises:
        typer.Exit: Always; this is how a command body returns.
    """
    console.result(rc == 0, payload or {})
    raise typer.Exit(rc)


# workspace
@app.command(
    "init",
    rich_help_panel=K_WORKSPACE,
    epilog="hub init  # Mark this directory as a workspace",
)
def init():
    """Turn the current directory into a SushiStack workspace.

    Writes the [cmd].sushistack[/cmd] marker, ensures [cmd].gitignore[/cmd]
    excludes the shared [cmd]dependencies/[/cmd] tree and module checkouts, and
    creates the dependency directory. Run this once, in the directory that will
    hold the modules.
    """
    _finish(modules_svc.init())


@app.command(
    "home",
    rich_help_panel=K_WORKSPACE,
    epilog="hub home",
)
def home():
    """Print the resolved workspace root and dependency directory."""
    root, deps = workspace_root(), deps_dir()
    console.info(str(root))
    console.info(f"dependencies: {deps}")
    _finish(0, {"workspace": str(root), "dependencies": str(deps)})


@app.command(
    "status",
    rich_help_panel=K_WORKSPACE,
    epilog="hub status\n"
           "hub status --check-updates  # Fetch each checkout first\n"
           "hub status --verify  # Prove each binary install against its manifest",
)
def status(
    json_output: bool = typer.Option(
        False, "--json", help="Print machine-readable JSON instead of a table."),
    check_updates: bool = typer.Option(
        False, "--check-updates",
        help="Fetch every checkout and ask Sushi Account for newer releases first."),
    verify: bool = typer.Option(
        False, "--verify",
        help="Prove each binary install is the release its publisher signed; exit 1 if not."),
):
    """Show which modules are cloned and whether dependencies are present."""
    if json_output:
        console.set_machine(True)
    report = status_report.build_status(check_updates, verify=verify)
    for warning in report.warnings:
        console.warn(warning)
    home = find_workspace_root()
    for copy in fetched_sources_svc.unused_copies(home) if home is not None else []:
        console.warn(f"{copy.name} {copy.version}: fetched to {copy.path}, pinned by no module; "
                     "`hub clean` removes it.")
    refused = status_report.refused_modules(report.payload)
    _finish(status_report.render(report.payload) or int(bool(refused)), report.payload)


def checkout_root(start: Path | None = None) -> Path:
    """Returns the SushiHub checkout that holds *start*, the current directory when None.

    The checkout is the nearest ancestor that holds ``docs/publish.toml``; a workspace is
    not one.

    Raises:
        HubError: No ancestor of *start* holds a publish list.
    """
    root = walk_up(start or Path.cwd(), has_marker(K_PUBLISH_LIST))
    if root is None:
        raise HubError(K_NO_CHECKOUT)
    return root


register_docs_commands(
    app,
    program="hub",
    panel=K_WORKSPACE,
    project_root=checkout_root,
    report=lambda line: console.success(line),
    group_cls=_help_group,
)
register_records_commands(
    app,
    program="hub",
    project_root=checkout_root,
    group_cls=_help_group,
)


# modules

# Both lists are built from the catalog; see cli/README.md, "Notes on the source".
_MODULE_NAMES = " | ".join(CATALOG.names())
_MODULE_ALIASES = "`, `".join(CATALOG.aliases())
@app.command(
    "add",
    rich_help_panel=K_MODULES,
    epilog="hub add sr  # Bring sushiruntime in\n"
           "hub add all --dry-run  # Show the plan only\n"
           "hub add se --binary  # Install sushiengine from its release",
)
def add(
    modules: List[str] = typer.Argument(
        ..., help=f"Modules to bring in: {_MODULE_NAMES} | all."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show, don't clone or install."),
    skip_install: bool = typer.Option(
        False, "--skip-install", help="Do not run the dependency install afterwards."),
    binary: bool = typer.Option(
        False, "--binary",
        help="Install sushiengine from its release even when its source is in reach."),
):
    """Bring one or more stack modules into the workspace, with what they need.

    A module is cloned. sushiengine alone has a second form: it is cloned when
    this machine's Git identity reaches its repository, and downloaded as a
    compiled release, with its licence file, when it does not or when
    [bold]--binary[/bold] is given.
    Each module that arrives by clone brings its own dependencies; they are
    provisioned once at the end unless [bold]--skip-install[/bold] is given.
    """
    _finish(modules_svc.add(modules, dry_run=dry_run, skip_install=skip_install,
                            binary=binary))


@app.command(
    "link",
    rich_help_panel=K_MODULES,
    epilog="hub link se ../sushiengine  # Register an existing checkout",
)
def link(
    module: str = typer.Argument(
        ..., help=f"Module name: {_MODULE_NAMES}."),
    path: str = typer.Argument(..., help="Path to an existing checkout of that module."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show, don't write the link."),
    skip_install: bool = typer.Option(
        False, "--skip-install", help="Do not run the dependency install afterwards."),
):
    """Register an existing checkout (outside the workspace) as a module.

    For developers whose working repos live elsewhere: `hub` then aggregates that
    checkout's dependencies and tracks it, with no second clone. The module's own
    CLI resolves the shared deps via SUSHISTACK_HOME. What the linked module
    declares is provisioned afterwards unless [bold]--skip-install[/bold] is given.
    """
    _finish(modules_svc.link(module, path, dry_run=dry_run, skip_install=skip_install))


@app.command(
    "install-cli",
    rich_help_panel=K_MODULES,
    epilog="hub install-cli sr",
)
def install_cli(
    modules: List[str] = typer.Argument(
        ..., help=f"Modules whose CLI to install: {_MODULE_NAMES} | all."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show, don't install."),
):
    """Install a module's developer CLI into an isolated pipx venv.

    The single install seam for the stack: no module ships its own bootstrap
    script. This installs the module's [cmd]cli/[/cmd] package; the shared
    [cmd]sushicore[/cmd] layer arrives from PyPI as that package's dependency.

    Always installed editable, against the checkout it was invoked from -- a
    non-editable install would freeze the CLI at whatever revision existed at
    install time, so `git pull`s on the checkout would silently stop reaching it.
    """
    from .services import cli_install as cli_install_svc
    _finish(cli_install_svc.install_cli(modules, dry_run=dry_run))


@app.command(
    "update",
    rich_help_panel=K_MODULES,
    epilog="hub update\n"
           "hub update sr --dry-run",
)
def update(
    modules: Optional[List[str]] = typer.Argument(
        None, help="Modules to update (omit for all present modules)."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show, don't pull."),
):
    """Bring the workspace and every present module up to date.

    A checkout, cloned or linked, is fast-forwarded with [cmd]git pull[/cmd]. A
    binary install asks Sushi Account for the latest release and downloads it when the
    version differs from the installed one.
    """
    _finish(modules_svc.update(modules, dry_run=dry_run))


# dependencies
@app.command(
    "install",
    rich_help_panel=K_DEPENDENCIES,
    epilog="hub install\n"
           "hub install --customize  # Pick toolchains interactively\n"
           "hub install --no-data    # Leave the data packages out\n"
           "hub install --dry-run",
)
def install(
    customize: bool = typer.Option(
        False, "--customize",
        help="Set what each device is used for, then pick the toolchains to install, instead "
             "of what the present modules declare."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show, don't change."),
    yes: bool = typer.Option(
        False, "--yes", "-y",
        help="Assume yes on the LLVM-download prompt, for unattended runs."),
    refresh_toolchains: bool = typer.Option(
        False, "--refresh-toolchains",
        help="Re-download the SYCL toolchain even if one is already installed."),
    no_data: bool = typer.Option(
        False, "--no-data",
        help="Skip the modules' data packages, the large reference files [bold]hub install[/bold] "
             "downloads from their publishers."),
):
    """Provision the shared dependencies into the workspace's dependencies/ tree.

    Installs what the present modules declare, then downloads each data package they
    declare into dependencies/data and copies it where the module reads it, after checking
    its size and SHA-256. The toolkits of the GPU makers follow [bold]hub devices[/bold]. Use
    [bold]--customize[/bold] to add or drop a toolchain and to set the devices.
    """
    selection = None
    if customize:
        from .services import customize as customize_svc
        from .setup.dependency_source import TOMLDependencySource
        from .config import load_config
        from .setup.factory import derived_selection
        if customize_svc.choose_devices(_device_chooser) != 0:
            _finish(1)
        defaults = derived_selection(TOMLDependencySource(), load_config())
        selection = customize_svc.choose_components(defaults)
        if selection is None:
            _finish(1)
    _finish(setup_svc.run("provision", dry_run=dry_run, selection=selection,
                          assume_yes=yes, refresh_toolchains=refresh_toolchains,
                          with_data=not no_data))


register_devices_command(app, HubDevices(_device_chooser, console), program="hub",
                         panel=K_DEPENDENCIES)


@app.command(
    "sync",
    rich_help_panel=K_MODULES,
    epilog="hub sync",
)
def sync(
    dry_run: bool = typer.Option(False, "--dry-run", help="Show, don't change."),
):
    """Bring the workspace up to date: update the modules, then install missing deps."""
    _finish(modules_svc.sync(dry_run=dry_run))


@app.command(
    "doctor",
    rich_help_panel=K_DEPENDENCIES,
    epilog="hub doctor",
)
def doctor():
    """Inventory tools, compilers, dependencies and data packages; report what is missing.

    A data package is listed with its owner as present, missing or corrupt, judged by the
    copy at the place its module reads it.
    """
    _finish(setup_svc.run("detect", dry_run=False))


@app.command(
    "remove",
    rich_help_panel=K_DEPENDENCIES,
    epilog="hub remove --all --dry-run  # Show what --all would remove",
)
def remove(
    all: bool = typer.Option(
        False, "--all",
        help="[error]Wipe everything[/error]: vcpkg ports, downloaded "
             "toolchains (intel/llvm + AdaptiveCpp + oneAPI, several GB), and the "
             "portable cmake/ninja — the whole dependencies/ tree."),
    gpu: bool = typer.Option(False, "--gpu", help="Include GPU-only deps in removal."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be removed."),
    yes: bool = typer.Option(
        False, "--yes", "-y", help="Skip the confirmation prompt for --all."),
):
    """Remove provisioned dependencies. Use [bold]--all[/bold] to reclaim the lot."""
    _finish(setup_svc.uninstall(gpu=gpu, dry_run=dry_run, everything=all, assume_yes=yes))


@app.command(
    "pin",
    rich_help_panel=K_MODULES,
    epilog="hub pin sushilog v0.2.0  # Move every module's pin to v0.2.0\n"
           "hub pin sushilog v0.2.0 --dry-run  # Show the modules it would move\n"
           "hub pin sushicore 0.9.8  # Require sushicore==0.9.8 in every module CLI",
)
def pin(
    library: str = typer.Argument(..., help="The Sushi library whose pin moves, such as sushilog."),
    version: str = typer.Argument(..., help="The release tag to pin, such as v0.2.0."),
    commit: Optional[str] = typer.Option(
        None, "--commit", help="The tag's full commit hash, when its repository is out of reach."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show, don't rewrite."),
):
    """Move one Sushi library's pin in every module of the workspace that pins it.

    [bold]sushicore[/bold] is the Python package of every CLI: its pin is the exact requirement in
    each module's cli/pyproject.toml.
    """
    _finish(pins_svc.pin(library, version, commit, dry_run))


@app.command(
    "pins",
    rich_help_panel=K_MODULES,
    epilog="hub pins\n"
           "hub pins --latest  # Add the latest release tag of each library\n"
           "hub pins --json",
)
def pins(
    json_output: bool = typer.Option(
        False, "--json", help="Print machine-readable JSON instead of a table."),
    latest: bool = typer.Option(
        False, "--latest", help="Ask each library's repository for its latest release tag."),
):
    """List each module's pinned version of every Sushi library and the libraries pinned twice.

    Exits 1 when a library is pinned at more than one version. [bold]sushicore[/bold] is read
    from each module's cli/pyproject.toml.
    """
    if json_output:
        console.set_machine(True)
    report = pin_report.collect(workspace_root())
    git = _git() if latest else None
    newest = ({name: git.latest_tag(library_repo(name))
               for name in report.dependencies()} if git is not None else {})
    _finish(_render_pins(report, newest, latest), _pins_payload(report, newest))


def _git() -> GitClient:
    """Returns the git client of this machine's ports."""
    return Ports.machine(console).git


def _render_pins(report: pin_report.PinReport, newest: dict[str, str | None], latest: bool) -> int:
    """Prints the pin table and a line per split; returns 1 when any library is split."""
    columns = ["Dependency", "Module", "Pinned", *(["Latest"] if latest else [])]
    console.table(columns, [
        [pin.dependency, pin.module, pin.version,
         *([newest[pin.dependency] or "—"] if latest else [])]
        for pin in report.pins], title="Pins")
    for split in report.splits:
        detail = "; ".join(f"{version} in {', '.join(modules)}"
                           for version, modules in split.modules_by_version.items())
        console.warn(f"{split.dependency} is pinned at "
                     f"{len(split.modules_by_version)} versions: {detail}.")
    return 1 if report.splits else 0


def _pins_payload(report: pin_report.PinReport, newest: dict[str, str | None]) -> dict:
    """Returns the pin report as the object `hub pins --json` prints."""
    return {
        "pins": [{"dependency": pin.dependency, "module": pin.module, "version": pin.version,
                  **({"latest": newest[pin.dependency]} if newest else {})}
                 for pin in report.pins],
        "splits": [{"dependency": split.dependency,
                    "versions": {version: list(modules)
                                 for version, modules in split.modules_by_version.items()}}
                   for split in report.splits],
    }


@app.command(
    "bump",
    rich_help_panel=K_MODULES,
    epilog="hub bump sushiruntime v0.6.0 --dry-run  # Show the modules it would move\n"
           "hub bump sushicore 0.14.0 --skip sushiai  # Leave sushiai as it is",
)
def bump(
    library: str = typer.Argument(..., help="The Sushi library to move, such as sushiruntime."),
    tag: str = typer.Argument(..., help="The release tag to move it to, such as v0.6.0."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show, don't rewrite or run."),
    skip: list[str] = typer.Option(
        [], "--skip", metavar="MODULE", help="Leave this module untouched; repeatable."),
    only: list[str] = typer.Option(
        [], "--only", metavar="MODULE", help="Move only this module; repeatable."),
):
    """Move one Sushi library to a tag in every module that takes it, lowest tier first.

    `python -m sushicore.tools check .` runs in each module after its move; nothing is committed.
    Exits 1 when a check fails.
    """
    try:
        results = bump_svc.bump(workspace_root(), library, tag, dry_run, git=_git(),
                                runner=bump_svc.ProcessRunner(), skip=frozenset(skip),
                                only=frozenset(only))
    except bump_svc.BumpError as error:
        console.error(str(error))
        _finish(1)
        return
    _finish(_render_bump(results))


def _render_bump(results: list[bump_svc.BumpResult]) -> int:
    """Prints one row per module of a bump; returns 1 when any module's check failed."""
    if not results:
        console.info("No module of the workspace takes that library.")
        return 0
    console.table(["Module", "From", "To", "Check", "Detail"], [
        [result.module, result.old_pin, result.new_pin,
         {None: "not run", True: "passed", False: "FAILED"}[result.check_passed], result.detail]
        for result in results], title="Bump")
    return 1 if any(result.check_passed is False for result in results) else 0


@app.command(
    "clean",
    rich_help_panel=K_DEPENDENCIES,
    epilog="hub clean --dry-run  # Show the copies it would remove",
)
def clean(
    dry_run: bool = typer.Option(False, "--dry-run", help="Show, don't remove."),
):
    """Remove the library copies a module's setup fetched that no module pins any more."""
    _finish(fetched_sources_svc.clean(workspace_root(), dry_run))


@app.command(
    "migrate",
    rich_help_panel=K_DEPENDENCIES,
    epilog="hub migrate --dry-run  # Show the plan only\n"
           "hub migrate --to D:/deps  # Move the tree there\n"
           "hub migrate --rollback  # Undo the move\n"
           "hub migrate --finalize  # Delete the old copy",
)
def migrate(
    to: Optional[Path] = typer.Option(
        None, "--to", metavar="PATH",
        help="Directory the tree moves to; ~/.sushisystems when omitted. Give the same "
             "path to --rollback after a run that stopped part-way."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show the plan, don't move."),
    rollback: bool = typer.Option(
        False, "--rollback", help="Undo a migration that was not finalized."),
    finalize: bool = typer.Option(
        False, "--finalize",
        help="Delete the copy the migration left beside the old path."),
    drop_link: bool = typer.Option(
        False, "--drop-link",
        help="With --finalize, also remove the link at the old path."),
    yes: bool = typer.Option(
        False, "--yes", "-y", help="Skip the confirmation prompt before the move."),
):
    """Move the shared dependency tree out of the workspace, leaving a link behind.

    Each component is renamed into the new directory when it is on the same drive,
    and copied and verified when it is not. [cmd]dependencies/[/cmd] then becomes a
    link to the new directory, so every path under it still resolves, and what was
    left of the old folder is kept as [cmd]dependencies.pre-migrate[/cmd] until
    [bold]--finalize[/bold]. Close the programs that use the tree first.
    """
    if rollback and finalize:
        raise typer.BadParameter("--rollback and --finalize cannot be given together.")
    if drop_link and not finalize:
        raise typer.BadParameter("--drop-link needs --finalize.")
    if rollback:
        _finish(migrate_svc.rollback(to))
    if finalize:
        _finish(migrate_svc.finalize(to, drop_link=drop_link))
    _finish(migrate_svc.run(to, dry_run=dry_run, assume_yes=yes))


# the desktop application
gui_app = typer.Typer(
    name="gui",
    cls=_help_group,
    help="Build, test and run the desktop application under gui.",
    rich_markup_mode="rich",
)
app.add_typer(gui_app, name="gui", rich_help_panel=K_DESKTOP_APP)


@gui_app.command(
    "build",
    epilog="hub gui build --type release\n"
           "hub gui build --clean",
)
def gui_build(
    build_type: gui_svc.BuildType = typer.Option(
        gui_svc.BuildType.debug, "--type", help="The configuration to build."),
    clean: bool = typer.Option(
        False, "--clean", help="Remove the build tree before configuring."),
    define: Optional[List[str]] = typer.Option(
        None, "-D", metavar="VAR=VALUE", help="Extra cmake cache entry; repeatable."),
):
    """Configure and compile the desktop application.

    Builds into [cmd]gui/build/hub[/cmd] under the Visual Studio
    environment on Windows, against the vcpkg tree `hub install` provisions.
    """
    _finish(gui_svc.build(build_type, clean=clean, defines=define))


@gui_app.command(
    "test",
    epilog="hub gui test --filter <pattern>\n"
           "hub gui test --repeat 5\n"
           "hub gui test --jobs 3",
)
def gui_test(
    filter: Optional[str] = typer.Option(
        None, "--filter", help="Run only the tests whose name matches this pattern."),
    repeat: int = typer.Option(
        0, "--repeat", help="Re-run each test until it fails or this many runs pass."),
    jobs: Optional[int] = typer.Option(
        None, "--jobs", "-j", min=1,
        help="Tests run at once. When omitted ctest decides, and "
             "CTEST_PARALLEL_LEVEL is honoured."),
):
    """Run the desktop application's tests through CTest."""
    _finish(gui_svc.test(filter=filter, repeat=repeat, jobs=jobs))


@gui_app.command(
    "run",
    context_settings={"allow_extra_args": True, "ignore_unknown_options": True},
    epilog="hub gui run",
)
def gui_run(
    ctx: typer.Context,
    target: Optional[str] = typer.Argument(
        None, help="Executable to launch; the application itself when omitted."),
):
    """Launch a program the desktop application's build tree holds.

    Arguments after [cmd]--[/cmd] go to that program.
    """
    _finish(gui_svc.run(target, ctx.args))


@gui_app.command(
    "clean",
    epilog="hub gui clean",
)
def gui_clean():
    """Remove the desktop application's build tree."""
    _finish(gui_svc.clean())


@app.command(
    "login",
    rich_help_panel=K_ACCOUNT,
    epilog="hub login",
)
def login():
    """Sign in to Sushi Account and keep the session in the credential store.

    Prints a code, opens Sushi Account's device page in the browser, and waits there
    until you approve it.
    """
    from .services import session as session_svc
    _finish(*session_svc.login())


@app.command(
    "logout",
    rich_help_panel=K_ACCOUNT,
    epilog="hub logout",
)
def logout():
    """Forget the stored Sushi Account session on this machine."""
    from .services import session as session_svc
    _finish(*session_svc.logout())


@app.command(
    "whoami",
    rich_help_panel=K_ACCOUNT,
    epilog="hub whoami",
)
def whoami():
    """Print the Sushi Account this machine is signed in as."""
    from .services import session as session_svc
    _finish(*session_svc.whoami())


@app.command(
    "license",
    rich_help_panel=K_ACCOUNT,
    epilog="hub license",
)
def license():
    """Print the licences the signed-in Sushi Account holds."""
    from .services import session as session_svc
    _finish(*session_svc.license())


def main() -> None:
    """Runs `hub` and exits; a sushicore failure becomes one line and exit code 1."""
    entry.run(app, console.report_failure)


if __name__ == "__main__":
    main()
