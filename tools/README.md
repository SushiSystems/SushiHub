# tools

This repository's side of the shared checkers, which run from the sushicore package with
`python -m sushicore.tools check .`:

| Path | Holds |
| --- | --- |
| `settings.py` | The settings the checkers read for this repository |
| `known_findings.toml` | The findings the checkers accept for now, each with its backlog ID |
| `hooks/commit-msg` | The git hook that judges a commit's message; `python -m sushicore.tools install-hooks .` points git at it |

The repository's own tools:

| Path | Does |
| --- | --- |
| `record_cli_argv.py` | Records the argv a Sushi CLI would hand to cmake and ctest, so a CLI change is proven without a build |
