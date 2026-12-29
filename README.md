# emela-gpu-kernels

**Pure-Emela multi-language GPU compute kernels, procedural GLSL fragment shaders, and a pure-Emela SPIR-V 1.0 assembler** built on top of [`github.com/Nyanziba/emela-cabi`](https://github.com/Nyanziba/emela-cabi).

- **100% pure Emela in `src/`** — zero `@external`, zero C/LLVM/assembler/linker/shader-compiler calls during code generation.
- **6 compute kernels × 6 GPU kernel languages** (GLSL 430 Compute, OpenCL C, Apple Metal MSL, CUDA PTX 7.0, Direct3D 11 HLSL `cs_5_0`, pure-Emela SPIR-V 1.0 binary).
- **4 procedural GLSL 410 Core fragment shaders** (`256×256` RGBA8 vertexless fullscreen triangle): `mandelbrot`, `raymarch_sdf`, `voronoi_plasma`, `julia_orbit`.
- **13 standalone executable backends** (Mach-O arm64/x64, ELF64 x64, PE32+ x64) emitted directly from Emela and verified against CPU reference oracles on **4 real GPU vendors**: Apple M4 (+ Rosetta 2), Intel Iris Xe GT2 (Linux & Windows), AMD Radeon RX Vega 6 (Linux), and NVIDIA GeForce RTX 4090 Laptop GPU (Windows).

## Live Real-Hardware Compute Scorecard (72 / 72 `EXACT`)

| Host / GPU | OS / ISA | Backend API | Language | Result |
|---|---|---|---|---|
| Apple M4 | macOS arm64 | OpenCL.framework | OpenCL C | **6 / 6 `EXACT`** (`codesign` OK) |
| Apple M4 | macOS arm64 | Metal.framework (`objc_msgSend`) | Apple MSL | **6 / 6 `EXACT`** (`codesign` OK) |
| Intel Iris Xe GT2 (`fujitsu-runner`) | Linux x86_64 | EGL + OpenGL 4.6 Core | GLSL 430 Compute | **6 / 6 `EXACT`** |
| Intel Iris Xe GT2 (`fujitsu-runner`) | Linux x86_64 | `libOpenCL.so.1` | OpenCL C | **6 / 6 `EXACT`** |
| Intel Iris Xe GT2 (`fujitsu-runner`) | Linux x86_64 | `libvulkan.so.1` (ANV) | Pure-Emela SPIR-V 1.0 | **6 / 6 `EXACT`** |
| AMD Radeon RX Vega 6 (`nyanziba-thinkcenture`) | Linux x86_64 | EGL + OpenGL 4.6 Core (`radeonsi`) | GLSL 430 Compute | **6 / 6 `EXACT`** |
| AMD Radeon RX Vega 6 (`nyanziba-thinkcenture`) | Linux x86_64 | `libvulkan.so.1` (RADV) | Pure-Emela SPIR-V 1.0 | **6 / 6 `EXACT`** |
| NVIDIA GeForce RTX 4090 (`desktop-windows-rtx4090`) | Windows x86_64 | `NVCUDA.DLL` | CUDA PTX 7.0 | **6 / 6 `EXACT`** |
| NVIDIA GeForce RTX 4090 (`desktop-windows-rtx4090`) | Windows x86_64 | `D3D11.DLL` + `D3DCOMPILER_47.DLL` | HLSL `cs_5_0` | **6 / 6 `EXACT`** |
| NVIDIA GeForce RTX 4090 (`desktop-windows-rtx4090`) | Windows x86_64 | `OPENCL.DLL` (`plat_idx=0`) | OpenCL C | **6 / 6 `EXACT`** |
| Intel Iris Xe Graphics (`desktop-windows-rtx4090`) | Windows x86_64 | `OPENCL.DLL` (`plat_idx=1`) | OpenCL C | **6 / 6 `EXACT`** |
| NVIDIA GeForce RTX 4090 (`desktop-windows-rtx4090`) | Windows x86_64 | `VULKAN-1.DLL` | Pure-Emela SPIR-V 1.0 | **6 / 6 `EXACT`** |

All 6 pure-Emela SPIR-V 1.0 binaries pass `/usr/bin/spirv-val --target-env vulkan1.0`.

## Live Real-Hardware Fragment Shader Scorecard (16 / 16 LIVE, 256×256)

| Shader | M4 vs Rosetta 2 | M4 vs Intel Iris Xe | M4 vs AMD Vega 6 | Intel vs AMD |
|---|---:|---:|---:|---:|
| `mandelbrot` | `max_diff = 0` | `214` (escape edge) | `233` (escape edge) | `238` |
| `raymarch_sdf` | `max_diff = 0` | `1` | `1` | `1` |
| `voronoi_plasma` | `max_diff = 0` | `214` (`fract(sin())`) | `219` (`fract(sin())`) | `219` |
| `julia_orbit` | `max_diff = 0` | `1` | `34` (orbit boundary) | `34` |

See `renders/gpu_shader_gallery.png` for the 4-shader × 3-GPU visual comparison contact sheet.

## Usage

```sh
emela check
emela test --target js
emela test --target native
emela test --target wasm
emela build --target js
python3 tools/run_all_gpus.py --amd-sudo-file /path/to/sudo_secret
```
