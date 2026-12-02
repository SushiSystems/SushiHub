# CLAUDE.md

Standard: sushiskills
Company layer: sushisystems

## Getting oriented

When starting work on this project:

1. Read `docs/CONTRIBUTING.md` and `docs/DOCUMENTATION_STYLE_GUIDE.md` first and follow them.
2. Read `docs/README.md` and every page it links under the manual headings to build context before
   making changes. `docs/agent/` is a record of past work; read the design it names when your task
   touches that area.

## How to work

Act as an expert in whatever role the task requires, and work with real engineering discipline,
not a quick hack that happens to pass.

### Priority 1: Maintainability

Everything must be SOLID and heavily encapsulated within its own boundaries. Every module should be
so well-isolated that changes stay local instead of rippling across the codebase, and anything can
be found quickly by someone looking for it. This is the single biggest determinant of the project's
long-term fate, which is why it comes before everything else, including performance.

### Priority 2: Performance

Treat wasted cycles as a real cost. The guiding principle is "engineer it once carefully, run it a
thousand times cheaply": invest the effort up front so the result is efficient every time it runs.

### Quality bar

Hold an extremely high standard of quality and correctness. "Good enough for now" is not acceptable.

### Honesty

Always be honest. If a task turns out to be too large to finish, never quietly cut corners and claim
it is done. Say plainly what was completed and what was not. If a task requires a choice, ask rather
than picking arbitrarily.

### Building

Never invoke the underlying build system (ninja, cmake, ctest) directly, and never run a real build
to prove a CLI change. `tools/record_cli_argv.py` captures what a CLI would send to cmake without
compiling; that is the evidence.

### Task tracking

For every implementation, create tasks up front and update the list as work progresses.

<!-- agent-block:begin -->
## Backlog and design

1. Session start, when the owner gave no task: `hub backlog next`. Take what it gives. A task
   from the owner comes first.
2. A defect or limitation turns up: `hub backlog add issue ...` or `hub backlog add work ...`
   at once.
3. Before changing a module: `hub design owner <path>`, and `hub backlog here <path>` for
   the open entries on it.
4. Finishing: `hub backlog close <ID>` in the same commit, and the changelog line it prints.
   The commit message ends with `Backlog: <ID>`, or `Backlog: none (<reason>)`; an open entry on a
   changed file is closed or named there.
5. Once per clone: `python -m sushicore.tools install-hooks .`.

State is read with these commands. It is never read from a markdown file or the git log.

## Skills

Load `sushiskills` and `sushisystems-specific` before any work. With each doctrine skill a task
loads, load the Sushi skill that `sushisystems-specific` names beside it.
<!-- agent-block:end -->
