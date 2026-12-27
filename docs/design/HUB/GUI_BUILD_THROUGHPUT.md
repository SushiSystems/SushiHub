# GUI build throughput and workspace caching

This page details `HUB` phases 11 and 12: the desktop application (`gui/`) builds under
`sushicore`'s shared `SushiBuild` CMake policy, and the hub closes two workspace-wide tooling gaps,
`ccache` provisioning and `sushicore` launcher drift.

## The application's build (phase 11)

`gui/CMakeLists.txt` requires CMake 3.29, includes `SushiBuild` and calls
`sushi_toolchain_bootstrap()`, `sushi_build_policy()`, `sushi_pin_abi()` and `sushi_sanitizers()`,
so the linker, the debug information, the runtime library and the sanitizers are those of the
other repositories. `hub gui build` (`cli/sushihub/services/gui.py`) configures the one tree
`gui/build/hub` through `sushicore`'s `CMakeDriver` and gives it the launcher of
`build_admission`, so a compile of the application is admitted by the same gate as the others.

The five test files are one program, `sushihub_gui_tests`, with a precompiled header and unity
batches. `gui/tests/CMakeLists.txt` registers it three times, once per test size, so a build runs
no test discovery.

No CI job builds `gui/`: `hub gui build` and `hub gui test` on a developer's machine are its only
check.

## The workspace's gaps (phase 12)

1. **No repository compiles through a cache.** Every repository CLI asks
   `sushicore.build_admission.compiler_cache()`, which uses `ccache` when it is on `PATH` or set in
   `ccache_exe`. No setup installs it. Without it a branch switch, a second configuration or a
   `pkg-*` consumer build compiles every unit again.
2. **A tree can keep the launcher of another `sushicore`.** A tree configured while the CLI ran
   from another installation holds the path of that installation's `build_gate.py` in its
   `CMakeCache.txt`, and nothing names it.

The design:

- `ccache` becomes a managed tool of `sushicore.provision`, so `hub setup` and every module's
  `setup` install it.
- `hub doctor` reports whether `ccache` is installed, with the check every module's `doctor`
  already runs (`ccache_check` in `sushicore.provision.checks`).
- `hub doctor` reads the `CMakeCache.txt` files of the present checkouts, names each tree whose
  launcher differs from the active `sushicore` installation and says that it needs a clean
  configure.

SushiCore's `BUILD_THROUGHPUT` phase 5 holds the part of this work that lies in `sushicore`.
