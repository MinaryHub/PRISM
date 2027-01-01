# Changelog

All notable changes to **PRISM** are documented in this file.

## [1.1.0] - 2027-01-01
### Added
- **5-Language Ready-to-Use Distributable Libraries**:
  - **C++17**: Header-only `include/prism.hpp` + CMake package `cmake/PrismCodecConfig.cmake` (`Prism::PrismCodec`) + prebuilt multi-OS packages `prism-cpp-1.1.0-<os>.{tar.gz,zip}` + `examples/cpp_example.cpp`.
  - **Java / Kotlin**: Pure-Rust zero-dependency JNI bridge (`src/jni_bridge.rs`) + universal multi-OS JAR (`prism-codec-1.1.0.jar`, `prism-codec-1.1.0-sources.jar`, Java 8+ bytecode) with embedded Linux/macOS/Windows natives + `examples/JavaExample.java`.
  - **C# / .NET**: Multi-OS NuGet package `MinaryHub.Prism.1.1.0.nupkg` & `prism-csharp-1.1.0.zip` (`.NET 8.0`, XML docs, automatic `NativeLibrary` resolver) + `examples/csharp/`.
  - **Python**: Universal multi-OS PEP 427 Wheel `prism_codec-1.1.0-py3-none-any.whl` bundling native binaries in `prism/_native/` + PEP 561 `py.typed` + `compress_str`/`decompress_str`.
  - **Rust**: Packaged `prism-codec-1.1.0.crate` + Git tag `v1.1.0`.
- Automated 5-language CI verification and multi-OS library release pipeline in `.github/workflows/{ci.yml,release.yml}`.

## [1.0.0] - 2027-01-01
### Added
- Official Developer SDKs (Rust crate, C FFI `prism.h`, Python ctypes wrapper), 4 sample datasets, `prism-demo`, offline browser lab (`demo/prism_interactive_lab.html`), plain-Korean guides, and multi-OS GitHub Release.

## [0.2.0] - 2026-12-31
### Added
- Relational key-grouped/periodic delta, Front-Back LCP+LCS, Sub-Split columns, CSV header isolation, Sentinel BWT+MTF, IEEE-754 `Float32Pred1/4`, extended `X86Bcj`, `LZ-rANS` v2, `CM-ARC` v2 (10 models, 8-bit tagged tables), regime-change block splitter, and bounded-RAM streaming I/O (**8.114x / 0.986 bpb**).

## [0.1.0] - 2026-12-31
### Added
- Initial pure-Rust implementation of PRISM (ASTD + LZ-rANS + CM-ARC + MDL block tournament).
