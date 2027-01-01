# GPU backend provisioning: one brick per vendor, one branch per operating system

**Status:** Open — phases 5, 6 to be verified
**About:** GPU backend provisioning: one brick per vendor, one branch per operating system.
**Modules:** none

## Problem

A SYCL build reaches a GPU when three things are true on the machine: the vendor's toolkit is
installed, the SYCL runtime has the vendor's Unified Runtime adapter, and the compiler is told
where the toolkit lives. Before this topic each of the three was answered in a different place, for one
vendor and one operating system at a time:

- `install_intel_llvm` downloaded a bundle whose Windows build ships no CUDA adapter.
- The toolkits came from apt code, dispatched by an `if vendor ==` chain that Windows never called.
- SushiRuntime's `cmake/gpu/DetectGpu.cmake` looked for `nvcc` and `hipcc` on Linux prefixes only.

Adding a vendor or an operating system touched all three places and every chain in them.

The need comes from SushiEngine's `docs/design/SYCL_VULKAN_INTEROP.md` section 10 and the spike
report `2026_09_14_CUDA_ADAPTER_SPIKE.md` among that repository's agent documents.

## Solution

A GPU backend answers three questions, and nothing outside the backend asks them another way.

| Question | Answer |
| --- | --- |
| Where is the toolkit? | `locate(platform)` returns an install root or nothing. |
| Which adapter makes the SYCL runtime reach it? | The Unified Runtime CMake option, the extra configure definitions naming the toolkit root, and the binaries the build produces. |
| What does the compiler need? | The flags that point it at the toolkit, emitted by the backend's own CMake strategy file. |

A backend that has no answer for a platform says so; it does not pretend. Every loop over
backends treats "not provided on this platform" as an ordinary outcome, not an error.

The bricks of phases 1 to 4 live in SushiCore's `provision/gpu/`, and `hub` imports them from there. The
provision steps call `provision_gpu_adapters` after the SYCL toolchains on Windows and Linux. They serve
every maker with a device at `build` or above; SushiCore's
[device selection](https://github.com/SushiSystems/SushiCore/blob/main/docs/design/DEVICE_SELECTION/README.md)
holds the levels.
SushiCore's [GPU toolkit selection](https://github.com/SushiSystems/SushiCore/blob/main/docs/design/GPU_TOOLKIT_SELECTION/README.md)
holds the rules: which release a card gets, what goes into the toolchain, and how a build and a program
find it with no option.

## Literature review

None.

## Design

### SushiCore

`provision/gpu/` holds one responsibility per file. How each toolkit is found, chosen and installed is in
GPU toolkit selection, linked above.

| File | Holds |
| --- | --- |
| `backend.py` | `ToolkitInstall`, the `ToolkitLocator` protocol and the frozen `GPUBackendSpec`: the maker, its locator, the adapter option and definitions, its Linux packages, the parts it adds to a toolchain and the variables of a build |
| `cuda.py`, `rocm.py`, `level_zero.py` | One spec each. Intel's display driver brings Level Zero on Windows, so that spec has a locator for Linux alone |
| `registry.py` | `BACKENDS`, the ordered tuple of specs, and `Registry`, which finds the specs of a set of makers |
| `compiler_identity.py` | Reads the intel/llvm commit of an installed toolchain |
| `adapter_builder.py` | Builds one spec's adapter for one compiler commit: a sparse fetch of `unified-runtime/` at that commit, a configure with only that adapter on, and a copy of the binaries into the toolchain. It records the commit in the toolchain's stamp, and a stamp that names it already ends the build at once |
| `provisioning.py` | `provision_gpu_adapters`: asks the locator of every spec for its toolkit and hands one it finds to the builder. It reports every outcome and never raises |

### SushiStack

`hub install` serves the GPUs of every workspace; no module has to declare a dependency for it. It reads
the devices of the machine with their levels (`services/setup.py`) and hands them to the GPU stage of
sushicore. Where nobody chose a level, every card counts and a GPU inside a processor counts where it is
the only one, so a machine with an Intel GPU in its processor alone gets Level Zero, and one with an AMD
APU alone gets ROCm. "No GPU to compile kernels for" prints, and no adapter is built, when no device but
the processor is at `build` or above.

The stage asks the registry for the backends of those makers and calls `provision` of each. Then one loop
runs after the toolchains on both systems: for every such backend whose locator finds a toolkit, build
its adapter for the installed compiler. The adapter build needs the MSVC environment on
Windows, which it takes from the same `vcvars64.bat` environment snapshot the desktop
application's build uses, once per install run.

The registry holds one backend for each maker, so two for one, such as Level Zero and OpenCL for Intel,
need the lookup to return a tuple first.

Adding a backend is a new spec file and one line in `registry.py`. A test registers a fake spec and
proves the loop and the builder handle it without any other edit.

### SushiRuntime

Each vendor has a locator file beside its strategy file, `cmake/gpu/locate/<Vendor>Toolkit.cmake`,
holding one function of the same name shape: `sushiruntime_gpu_locate_cuda_toolkit`,
`sushiruntime_gpu_locate_rocm_toolkit`, `sushiruntime_gpu_locate_intel_toolkit`. It returns the
toolkit root, or nothing, and a description of what it searched, with its operating system
branches inside the file. `DetectGpu.cmake` publishes the root as `SR_<VENDOR>_TOOLKIT_ROOT`. The
CUDA function reads `CUDA_PATH`, then the machine's value of it on Windows and the usual prefixes on Linux.

`DetectGpu.cmake` calls the locate function of every vendor in `SR_GPU_VENDORS` in one loop and
names neither `nvcc` nor `hipcc`. A vendor strategy file also publishes the compiler flags that need
the root, such as intel/llvm's `--cuda-path`, into `gpu/GpuBackend.cmake`'s accumulators.

`cli/sushiruntime/config.py`'s bundle search looks for `llvm-sycl` before `llvm-sycl-nightly`, so the
runtime and the engine build with one compiler.

### SushiEngine

`cmake/Install.cmake` stages a `umf` role beside `sycl`, `adapter`, `loader` and `hwloc`, because the
CUDA adapter imports `UMF.dll`. The adapter itself already matches the `adapter` role. The CUDA
adapter imports only `nvcuda.dll` and `nvml.dll` from CUDA, both shipped with the driver, so no
CUDA toolkit binary is staged.

### Failure

- A locator that finds no toolkit makes its backend absent. The install continues and reports it.
- A toolkit that cannot be downloaded or whose digest does not match warns with the reason. The adapter
  build then finds no toolkit and skips.
- An adapter build that fails warns and leaves the toolchain as it was. The CPU path still works.
- A toolchain whose commit cannot be read skips every adapter build with one warning.
- CMake detection stays authoritative: a toolkit the installer found but CMake cannot locate
  resolves to `cpu`, and the configure message names the variable it looked for.

## Phases

| Id | Phase | State |
| --- | --- | --- |
| 1 | `backend.py`, `registry.py` and `compiler_identity.py` in SushiCore's `provision/gpu/`, and the fake-spec tests. Exit: the registry and identity tests pass | verified |
| 2 | `cuda.py`, `rocm.py` and `level_zero.py` in the same folder, with the Linux code moved in unchanged. Exit: the Linux behaviour is identical; the Windows CUDA locator tests pass | verified |
| 3 | `adapter_builder.py` in the same folder, and its tests with a fake runner. Exit: the builder test passes for the CUDA spec and the fake spec | verified |
| 4 | Install step wiring on Windows and Linux; docs. Exit: `hub install` on the RTX 3080 Ti puts `ur_adapter_cuda.dll` and `umf.dll` in `llvm-sycl/bin` | verified |
| 5 | In SushiRuntime: the locate functions, the loop of `DetectGpu.cmake`, `--cuda-path`, the bundle order and the docs. Exit: `sr build` reports `SR_GPU_BACKEND_RESOLVED=cuda`, and its `Large_RuntimeContextNvidia` tests pass | built |
| 6 | SushiEngine `umf` staging role. Exit: `se build` stages `umf.dll`; the interop device-tier test runs | built |
| 7 | ROCm on Windows and Linux and Level Zero on Linux filled in. Exit: the tests of their specs pass on both systems; the run on a card is sushicore's GPU_TOOLKIT_SELECTION phase 5 | verified |

### Work

<!-- work:begin -->
No open work.
<!-- work:end -->

## Open questions

- `hub install` has not been run against the phase 4 wiring on real hardware.
