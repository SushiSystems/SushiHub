# Gpu

| ID | Pri | State | Title | Done when | Blocked by | Source | Origin | Opened |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B-30 | P2 | open | Find a SYCL path to AMD integrated GPUs | Mesa rusticl or ROCm with `HSA_OVERRIDE_GFX_VERSION` is tried on Linux, or ruled out; Windows has no path today |  | `docs/design/GPU_BACKEND_PROVISIONING/README.md` |  | 2026-10-19 |
| B-31 | P2 | unmeasured | Measure the 7600X's integrated GPU | one kernel timed on the CPU through SYCL and on the iGPU through Vulkan compute shows whether the part is worth a backend |  |  |  | 2026-10-19 |
| B-32 | P2 | blocked | Prove GPU backend provisioning on real hardware | a CUDA 13 build, a ROCm install and build on an AMD card, phase 5's acceptance in the runtime and phase 6's in the engine have each passed | sushiruntime RW-63, sushiengine RW-306 | `docs/design/GPU_BACKEND_PROVISIONING/README.md` |  | 2026-10-19 |
| B-85 | P3 | decision | Delete the five gpu_backends re-export shims nothing imports | adapter_builder, compiler_identity, level_zero, rocm and windows_installer shims are gone and check passes |  | `cli/sushihub/setup/gpu_backends/rocm.py` |  | 2026-12-14 |
