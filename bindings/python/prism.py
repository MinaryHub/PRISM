"""
PRISM Lossless Compression Engine — Zero-Dependency Python SDK (v1.0.0)
=======================================================================
Wraps native `libprism_codec` (`libprism_codec.so` / `.dylib` / `prism_codec.dll`) via `ctypes`.

Quickstart:
    import prism

    raw = b'{"ts":1,"val":42.5}\\n' * 200
    compressed = prism.compress(raw, level=3)
    restored = prism.decompress(compressed)
    assert restored == raw
"""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path
from typing import Union

__all__ = [
    "PrismError",
    "LEVEL_FAST",
    "LEVEL_BALANCED",
    "LEVEL_ULTRA",
    "version",
    "compress",
    "decompress",
    "uncompressed_size",
    "compress_file",
    "decompress_file",
]

LEVEL_FAST = 1
LEVEL_BALANCED = 3
LEVEL_ULTRA = 9

_ERR_MESSAGES = {
    -1: "Invalid argument (null pointer or invalid length)",
    -2: "Destination buffer too small",
    -3: "Corrupt or unsupported PRISM stream",
    -4: "Integrity checksum mismatch (data corrupted or tampered)",
    -99: "Internal PRISM codec error",
}


class PrismError(RuntimeError):
    """Raised when a PRISM native operation fails or detects data corruption."""

    def __init__(self, code: int, message: str | None = None) -> None:
        self.code = code
        msg = message or _ERR_MESSAGES.get(code, f"Unknown PRISM error ({code})")
        super().__init__(f"[PRISM error {code}] {msg}")


def _candidate_lib_names() -> list[str]:
    if sys.platform.startswith("win"):
        return ["prism_codec.dll", "libprism_codec.dll"]
    if sys.platform == "darwin":
        return ["libprism_codec.dylib"]
    return ["libprism_codec.so"]


def _find_library() -> Path:
    env_path = os.environ.get("PRISM_LIB_PATH")
    if env_path:
        p = Path(env_path)
        if p.is_file():
            return p

    here = Path(__file__).resolve().parent
    names = _candidate_lib_names()
    search_dirs = [
        here,
        here / "lib",
        here.parent / "lib",
        here.parent.parent / "lib",
        here.parent.parent / "target" / "release",
        here.parent.parent / "target" / "debug",
        Path.cwd(),
        Path.cwd() / "lib",
        Path.cwd() / "target" / "release",
    ]
    for d in search_dirs:
        for name in names:
            cand = d / name
            if cand.is_file():
                return cand

    raise FileNotFoundError(
        "Could not find native PRISM library (libprism_codec.so / .dylib / prism_codec.dll). "
        "Build with `cargo build --release` or set PRISM_LIB_PATH."
    )


_LIB: ctypes.CDLL | None = None


def _get_lib() -> ctypes.CDLL:
    global _LIB
    if _LIB is not None:
        return _LIB
    lib_path = _find_library()
    lib = ctypes.CDLL(str(lib_path))

    lib.prism_version.argtypes = []
    lib.prism_version.restype = ctypes.c_char_p

    lib.prism_compress_bound.argtypes = [ctypes.c_size_t]
    lib.prism_compress_bound.restype = ctypes.c_size_t

    lib.prism_compress.argtypes = [
        ctypes.c_void_p,
        ctypes.c_size_t,
        ctypes.c_void_p,
        ctypes.c_size_t,
        ctypes.c_int,
    ]
    lib.prism_compress.restype = ctypes.c_ssize_t

    lib.prism_uncompressed_size.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    lib.prism_uncompressed_size.restype = ctypes.c_int64

    lib.prism_decompress.argtypes = [
        ctypes.c_void_p,
        ctypes.c_size_t,
        ctypes.c_void_p,
        ctypes.c_size_t,
    ]
    lib.prism_decompress.restype = ctypes.c_ssize_t

    _LIB = lib
    return lib


def version() -> str:
    """Returns the native PRISM library version string (e.g. '1.0.0')."""
    raw = _get_lib().prism_version()
    return raw.decode("utf-8") if raw else "unknown"


def compress(data: Union[bytes, bytearray, memoryview], level: int = LEVEL_BALANCED) -> bytes:
    """Compresses raw bytes losslessly into a `.prsm` frame at `level` (1, 3, or 9)."""
    buf = bytes(data)
    lib = _get_lib()
    bound = lib.prism_compress_bound(len(buf))
    dst = ctypes.create_string_buffer(bound)
    src_ptr = ctypes.c_char_p(buf) if len(buf) > 0 else None
    n = lib.prism_compress(src_ptr, len(buf), dst, bound, int(level))
    if n < 0:
        raise PrismError(int(n))
    return dst.raw[:n]


def uncompressed_size(compressed: Union[bytes, bytearray, memoryview]) -> int:
    """Inspects a `.prsm` frame header and returns its exact uncompressed byte size."""
    buf = bytes(compressed)
    if not buf:
        raise PrismError(-1, "Empty compressed buffer")
    lib = _get_lib()
    sz = lib.prism_uncompressed_size(ctypes.c_char_p(buf), len(buf))
    if sz < 0:
        raise PrismError(int(sz))
    return int(sz)


def decompress(compressed: Union[bytes, bytearray, memoryview]) -> bytes:
    """Decompresses a `.prsm` frame and verifies CRC32 + frame integrity checksums."""
    buf = bytes(compressed)
    if not buf:
        raise PrismError(-1, "Empty compressed buffer")
    orig_len = uncompressed_size(buf)
    if orig_len == 0:
        return b""
    lib = _get_lib()
    dst = ctypes.create_string_buffer(orig_len)
    n = lib.prism_decompress(ctypes.c_char_p(buf), len(buf), dst, orig_len)
    if n < 0:
        raise PrismError(int(n))
    return dst.raw[:n]


def compress_file(
    src_path: Union[str, os.PathLike[str]],
    dst_path: Union[str, os.PathLike[str]],
    level: int = LEVEL_BALANCED,
) -> tuple[int, int]:
    """Compresses a file on disk to `.prsm` format. Returns `(raw_bytes, compressed_bytes)`."""
    raw = Path(src_path).read_bytes()
    comp = compress(raw, level=level)
    Path(dst_path).write_bytes(comp)
    return len(raw), len(comp)


def decompress_file(
    src_path: Union[str, os.PathLike[str]],
    dst_path: Union[str, os.PathLike[str]],
) -> int:
    """Decompresses a `.prsm` file on disk after integrity verification. Returns restored bytes."""
    comp = Path(src_path).read_bytes()
    restored = decompress(comp)
    Path(dst_path).write_bytes(restored)
    return len(restored)
