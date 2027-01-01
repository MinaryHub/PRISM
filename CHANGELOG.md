# Changelog

All notable changes to **PRISM** are documented in this file.

## [1.0.0] - 2027-01-01
### Added
- **Official Developer SDKs**:
  - Panic-safe C/C++ ABI (`src/ffi.rs`, `include/prism.h`) compiled as both shared (`cdylib`) and static (`staticlib`) native libraries (`libprism_codec`).
  - Zero-dependency Python SDK (`bindings/python/prism.py`) with automatic shared library discovery and file/memory helpers.
  - Runnable developer examples for Rust (`examples/basic_memory.rs`, `examples/streaming_io.rs`), C (`examples/c_example.c`), and Python (`examples/python_example.py`) plus 4 realistic sample datasets (`examples/sample_data/`).
- **Demo Programs**:
  - Native interactive terminal showcase & file dissector binary `prism-demo` (`src/bin/prism_demo.rs`).
  - Standalone offline interactive browser lab (`demo/prism_interactive_lab.html`) with live structural decomposition playground and benchmark explorer.
- **Documentation & Automation**:
  - Plain-Korean user guide (`README.md`, `docs/USER_GUIDE_KO.md`), full multi-language developer reference (`docs/DEVELOPER_GUIDE.md`), and `.prsm` v2 binary specification (`docs/ALGORITHM_AND_FORMAT.md`).
  - Dual MIT / Apache-2.0 licenses and GitHub Actions CI + multi-platform Release workflows.

## [0.2.0] - 2026-12-31
### Added
- Relational key-grouped delta (`COL_INT/DEC_KEY_DELTA`), periodic stride delta, simultaneous front-back (LCP+LCS), recursive sub-column splitting, and automatic CSV header-row isolation.
- Sentinel BWT + Move-To-Front (`BwtMtf`), IEEE-754 total-order `Float32Pred1/4`, and extended `X86Bcj` (`0xE8`/`0xE9`/`0x0F 0x8x`).
- `LZ-rANS` v2 (3-byte close matches, log2 bit-packed offset slots, 4-class clustered literals).
- `CM-ARC` v2 (block-proportional table sizing, 8-bit tagged hash entries, 2-way associative 4B/8B `MatchModel`, 10 predictors, adaptive SGD learning rates).
- Heterogeneous 8 KiB regime-change block splitter and bounded-RAM streaming I/O (`compress_stream`, `decompress_stream`, CLI `-` stdin/stdout piping).
- Achieved **8.114x (`0.986 bpb`)** aggregate ratio across 6 compressible datasets (-19.0% vs v0.1.0, -37.1% vs `xz -9`).

## [0.1.0] - 2026-12-31
### Added
- Initial pure-Rust implementation of PRISM: ASTD (`SkeletonColumnar`, `RecordColumnar`, `LexDict`, `ByteShuffle`, `StrideDelta`, `X86Bcj`), 64-bit `LZ-rANS`, `CM-ARC` neural context mixer, multi-core MDL block tournament, CRC32 + 64-bit frame integrity, and `prism` CLI.
