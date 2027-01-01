#!/usr/bin/env python3
"""
Pure-stdlib PEP 427 Universal Wheel builder for `prism-codec`.
Produces `dist/prism_codec-<ver>-py3-none-any.whl` bundling native binaries
for Linux x86_64, Windows x86_64, and macOS (Apple Silicon & Intel) under `prism/_native/`.

Usage:
    python3 scripts/build_python_wheel.py --version 1.1.0 --native-dir <dir> --out-dir dist
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG_SRC = ROOT / "bindings" / "python" / "prism"

NATIVE_MAP = {
    "linux-x86_64": ("linux-x86_64", "libprism_codec.so"),
    "linux-aarch64": ("linux-arm64", "libprism_codec.so"),
    "macos-arm64": ("macos-arm64", "libprism_codec.dylib"),
    "macos-aarch64": ("macos-arm64", "libprism_codec.dylib"),
    "macos-x86_64": ("macos-x86_64", "libprism_codec.dylib"),
    "windows-x86_64": ("windows-x86_64", "prism_codec.dll"),
}


def sha256_b64(data: bytes) -> str:
    digest = hashlib.sha256(data).digest()
    return "sha256=" + base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--native-dir", required=True)
    parser.add_argument("--out-dir", default=str(ROOT / "dist"))
    args = parser.parse_args()

    ver = args.version
    native_dir = Path(args.native_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    dist_info = f"prism_codec-{ver}.dist-info"
    whl_path = out_dir / f"prism_codec-{ver}-py3-none-any.whl"

    readme_text = (ROOT / "README.md").read_text(encoding="utf-8") if (ROOT / "README.md").is_file() else ""
    metadata = (
        "Metadata-Version: 2.1\n"
        "Name: prism-codec\n"
        f"Version: {ver}\n"
        "Summary: PRISM: Predictive Structural & Multi-Context Mixing 100% Lossless Compression Library\n"
        "Home-page: https://github.com/MinaryHub/PRISM\n"
        "Author: MinaryHub\n"
        "License: MIT OR Apache-2.0\n"
        "Requires-Python: >=3.9\n"
        "Description-Content-Type: text/markdown\n"
        "\n"
        f"{readme_text}\n"
    ).encode("utf-8")

    wheel_meta = (
        "Wheel-Version: 1.0\n"
        "Generator: prism-wheel-builder\n"
        "Root-Is-Purelib: true\n"
        "Tag: py3-none-any\n"
    ).encode("utf-8")

    records: list[tuple[str, str, str]] = []
    embedded: list[str] = []

    def add_bytes(zf: zipfile.ZipFile, arcname: str, data: bytes) -> None:
        zf.writestr(arcname, data)
        records.append((arcname, sha256_b64(data), str(len(data))))

    with zipfile.ZipFile(whl_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for src in sorted(PKG_SRC.rglob("*")):
            if src.is_file() and "__pycache__" not in src.parts:
                rel = src.relative_to(PKG_SRC).as_posix()
                add_bytes(zf, f"prism/{rel}", src.read_bytes())

        seen: set[str] = set()
        for sub, (whl_plat, lib_name) in NATIVE_MAP.items():
            cand = native_dir / sub / lib_name
            arc = f"prism/_native/{whl_plat}/{lib_name}"
            if cand.is_file() and arc not in seen:
                add_bytes(zf, arc, cand.read_bytes())
                seen.add(arc)
                embedded.append(arc)

        if not embedded:
            for whl_plat, lib_name in [
                ("linux-x86_64", "libprism_codec.so"),
                ("macos-arm64", "libprism_codec.dylib"),
                ("windows-x86_64", "prism_codec.dll"),
            ]:
                cand = native_dir / lib_name
                if cand.is_file():
                    arc = f"prism/_native/{whl_plat}/{lib_name}"
                    add_bytes(zf, arc, cand.read_bytes())
                    embedded.append(arc)

        add_bytes(zf, f"{dist_info}/METADATA", metadata)
        add_bytes(zf, f"{dist_info}/WHEEL", wheel_meta)
        for lic in ("LICENSE-MIT", "LICENSE-APACHE"):
            lp = ROOT / lic
            if lp.is_file():
                add_bytes(zf, f"{dist_info}/{lic}", lp.read_bytes())

        record_arc = f"{dist_info}/RECORD"
        rec_lines = [f"{p},{h},{s}\n" for p, h, s in records]
        rec_lines.append(f"{record_arc},,\n")
        zf.writestr(record_arc, "".join(rec_lines).encode("utf-8"))

    print(f"Built {whl_path} ({whl_path.stat().st_size:,} B) with embedded natives: {embedded}")


if __name__ == "__main__":
    main()
