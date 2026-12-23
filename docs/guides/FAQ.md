# Frequently asked questions

Short answers about SushiHub, with a link to the page that holds the detail.

## What are SushiHub and SushiStack?

SushiStack is the set of Sushi Systems applications and the workspace that holds them. SushiHub
installs and manages them: the `hub` terminal command, published on PyPI as `sushihub`, and a
desktop application. The [glossary](../reference/GLOSSARY.md) defines the other terms.

## What do I need, and how do I install it?

Use Linux, WSL or Windows. The installer adds Python and Git if they are missing, installs `hub` and sets up a workspace. `hub` itself needs Python 3.11 or newer.

```bash
curl -fsSL https://sushisystems.io/install.sh | bash      # Linux / WSL
irm https://sushisystems.io/install.ps1 | iex             # Windows (PowerShell)
```

[Installing](../getting_started/INSTALL.md) also gives the manual steps and the desktop application.

## How do I get a module and build it?

In the workspace, `hub add` clones a module, installs its command and downloads what it needs. `hub add --help` lists the module names.

```bash
hub add sushiruntime
cd sushiruntime
sr build
```

`hub status` shows which modules are present, and `hub doctor` reports what is missing. [Installing](../getting_started/INSTALL.md) has the full sequence.

## How do the Sushi modules relate to each other?

Each module has its own repository and command, such as `sr` for `sushiruntime`, to build, test and run it. Modules can depend on one another: `sushiblas` uses `sushiruntime`, and `sushiai` uses both. `sushicore` is not a module. It is the Python engine under `hub` and the module commands, installed from PyPI. [The workspace](../architecture/WORKSPACE.md) explains how modules find each other.

## What is a workspace, and what goes into it?

A workspace is any directory marked by `hub init`; an empty folder will do. Module checkouts sit directly under it and share one `dependencies/` directory for compilers, libraries and build tools. `hub install` fills it according to the modules present. `hub install --dry-run` shows the plan first. See [The workspace](../architecture/WORKSPACE.md) and [the `hub` README](../../cli/README.md), which describes every command and file.

## Can I use a checkout or project I already have?

Yes, if it is a module or carries a `sushi-module.toml` file. Link it where it is instead of cloning a second copy:

```bash
hub link sushiruntime D:/work/sushiruntime
hub install-cli sushiruntime
```

[Linking checkouts](LINKING_CHECKOUTS.md) explains how to undo a link. To describe your own repository to `hub`, write a [module manifest](../reference/MODULE_MANIFEST.md).

## Do I need `hub` to build a module?

No. Each module command can set up its own checkout with `setup` and check it with `doctor`. `hub` is for handling several modules in one workspace with shared dependencies. A module's `docs/getting_started/INSTALL.md` covers both ways, and you can link a standalone checkout into a workspace later with [`hub link`](LINKING_CHECKOUTS.md).

## How is SushiHub licensed, and can I use it at work?

SushiHub's source is under the [Apache License 2.0](../../LICENSE), which permits commercial use. Keep the licence and notices when you redistribute it; [`NOTICE.md`](../../NOTICE.md) lists third-party parts. The licence that `hub license` shows is a different thing: the product licence Sushi Account issues for `sushiengine`.

## Where do I report a problem?

Open an issue on [GitHub](https://github.com/SushiSystems/SushiHub/issues). Report security problems privately, as the [security policy](../../.github/SECURITY.md) describes. Check the [known issues](../backlog/README.md) and the [changelog](../reference/CHANGELOG.md) first. Before sending a code change, read [Contributing](../CONTRIBUTING.md).
