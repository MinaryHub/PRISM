#!/usr/bin/env python3
"""
PRISM Python SDK Example (v1.0.0)
=================================
Compresses all sample files in `examples/sample_data/` using the zero-dependency
Python SDK (`bindings/python/prism.py`), verifies 100% SHA-256 bit-exact restoration,
and demonstrates 1-bit corruption detection.

Run with:
    python3 examples/python_example.py
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bindings" / "python"))

import prism  # noqa: E402


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    print(f"=== PRISM Python SDK Example (native libprism_codec v{prism.version()}) ===\n")
    sample_dir = ROOT / "examples" / "sample_data"
    files = sorted(sample_dir.glob("*"))
    if not files:
        raise FileNotFoundError(f"No sample files found in {sample_dir}")

    print(f"{'Sample File':<24} {'Raw (B)':>9} {'PRISM -1':>10} {'PRISM -3':>10} {'PRISM -9':>10} {'Best Ratio':>11}  SHA-256")
    print("-" * 88)

    for path in files:
        raw = path.read_bytes()
        orig_hash = sha256(raw)
        sizes = {}
        for lvl in (prism.LEVEL_FAST, prism.LEVEL_BALANCED, prism.LEVEL_ULTRA):
            comp = prism.compress(raw, level=lvl)
            assert prism.uncompressed_size(comp) == len(raw)
            restored = prism.decompress(comp)
            assert sha256(restored) == orig_hash, f"SHA-256 mismatch on {path.name} level {lvl}"
            sizes[lvl] = len(comp)

        best_sz = min(sizes.values())
        best_ratio = len(raw) / best_sz
        print(
            f"{path.name:<24} {len(raw):>9,} {sizes[1]:>10,} {sizes[3]:>10,} {sizes[9]:>10,} "
            f"{best_ratio:>10.2f}x  OK"
        )

    # Demonstrate 1-bit tamper detection
    sample = (sample_dir / "sample_sensors.csv").read_bytes()
    comp = bytearray(prism.compress(sample, level=prism.LEVEL_BALANCED))
    comp[len(comp) // 2] ^= 0x01
    try:
        prism.decompress(bytes(comp))
        raise AssertionError("Tampered stream should have raised PrismError!")
    except prism.PrismError as exc:
        print(f"\nTamper check PASSED — flipped 1 bit caught automatically: {exc}")


if __name__ == "__main__":
    main()
