# PRISM Architecture, Mathematical Formulation & `.prsm` v2 Binary Specification

## 1. Three-Pillar Hybrid Architecture

PRISM departs from flat 1D byte-stream compressors by executing three tightly coupled stages per independent block:

### Pillar 1 — ASTD v2 (Adaptive Structural Tensor/Stream Decomposition)
Every structural transform $T: \{0,1\}^* \to \mathcal{S}_1 \times \cdots \times \mathcal{S}_m$ is strictly **100% bijective**:
- **`SkeletonColumnar` (`id = 1`)**: Extracts repeating JSON/NDJSON/`key=value` syntax skeletons once (up to 8 templates per block) and transposes dynamic slot values into homogeneous columns.
- **`RecordColumnar` (`id = 2`)**: Unquoted-delimiter-aware (`","`, `"\t"`, `"|"`, `";"`, `" "` with `[...]` bracket protection) line/column transposition with automatic CSV header-row isolation and lossless exception stream.
- **Shared Relational Column Encoders**:
  - `ColIntDelta1/2`, `ColDecDelta1/2` (canonical `i64` & fixed-decimal scaled `1..=8` with explicit byte-for-byte format round-trip verification)
  - `ColIntKeyDelta`, `ColDecKeyDelta` (relational per-group-key 1st/2nd-order delta driven by an automatically discovered key column such as `device_id`)
  - `ColIntPeriodDelta`, `ColDecPeriodDelta` (stride-$p$ periodic delta for $p \in \{2..16\}$)
  - `ColCategoricalDict`, `ColFrontCodedLCP`, `ColFrontBack` (simultaneous LCP + LCS), `ColSubSplit` (1-level recursive sub-delimiter decomposition for IPv4, timestamps, URLs)
- **`LexDict` (`id = 3`)**: Dynamic 250-token lexical/indentation/UTF-8 word dictionary compaction using the block's rarest byte as escape code.
- **`BwtMtf` (`id = 13`)**: Sentinel Burrows-Wheeler Transform (7-symbol `u64` initial packing + bucket-only prefix doubling) followed by Move-To-Front coding.
- **`Float32Pred1/4` (`id = 14, 15`)**: Bijective IEEE-754 total-order integer mapping ($u \mapsto \neg u$ if sign bit set, else $u \oplus 2^{31}$, bit-exact for `-0.0` and `NaN`) + per-channel 1st/2nd-order wrapping delta + 32-bit ZigZag + 4 byte-significance lanes.
- **`ByteShuffle` / `StrideDelta` (`id = 4..9, 11..12`)**: Byte-significance lane transposition for strides $S \in \{2,4,8,16\}$.
- **Extended `X86Bcj` (`id = 10`)**: Non-overlapping relative-to-absolute conversion of x86-64 `0xE8` (CALL), `0xE9` (JMP), and `0x0F 0x80..=0x8F` (Jcc) 32-bit displacements.

### Pillar 2 — Dual Entropy & Prediction Backends
1. **`LZ-rANS` v2 (`backend = 1`)**:
   - 64K 4-byte hash chains + 32K close-range 3-byte hash (`off <= 2048`), 4-slot LRU repeat offsets, 1-step lazy match, match-mismatch XOR literal conditioning, Log2 bit-packed extra offset bits, and context-clustered 4-class literals fed into a 64-bit rANS coder ($L = 2^{31}$, $M = 2^{14}$).
2. **`CM-ARC` v2 (`backend = 2` Lite / `3` Ultra)**:
   - Mixes up to **10 complementary predictors** (`Order-0, 1, 2, 3, 4, 6, 8`, Rolling Word-Stem, Line-Col/Indent, and 2-Way Associative 4B/8B `MatchModel`) using 8-bit tagged hash entries (`(tag8 << 8) | state8`) and block-proportional table sizing.
   - Predictions $p_i \in [1, 4095]$ are stretched into log-odds space $x_i = \operatorname{stretch}(p_i)$, combined by context-indexed online logistic regression with adaptive integer SGD learning rates ($\eta \in \{14, 10, 6\}$), refined by 1- or 2-stage interpolated APM, and coded by a 32-bit carryless closed-interval binary arithmetic coder:
     $$x_{\text{mid}} = x_1 + \left\lfloor \frac{(x_2 - x_1)\cdot p}{4096} \right\rfloor$$

### Pillar 3 — Regime-Change Splitter & MDL Multi-Core Tournament
- An 8 KiB sliding window detects transitions between text, binary, and strong-stride regimes, cutting blocks cleanly at regime boundaries.
- Each block independently minimizes exact output length across candidate `(TransformId, BackendId)` pairs and falls back to `RawPassthrough` (`backend = 0`) if incompressible.

---

## 2. `.prsm` v2 Binary Container Format

All multi-byte integers are **little-endian**.

### Frame Header (26 bytes)
| Offset | Size | Field | Description |
|---:|---:|---|---|
| `0` | 4 | `magic` | ASCII `"PRSM"` (`0x50 0x52 0x53 0x4D`) |
| `4` | 1 | `version` | Format version (`2`) |
| `5` | 1 | `level_flags` | Low 7 bits = level (`1..=9`), Bit 7 (`0x80`) = `FLAG_STREAMING` |
| `6` | 8 | `orig_size` | Original uncompressed size (`0` in streaming mode) |
| `14` | 4 | `block_count` | Number of blocks (`0` in streaming mode) |
| `18` | 8 | `frame_hash` | 64-bit integrity hash of uncompressed data (`0` in streaming mode) |

### Block Record (`16 + comp_len` bytes)
| Offset | Size | Field | Description |
|---:|---:|---|---|
| `0` | 4 | `raw_len` | Uncompressed block size (`0` = streaming EOF sentinel) |
| `4` | 4 | `comp_len` | Compressed payload size in bytes |
| `8` | 1 | `transform_id` | `TransformId` (`0..=15`) |
| `9` | 1 | `backend_id` | `0=RawPassthrough`, `1=LzRans`, `2=CmArcLite`, `3=CmArcUltra` |
| `10` | 2 | `stream_count` | Sub-stream count (telemetry) |
| `12` | 4 | `crc32` | IEEE 802.3 CRC32 of raw uncompressed block bytes |
| `16` | `comp_len` | `payload` | Encoded bitstream |

### Streaming Trailer (only when `FLAG_STREAMING` is set, 16 bytes)
- `0..4`: `0u32` (EOF sentinel)
- `4..12`: `total_orig_size: u64`
- `12..16`: `rolling_crc32: u32`
