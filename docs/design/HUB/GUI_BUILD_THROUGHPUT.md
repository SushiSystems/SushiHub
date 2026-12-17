# GUI build throughput and workspace caching

This page details `HUB` phases 11 and 12: aligning the SushiHub desktop GUI (`gui/`) with
`sushicore`'s shared `SushiBuild` CMake policy and closing the two workspace-wide tooling gaps
found across the SushiStack (`ccache` provisioning and `sushicore` launcher drift).

## Measured gaps

1. **`gui/` bypasses `SushiBuild` and `build_gate`.** `gui/CMakeLists.txt` requires CMake 3.25 and
   sets no `CMAKE_LINKER_TYPE LLD`, no `-gline-tables-only`, no `CMAKE_EXPORT_COMPILE_COMMANDS`,
   no `MultiThreadedDLL` / `_ITERATOR_DEBUG_LEVEL=0` ABI pinning, and no `build_gate.py` launcher.
   Its `build/hub` tree compiles 31 units (2.8 CPU-min) and links 15 binaries (5 separate test
   executables under `gui/tests/CMakeLists.txt`, each calling `gtest_discover_tests()` three times
   at build time for `Small_`, `Medium_` and `Large_`). A stale `build/windows-x64` directory also
   holds a broken `CMAKE_CXX_COMPILER-NOTFOUND` cache.
2. **Zero compiler caching across the entire stack.** Every repository CLI invokes
   `sushicore.build_admission.compiler_cache()`, which activates `ccache` only when `ccache` is on
   `PATH` or set in `ccache_exe`. Because `hub setup` and `hub doctor` neither provision nor check
   `ccache`, `ccache` is absent on the workstation and all eight CMake repositories compile 100%
   uncached across branch switches, Debug/Release trees and `pkg-*` consumer package builds.
3. **Divergent `sushicore` launcher paths across repositories.** `sushiruntime` and `sushiai`
   configured `build_gate.py` against `site-packages/sushicore/build_gate.py`, while the other six
   CMake repositories point at the editable workspace checkout `sushicore/source/sushicore/build_gate.py`.
   `hub doctor` does not detect that drift.

## SOLID design

- **Single copy of build policy (`gui/`, phase 11).** Raise `gui/CMakeLists.txt` to CMake 3.29,
  call `include(SushiBuild)` (`sushi_toolchain_bootstrap()`, `sushi_build_policy()`,
  `sushi_pin_abi()`, `sushi_sanitizers()`), and drive `gui/` builds through `sushicore`'s
  `CMakeDriver` + `build_admission` launcher. Consolidate the 5 separate GUI test executables in
  `gui/tests/CMakeLists.txt` into one `sushihub_gui_tests` binary registered via `SushiTestSizes`
  instead of 15 `gtest_discover_tests()` post-build invocations.
- **Workspace-level cache provisioning and doctor checks (`cli/`, phase 12).** Add `ccache` as a
  managed tool in `sushicore.provision` / `hub setup` and add two read-only checks to `hub doctor`:
  1. Report whether `ccache` is installed and active (warning when missing, with the install remedy).
  2. Scan configured workspace checkouts' `CMakeCache.txt` entries for `build_gate.py` launcher paths
     that diverge from the active `sushicore` installation and report which trees need a clean
     reconfigure.
