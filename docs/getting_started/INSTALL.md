# Install

**Describes:** `install.sh`, `install.ps1`, `cli/install.py`

SushiHub is one command, `hub`. It downloads the Sushi libraries, and the compilers and tools they
need, into one folder.

## One command

```bash
curl -fsSL https://sushisystems.io/install.sh | bash      # Linux / WSL
```

```powershell
irm https://sushisystems.io/install.ps1 | iex             # Windows (PowerShell)
```

The script installs Python and Git if you don't have them, installs `hub`, and asks which folder to
use. Set `SUSHISTACK_DIR` to skip the question.

On Windows it has to be `irm`. PowerShell's `curl` is a different command and won't run the script.

If you already know which libraries you want, name them and the script clones them at the end:
`install.sh --add "sushiruntime sushiblas"`, or `install.ps1 -Add "sushiruntime sushiblas"`.

## Step by step

If you'd rather not pipe a script into your shell, this does the same thing:

```bash
pipx install sushihub                 # or: python -m pip install --user pipx, first

mkdir ~/sushistack && cd ~/sushistack
hub init                              # write the .sushistack directory and .gitignore entries
hub install                           # download what the present modules declare
hub add all                           # clone every module with its toolchains, or name them

cd sushiruntime && sr build
```

`hub add` also installs each library's own command, like `sr` for SushiRuntime. If one of those
goes missing later, `hub install-cli <module…>` puts it back.

## What gets downloaded

An empty folder gets the basics: cmake, ninja, gtest, opencl and pkgconf. Compilers come with the
library that needs them.

- SushiRuntime needs a SYCL compiler. If you already have intel/llvm, AdaptiveCpp or oneAPI, it uses
  that. If you have none, it installs intel/llvm.
- If you have an NVIDIA card, you also get the newest CUDA that your driver and the compiler
  support. It doesn't need administrator rights.

`hub install --customize` lets you choose differently. To clone now and download later, pass
`--skip-install` to `hub add` or `hub link`.

## Check that it worked

```bash
hub status          # which modules are present, and whether dependencies are installed
hub doctor          # tools, compilers and dependencies, with what is missing
```

## The desktop app

SushiHub also has a desktop app, which this install doesn't include. Clone the repository if you
want it, then use `hub gui build` and `hub gui run`:

```bash
git clone https://github.com/SushiSystems/SushiHub.git
```

The same clone is what you want for working on `hub` itself. Run `python cli/install.py` in it and
the `hub` command uses your checkout.

## If you installed before September 22, 2026

Seeing `No module named 'sushicore'` when you run `hub` or `sr`? An install that old points at a
folder which isn't there any more. Reinstall `hub` from a clone of the repository, then let it reinstall the
others:

```bash
python cli/install.py
hub install-cli sushiruntime sushiengine sushiai sushiblas sushitrack
```

For SushiDSP, run `pipx install --force --editable sushidsp/cli`.
