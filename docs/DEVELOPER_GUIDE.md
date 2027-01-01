# PRISM 5-Language Developer SDK Guide (v1.1.0)

Ready-to-use distributable libraries for **C++**, **Rust**, **Java (Kotlin)**, **C# (.NET)**, and **Python** are published with every GitHub Release (`https://github.com/MinaryHub/PRISM/releases`).

---

## 1. C++17 & C Library (`prism-cpp-1.1.0-<os>.{tar.gz,zip}`)

### Files Included
- `include/prism.hpp` — Modern C++17 RAII wrapper (`prism::compress`, `prism::decompress`, `prism::decompress_string`, `prism::Error`)
- `include/prism.h` — Panic-safe C ABI (`prism_compress`, `prism_decompress`, `prism_uncompressed_size`, `prism_compress_bound`)
- `lib/libprism_codec.{so,dylib,a}` or `lib/prism_codec.{dll,dll.lib,lib}` — Prebuilt native shared & static libraries
- `cmake/PrismCodecConfig.cmake` — Imported CMake target `Prism::PrismCodec`

### CMake Integration
```cmake
list(APPEND CMAKE_PREFIX_PATH "/path/to/prism-cpp-1.1.0-linux-x86_64/cmake")
find_package(PrismCodec REQUIRED)
add_executable(my_app main.cpp)
target_link_libraries(my_app PRIVATE Prism::PrismCodec)
```

### Direct `g++` Build (Linux)
```bash
g++ -std=c++17 -O2 examples/cpp_example.cpp -Iinclude -Llib -lprism_codec \
    -Wl,-rpath,"$PWD/lib" -o prism_cpp_example
./prism_cpp_example
```

---

## 2. Rust Crate (`prism-codec-1.1.0.crate` / Git Tag)

### Cargo Dependency
```toml
[dependencies]
prism-codec = { git = "https://github.com/MinaryHub/PRISM", tag = "v1.1.0" }
```
For air-gapped / offline builds, extract `prism-codec-1.1.0.crate` (`tar -xzf prism-codec-1.1.0.crate`) and reference it via `path = "..."`.

### API Summary
- `prism_codec::compress(input: &[u8], opts: &CompressOptions) -> Vec<u8>`
- `prism_codec::decompress(data: &[u8]) -> Result<Vec<u8>>`
- `prism_codec::compress_stream<R: Read, W: Write>(...) -> Result<(u64, u64)>`
- `prism_codec::decompress_stream<R: Read, W: Write>(...) -> Result<u64>`
- `prism_codec::inspect(data: &[u8]) -> Result<FrameStats>`

---

## 3. Java & Kotlin Universal JAR (`prism-codec-1.1.0.jar`)

A **single universal JAR** (Java 8+ bytecode) with embedded JNI binaries for **Linux x86_64, Windows x86_64, macOS Apple Silicon, and macOS Intel**. No `-Djava.library.path` or external JNI libraries required!

### Usage (Java / Kotlin)
```java
import com.minaryhub.prism.Prism;
import com.minaryhub.prism.PrismException;

byte[] compressed = Prism.compress(rawBytes, Prism.LEVEL_BALANCED);
long origSize     = Prism.uncompressedSize(compressed);
byte[] restored   = Prism.decompress(compressed);

// UTF-8 String & File helpers
byte[] sComp      = Prism.compressString("안녕하세요 PRISM", Prism.LEVEL_ULTRA);
String sRestored  = Prism.decompressString(sComp);
```

### Compile & Run
```bash
javac -cp prism-codec-1.1.0.jar examples/JavaExample.java -d /tmp
java  -cp /tmp:prism-codec-1.1.0.jar JavaExample
```
*(Optional override: set `-Dprism.library.path=/path/to/libprism_codec.so` or `PRISM_LIB_PATH`.)*

---

## 4. C# / .NET NuGet Package (`MinaryHub.Prism.1.1.0.nupkg` & `prism-csharp-1.1.0.zip`)

Targets `.NET 8.0+` and bundles `runtimes/{win-x64,linux-x64,osx-arm64,osx-x64}/native/` with automatic `NativeLibrary` resolution.

### Install from Local NuGet Package
```bash
# Place MinaryHub.Prism.1.1.0.nupkg in ./local-nuget
dotnet add package MinaryHub.Prism --version 1.1.0 --source ./local-nuget
```
Or unzip `prism-csharp-1.1.0.zip` and directly reference `MinaryHub.Prism.dll` (keeping `runtimes/` next to it).

### Usage
```csharp
using MinaryHub.Prism;

byte[] comp = PrismCodec.Compress(rawBytes, PrismLevel.Balanced);
long orig   = PrismCodec.GetUncompressedSize(comp);
byte[] raw  = PrismCodec.Decompress(comp);

byte[] sComp = PrismCodec.CompressString("한글 무손실 압축", PrismLevel.Ultra);
string sRaw  = PrismCodec.DecompressString(sComp);
```

---

## 5. Python Universal Wheel (`prism_codec-1.1.0-py3-none-any.whl`)

Zero third-party Python dependencies (`ctypes` only). Bundles native binaries for Linux x86_64, Windows x86_64, macOS arm64, and macOS x86_64 inside `prism/_native/`.

### Install & Run
```bash
pip install prism_codec-1.1.0-py3-none-any.whl
```
```python
import prism

print("Native version:", prism.version())
comp = prism.compress(b"hello world " * 500, level=prism.LEVEL_BALANCED)
raw  = prism.decompress(comp)

# UTF-8 string & file helpers
s_comp = prism.compress_str("한글 UTF-8 무손실 테스트", level=prism.LEVEL_ULTRA)
s_raw  = prism.decompress_str(s_comp)
prism.compress_file("input.csv", "input.prsm", level=3)
prism.decompress_file("input.prsm", "restored.csv")
```

---

## 6. CLI Tool (`prism`) & Demo (`prism-demo`)

```bash
prism compress   <input|-> <output|-> [-1|-3|-9] [--block-kb <KB>] [--threads <N>]
prism decompress <input.prsm|-> <output|->
prism inspect    <input.prsm> [--json]
prism verify     <input> [-1|-3|-9]
prism bench      <input>
prism-demo       [optional-file]
```
