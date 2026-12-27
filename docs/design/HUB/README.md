# The hub: `hub` in the terminal and on the desktop

**Status:** Open — phases 5, 6, 8, 9, 11, 12 to be verified
**About:** The hub: hub in the terminal and on the desktop.
**Modules:** none

## Problem

The names below are those of the design's own time: Sushi ID is Sushi Account today, and
`sushihub/cli` and `sushihub/gui` are `cli/` and `gui/` at the repository root.
The phase table below holds the state of each phase.

SushiStack is open source, as are sushiruntime, sushiblas, sushiai and sushidsp. sushiengine is
sold: a licence bought through Sushi ID gives a person a compiled engine. Today the workspace
serves one kind of person, an engineer who clones everything and builds it. It must serve a second
kind, a licensed user who downloads the engine and opens a project, and it must serve both from the
same download, with no fork and no mode switch.

The `hub` command already owns the workspace: dependencies, module checkouts, module CLIs. This
design makes `hub` the whole experience. In the terminal it stays the command it is, with sign-in,
licence and binary installation added. On the desktop a Dear ImGui application gives every one of
its commands a screen and calls `hub` underneath. The two faces share one core and one contract.
The programme is called the hub; there is no program of that name.

## Solution

| Question | Decision |
|---|---|
| Who the hub serves first | The engineer who develops with the stack. The engine's end user second. |
| How a licensed user receives sushiengine | A compiled binary per platform, downloaded from Sushi ID, never source |
| How the binary carries sushiruntime and sushiblas | Inside the package, built together with the engine. The user's own checkouts of those modules are not involved |
| Where the licence is checked | At download, by Sushi ID; and at run time, by the engine, with an offline rule the engine's own design sets |
| Terminal interface | `hub` as it is. No text-mode application |
| Desktop interface | C++ and Dear ImGui, in this repository, calling `hub` as a subprocess and reading JSON |
| What the desktop application covers | Every `hub` command. Not the module CLIs; building, testing and running stay in the terminal |
| Where the code lives | `sushihub/cli/` (today's `cli/`), `sushihub/gui/`, `sushihub/contract/`; `sushicore/` unchanged in role |
| Does the Python side depend on `sushicore` | Yes, as it does today. The C++ side depends on nothing but the JSON contract |
| How a developer and a user differ | Only in state `hub` finds: Git access to the private repository, a Sushi ID session, a licence, which modules are present |
| Which toolchains `hub install` provisions | Those the present modules declare. An empty workspace installs the base fragment only |

## Literature review

- W. Denniss, J. Bradley, M. Jones and H. Tschofenig, *OAuth 2.0 Device Authorization Grant*,
  RFC 8628, IETF, August 2019 (<https://www.rfc-editor.org/rfc/rfc8628>). Taken: `hub login`
  shows a user code, the person approves it in a browser, and `hub` polls the authorization
  server until the grant completes. The Sushi ID endpoint that serves the grant is designed in
  sushiweb.

## Design

### Two people, one download

Both run the same installer and receive the same `hub` and the same desktop application. What they
see afterwards follows from what `hub` finds on their machine and in their account.

| Step | Licensed user | Engineer |
|---|---|---|
| Install | `irm install.ps1 \| iex`; the desktop application opens | same command; stays in the terminal |
| Sign in | in the application, with Sushi ID | `hub login`, or nothing: Git credentials suffice for source |
| sushiengine | an "Install" button; the binary downloads | `hub add sushiengine`; the private repository clones |
| Dependencies | none; the binary carries its own | `hub install`; the full toolchain set |
| Other modules | may clone them; they are open source and build like anyone's | `hub add all` |
| Run | choose a project; the editor opens | `se build`, `se editor` |

Four mechanisms hold this together.

**The form of a module is decided at install, not in code.** `hub add sushiengine` tries the
source path first: with the user's Git identity it asks the private repository whether it is
reachable (`git ls-remote`). If it is, it clones. If not, it asks the Sushi ID session for a live
licence; with one, it downloads the binary and records the module as `binary`. With neither it
says which of the two is missing and where each is obtained. The four open-source modules have one
path; everyone clones. The desktop application makes the same decision and labels its button
"Clone" or "Install" accordingly.

**Dependencies follow the present modules.** `hub install` merges the base fragment with each
present module's `cli/sushistack.deps.toml` (`cli/sushihub/setup/dependency_source.py`). A binary
sushiengine ships no fragment, so a licensed user never downloads a SYCL toolchain, vcpkg or LLVM.
`build_pipeline` in `cli/sushihub/setup/factory.py` derives the toolchains from those fragments,
so the `hub install` both install scripts run before a module is added installs the base tools
alone. If a user clones an open-source module beside a binary engine, the toolchains that module
declares will download, several gigabytes of them; that is the right behaviour, because there is
now something to build, and the desktop application says so beside the "Clone" button.

**`se` reads the install it lives in.** A source root has `CMakeLists.txt`; a binary root has a
marker file the release carries. `ModuleProfile` (`sushicore/sushicore/profile.py`) learns the
marker, and `se` registers its command set from it: in a source install every command, in a binary
install `editor`, `player`, `package` and the diagnostics. One package, one version, one branch.
The change to `se` itself belongs to the sushiengine repository (see "What other repositories must build").

**`hub status` and `hub doctor` tell the truth about both.** For the user, a line such as
"sushiengine: binary 1.4.2, licence valid to 2027-03-01". For the engineer, "sushiengine: cloned,
main, 3 ahead". A dependency no present module needs reports as not needed, not as missing.

### Repository layout

```
sushistack/
  sushicore/              the CLI engine: hub, sr, se, sa, sb, sd all consume it
  sushihub/
    cli/                  Python: the hub command (today's cli/, moved whole)
    gui/                  C++: the Dear ImGui application; calls hub as a subprocess
    contract/             the JSON schema; cli tests and gui tests both run against it
  install.sh, install.ps1
  docs/
```

`sushicore` gains two things and nothing else: a `JsonRenderer` implementing the existing
`Renderer` protocol (`sushicore/sushicore/renderer.py` already names this as the intended
extension), and the binary-root marker in `ModuleProfile`. Neither names a module.

The dependency direction is one way. `sushihub/cli` imports `sushicore`, as it does today for
`build_console`, `ToolConfig` and the `workspace` helpers. `sushicore` knows nothing of the hub.
`sushihub/gui` imports neither; its only bond is the contract.

### Presence: a third form of module

A module is present in a workspace in one of three forms, recorded in `cli/modules.local.toml`
and shown by `hub status`:

| Form | How it arrived | What `hub update` does | What its CLI offers |
|---|---|---|---|
| `cloned` | `hub add`, a checkout under the workspace root | `git pull --ff-only` | everything |
| `linked` | `hub link`, a checkout elsewhere | `git pull --ff-only` | everything |
| `binary` | `hub add`, a release downloaded and unpacked | asks Sushi ID for a newer release, downloads it | the consumer subset |

A binary install lives at the same path a clone would (`<workspace>/sushiengine`), so every
sibling-resolution rule (`docs/architecture/WORKSPACE.md`) holds unchanged. Its root carries the
marker file and a manifest the release ships: product, version, platform, the bundled
sushiruntime and sushiblas versions, the digest of every file, and the signature `hub` verified
before it placed the install.

### Sign-in and licence

`hub login` opens the browser on Sushi ID's device-authorization page, shows the code in the
terminal, polls until the grant completes, and stores the refresh token in the operating system's
credential store through `keyring`. `hub logout` removes it. `hub whoami` prints the account and its
live licences. The desktop application drives the same three through the contract; its sign-in
screen is the terminal flow with the code rendered as a button that opens the browser.

`hub license` prints the licences the account holds, each with product, form (account or
organization seat) and expiry. `hub add sushiengine` on the binary path asks Sushi ID for a download
URL for the account's licence and the machine's platform, downloads to a temporary path, unpacks
there, verifies the release signature and every file against the manifest, moves the tree into
place, and writes the licence file the engine reads at start-up. The file's
contents and the engine's offline rule are the engine's design; `hub` only writes what Sushi ID
hands it.

A project is the engine's concept, so the engine owns the list of them and its start screen shows
it. `hub` keeps no registry; it launches the editor and nothing more.

Every one of these needs a Sushi ID endpoint (see "What other repositories must build"). The tests
run the `hub` side against a fake server that speaks the agreed shapes
(`contract/sushi-account.md`), so the two repositories can move in parallel.

The two sides of the licence file do not meet yet. `hub` writes the token of Sushi Account, a JWT,
to `sushi-licence.jwt` at the root of the install. The engine reads `licence.json` in its `local/`
folder, a JSON file with a signature of its own that nobody issues. Phase 8 waits on the owner's
choice between the two.

### The JSON contract

Two halves, both versioned in `sushihub/contract/` as JSON Schema.

**Description.** `hub --describe` prints the command catalogue: each command's name, help text,
arguments and options with their types, defaults and choices, and which forms of presence it
applies to. Typer holds all of this already; the catalogue is a serialisation, not a second
declaration. The desktop application renders a form from a catalogue entry, so a new `hub` command
appears on the desktop without desktop code.

**Events.** Every command run with `--json` writes one event per line to stdout and nothing else
there. The event kinds are the semantic calls `Console` already exposes (`info`, `success`, `warn`,
`error`, `command`, `header`, `fail_panel`) plus three the desktop needs: `progress` (a step, its
index and count, and a fraction when known), `table` (columns and rows, for `status`, `doctor`,
`license`) and `result` (the command's exit status and a structured payload). Prompts
become a `prompt` event and a line read from stdin; `--yes` answers them as today.

`JsonRenderer` produces the events. It is the third `Renderer`, chosen when `--json` is on the
command line, and the reason the change to `sushicore` is small: the CLI code keeps calling
`console.info(...)`; only the renderer differs.

Tests on both sides run against the schema. On the Python side each command has a recorded
event stream that is validated and diffed, in the manner of `tools/record_cli_argv.py`. On the
C++ side the bridge is fed the same recorded streams.

### The desktop application

Dear ImGui on GLFW, C++17, one static binary, no runtime beyond the graphics driver. It matches
the engineer's taste and the stack's toolchain; it starts in under a second and draws at the
display's rate. It is not a web view and never will be.

Four screens are drawn by hand because they are opened every day: status, modules, dependencies,
licence. Every other `hub` command is a generated form from the catalogue, so the rule
"every terminal command has a desktop equivalent" is kept by construction. As a generated form
proves worth polishing, it gains a hand-drawn screen; the form stays as the fallback.

The bridge spawns `hub <command> --json` and reads stdout line by line into a queue the UI thread
drains each frame; a long download shows its `progress` events as they arrive. A `prompt` event
opens a dialog whose answer goes to the child's stdin. Nothing in the application knows a module's
name, a file path or a toolchain; all of it arrives in events.

The application is installed by the install scripts beside `hub` (phase 9) and is what a licensed
user sees first. An engineer may never open it.

### What other repositories must build

**sushiweb.** Four endpoints, designed there: the device authorization grant itself; a licence
query answering whether an account holds a live licence for a product, which `can()` already
computes internally; a signed, expiring download URL for a product release and platform; a runtime
check the engine calls with its licence file. Sushi ID's identity, licence, seat and subscription
model exists (`sushiweb/db/migrations/0011_licenses.sql` onward); nothing in this design asks it
to change.

**sushiengine.** The binary release: a package per platform carrying the engine, its bundled
sushiruntime and sushiblas, the root marker and manifest, signed. `se`'s command set from the
marker. The project registry and the start screen that lists it. `se editor --project <name>`. A
runtime licence client with an offline rule. The build
that produces releases. All of it designed in that repository; this document only names the
marker and the manifest fields `hub` reads.

### Out of scope

A text-mode interface. Wrapping the module CLIs (`sr build` and the like) in the desktop
application. Distributing the open-source modules as binaries. A version resolver that matches a
binary engine to a user's own sushiruntime build; the binary carries its own. Anything the engine
does after it has read its licence file.

### Risks

**The contract drifts.** Two languages, one schema. Mitigated by keeping both test suites against
the same recorded streams and by landing every contract change in one commit that touches the
schema, the Python emitter and the C++ reader.

**A binary release lags its dependencies.** The engine bundles sushiruntime and sushiblas, so a
fix in either reaches a licensed user only with the next engine release. Accepted; the alternative
is the version resolver ruled out in "Out of scope".

**Sushi ID's endpoints arrive late.** Phase 4 builds against a fake; phases 7 to 9 wait. The fake's
shapes are written down in the contract directory so the real endpoints have a target.

**The generated forms are ugly.** They are the floor, not the ceiling. The five daily screens are
drawn by hand from the start, and any form that earns attention is promoted.

## Phases

Ordered hierarchy first, then width. Each phase states what it waits on; phases that wait on the
same thing run in parallel.

| Id | Phase | State |
| --- | --- | --- |
| 1 | Documentation skeleton; this document. Waits on nothing. | verified |
| 2 | `cli/` → `sushihub/cli/`; the contract schema; `JsonRenderer`; `hub --describe`; `--json` on every existing command. Waits on 1. | verified |
| 3 | Dependencies follow the modules (see "Two people, one download"); `hub doctor` reports by owner in dependency order; install scripts stop provisioning before a module exists. Waits on 1. | verified |
| 4 | The `binary` form; the marker in `ModuleProfile`; `hub login`, `hub logout`, `hub whoami` against a fake Sushi ID. Waits on 2. | verified |
| 5 | Sushi ID endpoints, in sushiweb. Waits on none here. | built |
| 6 | `sushihub/gui`: skeleton, bridge, five screens, generated forms. Waits on 2; 4 alongside. | built |
| 7 | `hub add sushiengine` source-or-binary; download, verify, unpack; licence file. Waits on 4, 5. | verified |
| 8 | sushiengine: binary command set; `se editor --project`; runtime licence client. All three exist there (its DISTRIBUTION_AND_PLATFORMS phases 15 and 17). Missing: one licence file both sides use. Waits on 7. | building |
| 9 | Install scripts fetch the desktop application; both journeys walked end to end. Waits on 6, 8. | planned |
| 10 | Data packages: `[data.*]` tables, store, verified download and placement, `--no-data`, doctor rows ([DATA_PACKAGES.md](DATA_PACKAGES.md)) | verified |
| 11 | Adopt include(SushiBuild) on CMake 3.29 and build_gate admission in gui/ ([GUI_BUILD_THROUGHPUT.md](GUI_BUILD_THROUGHPUT.md)) | built |
| 12 | Provision and verify ccache in hub setup and hub doctor, and flag stale site-packages sushicore launchers. Every module's `doctor` warns when ccache is absent. Missing: `hub setup` installs none, `hub doctor` does not ask for it, and no check names a tree whose launcher is another installation's | building |

Phases 2 and 3 touch disjoint files: phase 2 moves `cli/` and adds to `sushicore/sushicore/renderer.py` and
`cli.py`; phase 3 edits `setup/factory.py`, `setup/steps.py` and the two install scripts. They land in
either order. The plans of the landed phases are in the version history.

### Work

<!-- work:begin -->
No open work.
<!-- work:end -->

## Open questions

None.
