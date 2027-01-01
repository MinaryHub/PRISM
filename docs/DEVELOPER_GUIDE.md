# PRISM Developer SDK Guide (v1.0.0)

PRISM ships as a zero-dependency pure-Rust crate with first-class **Rust**, **C/C++ FFI**, **Python**, and **CLI Streaming** interfaces.

---

## 1. Rust Crate (`prism_codec`)

### Installation
```toml
[dependencies]
prism-codec = { git = "https://github.com/MinaryHub/PRISM", tag = "v1.0.0" }
```

### Core Functions
| Function | Signature | Purpose |
|---|---|---|
| `compress` | `fn compress(input: &[u8], opts: &CompressOptions) -> Vec<u8>` | Multi-core in-memory compression into `.prsm` v2 frame |
| `decompress` | `fn decompress(data: &[u8]) -> Result<Vec<u8>>` | Multi-core decompression with CRC32 + 64-bit hash verification |
| `compress_stream` | `fn compress_stream<R: Read, W: Write>(r: &mut R, w: &mut W, opts: &CompressOptions) -> Result<(u64, u64)>` | Bounded-RAM streaming compression (`FLAG_STREAMING`) |
| `decompress_stream` | `fn decompress_stream<R: Read, W: Write>(r: &mut R, w: &mut W) -> Result<u64>` | Bounded-RAM streaming decompression (handles standard & streaming frames) |
| `inspect` | `fn inspect(data: &[u8]) -> Result<FrameStats>` | Zero-decompression frame telemetry (winning transforms, backends, CRCs) |
| `split_into_blocks` | `fn split_into_blocks(input: &[u8], max_block_size: usize) -> Vec<&[u8]>` | Regime-change content block splitter |

### Configuration (`CompressOptions`)
```rust
use prism_codec::{CompressOptions, DEFAULT_BLOCK_SIZE};

let opts = CompressOptions {
    level: 3,                     // 1 (Fast), 3 (Balanced), 9 (Ultra)
    block_size: DEFAULT_BLOCK_SIZE, // 384 KiB default (min 4 KiB)
    threads: 0,                   // 0 = auto-detect logical CPU cores
};
```

See runnable examples:
- `examples/basic_memory.rs`
- `examples/streaming_io.rs`

---

## 2. C / C++ Native Library (`libprism_codec` + `include/prism.h`)

Building `cargo build --release` emits:
- Linux: `target/release/libprism_codec.so` (shared) and `target/release/libprism_codec.a` (static)
- macOS: `target/release/libprism_codec.dylib` and `target/release/libprism_codec.a`
- Windows: `target/release/prism_codec.dll` and `target/release/prism_codec.lib`

### C API Reference (`include/prism.h`)
```c
const char *prism_version(void);
size_t prism_compress_bound(size_t raw_len);

prism_ssize_t prism_compress(
    const uint8_t *src, size_t src_len,
    uint8_t *dst, size_t dst_cap,
    int level /* 1, 3, or 9 */
);

int64_t prism_uncompressed_size(const uint8_t *src, size_t src_len);

prism_ssize_t prism_decompress(
    const uint8_t *src, size_t src_len,
    uint8_t *dst, size_t dst_cap
);
```

### Error Codes
| Constant | Value | Meaning |
|---|---:|---|
| `PRISM_ERR_INVALID_ARG` | `-1` | Null pointer or invalid argument |
| `PRISM_ERR_BUFFER_TOO_SMALL` | `-2` | Output buffer `dst_cap` is smaller than required size |
| `PRISM_ERR_CORRUPT` | `-3` | Invalid magic, unsupported version, truncated or malformed bitstream |
| `PRISM_ERR_CHECKSUM` | `-4` | Block CRC32 or frame integrity hash mismatch (data corrupted/tampered) |
| `PRISM_ERR_INTERNAL` | `-99` | Unexpected internal error (panic safely caught at FFI boundary) |

### Linking Example (Linux)
```bash
gcc -O2 examples/c_example.c -Iinclude -Ltarget/release -lprism_codec \
    -Wl,-rpath,'$ORIGIN/../target/release' -lm -lpthread -ldl -o prism_c_example
./prism_c_example
```

---

## 3. Python SDK (`bindings/python/prism.py`)

Zero external Python dependencies (`ctypes` standard library only). Automatically searches `PRISM_LIB_PATH`, `./lib/`, and `target/release/` for `libprism_codec`.

```python
import prism

print("Native version:", prism.version())

comp = prism.compress(raw_bytes, level=prism.LEVEL_BALANCED)
orig_size = prism.uncompressed_size(comp)
restored = prism.decompress(comp)

# File helpers
raw_sz, comp_sz = prism.compress_file("input.csv", "input.prsm", level=3)
restored_sz = prism.decompress_file("input.prsm", "restored.csv")
```

Run `python3 examples/python_example.py` to test across all 4 sample datasets.

---

## 4. CLI Tool (`prism`) & Streaming Pipes

```bash
prism compress   <input|-> <output|-> [-1|-3|-9] [--block-kb <KB>] [--threads <N>]
prism decompress <input.prsm|-> <output|->
prism inspect    <input.prsm> [--json]
prism verify     <input> [-1|-3|-9]
prism bench      <input>
prism --version
```
