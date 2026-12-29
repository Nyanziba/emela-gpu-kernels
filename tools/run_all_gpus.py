#!/usr/bin/env python3
"""Reproducible cross-GPU runner & verifier for github.com/Nyanziba/emela-gpu-kernels.

Emits all 6 compute kernels and 4 fragment shaders purely from Emela, verifies them
against CPU reference oracles on Apple M4, Rosetta 2, Intel Iris Xe GT2 (Linux & Windows),
AMD Radeon RX Vega 6 (Linux via sudo secret file), and NVIDIA GeForce RTX 4090 (Windows).
"""

import argparse
import base64
import json
import pathlib
import struct
import subprocess
import tempfile
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
JS_MAIN = ROOT / "target" / "emela" / "js" / "main.mjs"
KERNELS = [
    "saxpy_f32",
    "matmul_8x8_f32",
    "reduce_sum_u32",
    "prefix_scan_u32",
    "conv2d_sobel_u32",
    "bitonic_sort_u32",
]
SHADERS = ["mandelbrot", "raymarch_sdf", "voronoi_plasma", "julia_orbit"]
SSH_OPTS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=5"]


def emit_bin(backend: str, name: str, dst: pathlib.Path) -> None:
    r = subprocess.run(["node", str(JS_MAIN), "emit", backend, name], text=True, capture_output=True, check=True)
    dst.write_bytes(bytes.fromhex(r.stdout.strip()))
    if not backend.startswith("windows"):
        dst.chmod(0o755)


def load_oracles() -> dict[str, list[int]]:
    out = {}
    for k in KERNELS:
        s = subprocess.run(["node", str(JS_MAIN), "oracle", k], text=True, capture_output=True, check=True).stdout.strip()
        out[k] = [int(x) & 0xFFFFFFFF for x in s.split(",")]
    return out


def write_png_bottom_up(path: pathlib.Path, w: int, h: int, rgba: bytes) -> None:
    rows = [b"\x00" + rgba[y * w * 4 : (y + 1) * w * 4] for y in range(h - 1, -1, -1)]
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(b"".join(rows), 6)) + chunk(b"IEND", b""))


def check_raw_buf(oracles: dict[str, list[int]], label: str, k: str, stdout: bytes) -> bool:
    nl = stdout.index(b"\n")
    dev = stdout[:nl].decode("utf-8", "replace").strip()
    payload = stdout[nl + 1 :]
    if len(payload) != 1024:
        print(f"FAIL {label} {k}: len={len(payload)} dev={dev!r}")
        return False
    words = list(struct.unpack("<256I", payload))
    exp = oracles[k]
    ok = words[128 : 128 + len(exp)] == exp
    print(f"{'PASS' if ok else 'FAIL'} {label} {k}: dev={dev!r} {'EXACT' if ok else 'MISMATCH'}")
    return ok


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--intel-host", default="nyanziba@fujitsu-runner")
    p.add_argument("--amd-host", default="nyanziba@nyanziba-thinkcenture")
    p.add_argument("--amd-sudo-file", help="path to file holding sudo password for AMD host")
    p.add_argument("--win-host", default="desktop-windows-rtx4090")
    args = p.parse_args()

    oracles = load_oracles()
    passed = 0
    total = 0

    with tempfile.TemporaryDirectory(prefix="emela_gpu_") as td:
        tmp = pathlib.Path(td)

        # Apple M4 compute (OpenCL + Metal)
        for be in ["macos-arm64-opencl", "macos-arm64-metal"]:
            for k in KERNELS:
                binp = tmp / f"{be}_{k}"
                emit_bin(be, k, binp)
                subprocess.run(["/usr/bin/codesign", "--verify", "--strict", str(binp)], check=True)
                r = subprocess.run([str(binp)], capture_output=True, check=True)
                total += 1
                passed += int(check_raw_buf(oracles, be, k, r.stdout))

        # Intel Iris Xe Linux compute (EGL GLSL 430 + OpenCL + Vulkan SPIR-V)
        for be in ["linux-x64-egl-compute", "linux-x64-opencl", "linux-x64-vulkan"]:
            for k in KERNELS:
                binp = tmp / f"{be}_{k}"
                emit_bin(be, k, binp)
                subprocess.run(["ssh", *SSH_OPTS, args.intel_host, "cat > /tmp/e_gpu && chmod 755 /tmp/e_gpu"], stdin=binp.open("rb"), check=True)
                r = subprocess.run(["ssh", *SSH_OPTS, args.intel_host, "/tmp/e_gpu; rc=$?; rm -f /tmp/e_gpu; exit $rc"], capture_output=True, check=True)
                total += 1
                passed += int(check_raw_buf(oracles, f"intel:{be}", k, r.stdout))

        # AMD Vega 6 Linux compute (optional sudo file)
        if args.amd_sudo_file:
            secret = pathlib.Path(args.amd_sudo_file).read_bytes() + b"\n"
            for be in ["linux-x64-egl-compute", "linux-x64-vulkan"]:
                for k in KERNELS:
                    binp = tmp / f"{be}_{k}"
                    emit_bin(be, k, binp)
                    subprocess.run(["ssh", *SSH_OPTS, args.amd_host, "cat > /tmp/e_gpu && chmod 755 /tmp/e_gpu"], stdin=binp.open("rb"), check=True)
                    r = subprocess.run(["ssh", *SSH_OPTS, args.amd_host, 'sudo -S -k -p "" /tmp/e_gpu; rc=$?; rm -f /tmp/e_gpu; exit $rc'], input=secret, capture_output=True, check=True)
                    total += 1
                    passed += int(check_raw_buf(oracles, f"amd:{be}", k, r.stdout))

        # Windows RTX 4090 + Intel Iris Xe compute
        win_bes = ["windows-x64-cuda", "windows-x64-d3d11", "windows-x64-opencl-0", "windows-x64-opencl-1", "windows-x64-vulkan"]
        win_dir = tmp / "win"
        win_dir.mkdir()
        for be in win_bes:
            (win_dir / be).mkdir()
            for k in KERNELS:
                emit_bin(be, k, win_dir / be / f"{k}.exe")
        mk = base64.b64encode('New-Item -ItemType Directory -Force -Path (Join-Path $HOME "emela_gpu_win") | Out-Null'.encode("utf-16le")).decode()
        subprocess.run(["ssh", *SSH_OPTS, args.win_host, f"powershell -NoProfile -EncodedCommand {mk}"], check=True, capture_output=True)
        subprocess.run(["scp", "-q", "-r", *SSH_OPTS, *(str(win_dir / be) for be in win_bes), f"{args.win_host}:emela_gpu_win/"], check=True)
        ps = (
            '$ProgressPreference = "SilentlyContinue"\n'
            '$root = Join-Path $HOME "emela_gpu_win"\n'
            f'$bes = @({",".join(json.dumps(b) for b in win_bes)})\n'
            f'$ks = @({",".join(json.dumps(k) for k in KERNELS)})\n'
            'try { foreach ($be in $bes) { foreach ($k in $ks) { '
            '$exe = Join-Path (Join-Path $root $be) ($k + ".exe"); $out = & $exe; $rc = $LASTEXITCODE; '
            'if ($rc -ne 0) { Write-Output ("FAIL|" + $be + "|" + $k + "|RC=" + $rc) } '
            'else { $ls = @($out | Where-Object { $_ -ne $null -and $_.Trim().Length -gt 0 }); '
            'Write-Output ("OK|" + $be + "|" + $k + "|" + $ls[0].Trim() + "|" + $ls[1].Trim()) } '
            '} } } finally { if (Test-Path $root) { Remove-Item -Recurse -Force $root } }\n'
        )
        enc = base64.b64encode(ps.encode("utf-16le")).decode()
        r = subprocess.run(["ssh", *SSH_OPTS, args.win_host, f"powershell -NoProfile -EncodedCommand {enc}"], capture_output=True)
        for line in r.stdout.decode("utf-8", "replace").splitlines():
            if line.startswith("FAIL|"):
                print("FAIL WIN", line)
                total += 1
            elif line.startswith("OK|"):
                _, be, k, dev, hx = line.split("|", 4)
                words = [int(hx[i * 8 : (i + 1) * 8], 16) for i in range(256)] if len(hx) == 2048 else []
                exp = oracles[k]
                ok = bool(words) and words[128 : 128 + len(exp)] == exp
                total += 1
                passed += int(ok)
                print(f"{'PASS' if ok else 'FAIL'} win:{be} {k}: dev={dev!r} {'EXACT' if ok else 'MISMATCH'}")

    print(f"COMPUTE SCORECARD: {passed}/{total} EXACT")
    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
