#!/usr/bin/env python3
"""
Builds Universal Fat-Native Java JAR (`prism-codec-<ver>.jar`) and Sources JAR
(`prism-codec-<ver>-sources.jar`) compiled with `javac --release 8`.

Usage:
    python3 scripts/build_java_jar.py --version 1.1.0 --native-dir <dir> --out-dir dist
"""

from __future__ import annotations

import argparse
import os
import subprocess
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JAVA_SRC = ROOT / "bindings" / "java" / "src" / "main" / "java"

# Maps expected platform subdirectories -> (jar_platform_dir, native_filename)
NATIVE_MAP = {
    "linux-x86_64": ("linux-x86_64", "libprism_codec.so"),
    "linux-aarch64": ("linux-aarch64", "libprism_codec.so"),
    "macos-arm64": ("macos-aarch64", "libprism_codec.dylib"),
    "macos-aarch64": ("macos-aarch64", "libprism_codec.dylib"),
    "macos-x86_64": ("macos-x86_64", "libprism_codec.dylib"),
    "windows-x86_64": ("windows-x86_64", "prism_codec.dll"),
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--native-dir", required=True, help="Directory with <platform>/<lib> or single libprism_codec.so")
    parser.add_argument("--out-dir", default=str(ROOT / "dist"))
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    native_dir = Path(args.native_dir)

    java_files = sorted(str(p) for p in JAVA_SRC.rglob("*.java"))
    assert java_files, f"No Java sources found under {JAVA_SRC}"

    with tempfile.TemporaryDirectory() as tmp:
        classes_dir = Path(tmp) / "classes"
        classes_dir.mkdir()
        subprocess.run(
            ["javac", "--release", "8", "-d", str(classes_dir), *java_files],
            check=True,
        )

        jar_path = out_dir / f"prism-codec-{args.version}.jar"
        manifest = (
            "Manifest-Version: 1.0\r\n"
            f"Implementation-Title: prism-codec\r\n"
            f"Implementation-Version: {args.version}\r\n"
            "Implementation-Vendor: MinaryHub\r\n"
            "Automatic-Module-Name: com.minaryhub.prism\r\n"
            "\r\n"
        )

        embedded: list[str] = []
        with zipfile.ZipFile(jar_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            zf.writestr("META-INF/MANIFEST.MF", manifest)
            for lic in ("LICENSE-MIT", "LICENSE-APACHE"):
                lp = ROOT / lic
                if lp.is_file():
                    zf.write(lp, f"META-INF/{lic}")

            for cls in sorted(classes_dir.rglob("*.class")):
                zf.write(cls, cls.relative_to(classes_dir).as_posix())

            # Embed multi-OS native binaries
            seen_jar_paths: set[str] = set()
            for sub, (jar_plat, lib_name) in NATIVE_MAP.items():
                cand = native_dir / sub / lib_name
                jar_entry = f"native/{jar_plat}/{lib_name}"
                if cand.is_file() and jar_entry not in seen_jar_paths:
                    zf.write(cand, jar_entry)
                    seen_jar_paths.add(jar_entry)
                    embedded.append(jar_entry)

            # Fallback: single local target/release directory
            if not embedded:
                for jar_plat, lib_name in [
                    ("linux-x86_64", "libprism_codec.so"),
                    ("macos-aarch64", "libprism_codec.dylib"),
                    ("windows-x86_64", "prism_codec.dll"),
                ]:
                    cand = native_dir / lib_name
                    if cand.is_file():
                        jar_entry = f"native/{jar_plat}/{lib_name}"
                        zf.write(cand, jar_entry)
                        embedded.append(jar_entry)

        # Sources JAR
        src_jar = out_dir / f"prism-codec-{args.version}-sources.jar"
        with zipfile.ZipFile(src_jar, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            zf.writestr("META-INF/MANIFEST.MF", manifest)
            for src_file in sorted(JAVA_SRC.rglob("*.java")):
                zf.write(src_file, src_file.relative_to(JAVA_SRC).as_posix())

        print(f"Built {jar_path} ({jar_path.stat().st_size:,} B) with embedded natives: {embedded}")
        print(f"Built {src_jar} ({src_jar.stat().st_size:,} B)")


if __name__ == "__main__":
    main()
