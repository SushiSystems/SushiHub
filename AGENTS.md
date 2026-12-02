# Agent instructions

Standard: sushiskills
Company layer: sushisystems

This repository holds SushiHub: the `hub` command line, its desktop application and the
SushiStack workspace they manage. Read `docs/CONTRIBUTING.md` and `docs/README.md` before working
here.

Check before reporting work as finished:

```
python -m sushicore.tools check .
```

A CLI change that reaches cmake or ctest is proven with `tools/record_cli_argv.py`, which records
the argv the CLI would send, not with a build.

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
