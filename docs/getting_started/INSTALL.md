# Install

**Describes:** `install.sh`, `install.ps1`, `cli/install.py`

## One command

On a fresh machine the installer puts Python and Git in place if they are missing, installs `hub`
from PyPI with pipx, and runs `hub init` and `hub install` in the directory you choose. Nothing is
cloned: a workspace is any directory `hub init` has marked. `sushicore`, the engine under `hub`,
arrives as an ordinary dependency of the same install.

`SUSHISTACK_DIR` names the directory and skips the prompt.

```bash
curl -fsSL https://sushisystems.io/install.sh | bash      # Linux / WSL
```

```powershell
irm https://sushisystems.io/install.ps1 | iex             # Windows (PowerShell)
```

On Windows use `irm` (Invoke-RestMethod), not `curl`. In PowerShell `curl` is an alias for
`Invoke-WebRequest` and does not pipe a script the same way.

Both scripts accept a module list to clone at the end: `install.sh --add "sushiruntime sushiblas"`,
`install.ps1 -Add "sushiruntime sushiblas"`.

## Step by step

The same result, one command at a time:

```bash
pipx install sushihub                 # or: python -m pip install --user pipx, first

mkdir ~/sushistack && cd ~/sushistack
hub init                              # write the .sushistack directory and .gitignore entries
hub install                           # download what the present modules declare
hub add all                           # clone every module with its toolchains, or name them

cd sushiruntime && sr build
```

`hub add` installs each cloned module's own CLI and then provisions the dependencies the new
modules declare. `hub install-cli <module…>` reinstalls a CLI on demand, for instance after
`hub link` pointed a module at a different checkout.

## There is no desktop application in this install

`hub gui build` and `hub gui run` build `gui`, which lives in the SushiHub repository.
An install made the way above never clones it, so those commands have nothing to build. Clone the
repository yourself if you want the application:

```bash
git clone https://github.com/SushiSystems/SushiHub.git
```

Working on `hub` itself is the same clone, plus `python cli/install.py`, which points the
`hub` command at your checkout instead of the published package.

## Upgrading an install made before 2026-09-22

`sushicore` used to be injected as an editable install pointing at `sushicore/` inside this
checkout. That directory is gone, so **every** pipx environment that carried the injection now
fails at startup with Python's `No module named 'sushicore'`. That was `hub` and every
module CLI, not just `hub`: `sr`, `se`, `sa`, `sb`, `sd` and `st` each held their own copy of the
dead link.

Repair `hub` first, because the second command is `hub`:

```bash
python cli/install.py
hub install-cli sushiruntime sushiengine sushiai sushiblas sushitrack
```

Both resolve `sushicore` from PyPI this time. `sushidsp` left the stack the same day and is back
in the catalog (see below); reinstall its CLI from its checkout:
`pipx install --force --editable sushidsp/cli`.

To check one environment rather than trust it, look for a dead editable marker:

```bash
ls ~/pipx/venvs/sushiengine-cli/Lib/site-packages/__editable__.sushicore*
```

A hit means that environment still points at the deleted directory; no such file, and a
`sushicore/` directory beside it, means the published package is in place.

### sushidsp and sushitrack left the stack on 2026-09-22; sushitrack came back on 2026-10-21, sushidsp on 2026-10-28

They share no dependency with `sushiruntime`, `sushiblas`, `sushiai` and `sushiengine`, and are
their own products with their own CLIs, `sd` and `st`.

`sushitrack` is back in the catalog since 2026-10-21 and `sushidsp` since 2026-10-28, so
`hub add sushitrack` and `hub add sushidsp` clone them, and `hub install-cli` installs `st` and
`sd`. Joining is optional: `pipx install cli/` from either checkout still gives a standalone CLI,
and `hub link <module> <path>` attaches an existing checkout to a workspace later.

The rest of this section describes the two while they were outside the catalog. Neither was
cut off. A checkout carrying `sushi-module.toml` is recognised without a
catalog entry, so `hub link` worked, `hub status` listed it, and `hub install`
provisioned what its dependency fragment declares. Each also provisions itself without `hub`:
`sd setup` and `st setup` install what the module's fragment declares into `~/.sushisystems`,
and `sd doctor` and `st doctor` report what is still missing. `--dry-run` shows the run first.
`sushitrack`'s Python environment is still made by hand, with
`conda env create -f environment.yml`, as its own README says.

Install `sushidsp`'s CLI from its checkout: `pipx install --force --editable sushidsp/cli`.

### The workspace moved its data on 2026-09-22

`.sushistack` used to be an empty marker file, with the workspace's data in the checkout at
`cli/config.local.toml` and `cli/modules.local.toml`. It is a directory now, and
both tables live in `.sushistack/workspace.toml`.

Nothing is asked of you: the first `hub` command run in an old workspace converts it and says so.
The two old files are left where they are, so deleting `.sushistack/` puts you back.

The tool's own defaults and its dependency manifests moved the other way, out of the checkout and
into the `hub` package. A workspace no longer has to be a clone of this repository: `hub init` in
an empty folder is enough.

## What `hub install` downloads

What the modules in the workspace need to build. In an empty workspace that is the base
fragment alone: cmake, ninja, gtest, opencl and pkgconf. A toolchain arrives with the module that
requires it, so `hub add sushiruntime` is what brings a SYCL toolchain.

`sushiruntime` declares three toolchains that provide the same capability: intel/llvm,
AdaptiveCpp and oneAPI. One is enough to build. When the machine already holds one, `hub install`
downloads none; otherwise it installs the first the fragment declares, intel/llvm. Before
2026-10-04 it installed all three. `hub install --customize` adds the others, and nothing already
installed is removed.

The toolkit for this machine's GPU is the exception: `hub install` detects the GPU and installs
its toolkit without being asked. For an NVIDIA card that is the newest CUDA release the driver
runs and the compiler builds the card for, unpacked under the dependency root with no
administrator rights. Pass `--skip-install` to `hub add` or `hub link` to defer that, and use `--customize` to
drop it.

The rule and the base fragment live in `sushicore.provision`, so a module CLI's own `setup`
follows them too. All six module CLIs (`sr`, `sb`, `sa`, `se`, `sd`, `st`) register `setup`,
`doctor`, `link` and `unlink` from it since 2026-10-04. Each installs `sushicore` from PyPI at the
version its own `cli/pyproject.toml` pins; the standalone programme in
`../backlog/README.md` lists what is left.

## Checking the result

```bash
hub status          # which modules are present, and whether dependencies are installed
hub doctor          # tools, compilers and dependencies, with what is missing
```

Failures that are a toolchain's or a vendor's doing rather than this workspace's are collected in
`../reference/KNOWN_ISSUES.md`.
