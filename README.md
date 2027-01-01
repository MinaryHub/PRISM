# PRISM v1.0.0 — 똑똑하게 정리해서 더 작게 줄여주는 차세대 무손실 압축 엔진 & SDK

> **Predictive Structural & Multi-Context Mixing Lossless Compression Engine**
> 순수 Rust 코어 (외부 의존성 0개) · **Rust / C·C++ FFI / Python SDK** · CLI (`prism`) · 인터랙티브 데모 (`prism-demo`, 브라우저 체험실)

[![Version](https://img.shields.io/badge/version-v1.0.0-blue)](https://github.com/MinaryHub/PRISM/releases/tag/v1.0.0)
[![License](https://img.shields.io/badge/license-MIT%20%2F%20Apache--2.0-green)](LICENSE-MIT)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)](#)

---

## 쉬운 말로 보는 PRISM (30초 소개)

**PRISM**은 사진 화질이 깨지는 압축이 아니라, **글자·숫자·데이터가 단 1비트도 틀리지 않고 100% 원본 그대로 돌아오면서도** 기존 압축 프로그램(`ZIP/gzip`, `zstd`, `brotli`, `xz`)보다 훨씬 작게 줄여주는 무손실 압축 앱이자 개발자 라이브러리입니다.

1. **여행 가방 싸듯 종류별로 먼저 분류해요**: 표(CSV)·JSON·로그 파일에서 날짜는 날짜끼리, 숫자는 숫자끼리, 문자는 문자끼리 모으고, 변하는 센서 숫자는 전체 대신 **이전 값과의 변화량(`+0.02`)**만 적습니다. 한 파일에 숫자 데이터와 실행 코드가 섞여 있으면 경계선도 알아서 나눕니다.
2. **스마트폰 자동완성처럼 다음 내용을 예측해요**: 10개의 작은 예측 모델이 앞뒤 문맥·단어·들여쓰기 패턴을 보고 다음에 올 내용을 미리 맞혀, 꼭 필요한 최소 비트만 기록합니다.
3. **제일 작은 상자만 고르고, 이중으로 안전 검사해요**: 여러 압축 방식 중 **가장 작아진 결과만 채택**하고, 이미 압축된 영상·난수 파일은 그대로 통과시켜 용량이 커지는 일을 막습니다. 복원 시 CRC32 + 64-bit 해시로 1비트 손상도 즉시 차단합니다.

> 더 친절한 일상 비유와 FAQ는 **[쉬운 사용자 설명서 (`docs/USER_GUIDE_KO.md`)](docs/USER_GUIDE_KO.md)** 에서 확인하세요.

---

## 실측 벤치마크 (7종 코퍼스 · SHA-256 100% 무손실 검증)

| 데이터셋 | 원본 크기 | `gzip -9` | `zstd -19` | `brotli -11` | `xz -9` | **PRISM -1** | **PRISM -3** | **PRISM -9** | 쉽게 보면? |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| IoT 센서 표 (`CSV`) | 267.8 KB | 45.3 KB | 36.4 KB | 30.5 KB | 28.6 KB | 7.0 KB | 6.7 KB | **6.7 KB** | 원본의 **약 41분의 1** (`xz`보다 4.3배 작음) |
| 웹·앱 기록 (`JSON`) | 296.0 KB | 32.3 KB | 25.3 KB | 23.2 KB | 25.5 KB | 11.6 KB | 8.7 KB | **8.7 KB** | 원본의 **약 35분의 1** |
| 서버 접속 로그 (`Log`) | 236.9 KB | 24.2 KB | 21.4 KB | 20.3 KB | 20.5 KB | 14.5 KB | 11.7 KB | **11.5 KB** | 원본의 **약 21분의 1** |
| 한글+영문 문서 (`MD`) | 64.1 KB | 3.5 KB | 2.9 KB | 2.6 KB | 2.9 KB | 3.6 KB | 2.5 KB | **2.3 KB** | 원본의 **약 28분의 1** |
| Rust+Python 소스코드 | 278.3 KB | 65.0 KB | 57.4 KB | 54.7 KB | 56.0 KB | 62.0 KB | 49.0 KB | **47.3 KB** | `brotli -11` 대비 **-13.4%** |
| Float32 텐서 + ELF | 234.4 KB | 186.8 KB | 183.9 KB | 179.2 KB | 142.6 KB | 103.3 KB | **97.3 KB** | 97.3 KB | 구간 자동 분리, `xz` 대비 **-31.8%** |
| **6종 전체 합계** | **1,410.6 KB** | **357.1 KB** | **327.3 KB** | **310.5 KB** | **276.3 KB** | **201.9 KB** | **175.9 KB** | **173.8 KB** | **평균 8.11배 (`0.986 bpb`), `gzip`의 절반 이하** |
| 난수 대조군 (비압축성) | 180.0 KB | +66 B | +15 B | +5 B | +72 B | **+42 B** | **+42 B** | **+42 B** | `RawPassthrough` 팽창 차단 |

---

## 포함된 구성품 (릴리즈 `v1.0.0`)

| 구분 | 경로 | 설명 |
|---|---|---|
| **Rust 라이브러리** | `src/lib.rs` (`prism_codec`) | 인메모리(`compress`/`decompress`), 제한 메모리 스트리밍(`compress_stream`/`decompress_stream`), 프레임 검사(`inspect`) |
| **C / C++ 네이티브 SDK** | `include/prism.h`, `libprism_codec.{so,dylib,dll,a}` | 패닉 안전(`catch_unwind`) C ABI 공유·정적 라이브러리 |
| **Python SDK** | `bindings/python/prism.py` | 추가 패키지 설치 없는 순수 `ctypes` 래퍼 (`compress`, `decompress`, `compress_file`) |
| **CLI 실행 파일** | `prism` (`src/main.rs`) | 파일 압축·복원·구조 검사·무결성 검증·벤치마크 + 표준 입출력 파이프(`-`) |
| **데모 프로그램 2종** | `prism-demo`, `demo/prism_interactive_lab.html` | 터미널 실시간 쇼케이스 & 오프라인 브라우저 구조 분해 체험실 |
| **예제 코드 & 샘플 파일** | `examples/`, `examples/sample_data/` | Rust 2종, C 1종, Python 1종 + CSV/JSON/Log/Markdown 샘플 데이터 4종 |
| **상세 문서** | `docs/` | 쉬운 사용자 가이드, 개발자 API 레퍼런스, 알고리즘 및 `.prsm` 바이너리 명세서 |

---

## 빠른 시작 (Quickstart)

### 1. 빌드 및 데모 바로 실행해 보기
```bash
git clone https://github.com/MinaryHub/PRISM.git
cd PRISM
cargo build --release

# 터미널 인터랙티브 데모 실행 (4종 데이터 + 1비트 변조 탐지 시연)
./target/release/prism-demo

# 파일 압축 (-1 빠름 / -3 균형 추천 / -9 최대 압축) 및 복원
./target/release/prism compress examples/sample_data/sample_sensors.csv out.prsm -3
./target/release/prism inspect out.prsm
./target/release/prism decompress out.prsm restored.csv

# 브라우저 체험실 열기 (오프라인 동작)
# demo/prism_interactive_lab.html 파일을 브라우저에서 열기
```

### 2. Rust 개발자
```toml
[dependencies]
prism-codec = { git = "https://github.com/MinaryHub/PRISM", tag = "v1.0.0" }
```
```rust
use prism_codec::{compress, decompress, CompressOptions};

let compressed = compress(raw_bytes, &CompressOptions::with_level(3));
let restored = decompress(&compressed)?;
assert_eq!(restored, raw_bytes);
```
- 예제 실행: `cargo run --release --example basic_memory` / `cargo run --release --example streaming_io`

### 3. C / C++ 개발자
```c
#include "prism.h"

size_t cap = prism_compress_bound(raw_len);
prism_ssize_t clen = prism_compress(raw, raw_len, dst, cap, PRISM_LEVEL_BALANCED);
int64_t orig = prism_uncompressed_size(dst, (size_t)clen);
prism_ssize_t dlen = prism_decompress(dst, (size_t)clen, restored, (size_t)orig);
```
- 컴파일 및 실행:
```bash
gcc -O2 examples/c_example.c -Iinclude -Ltarget/release -lprism_codec \
    -Wl,-rpath,'$ORIGIN/../target/release' -lm -lpthread -ldl -o /tmp/prism_c_example
/tmp/prism_c_example
```

### 4. Python 개발자
```python
import sys
sys.path.insert(0, "bindings/python")
import prism

comp = prism.compress(b'{"id":1,"val":23.45}\n' * 200, level=3)
raw = prism.decompress(comp)
```
- 예제 실행: `python3 examples/python_example.py`

---

## 문서 바로가기
- [쉬운 사용자 설명서 (`docs/USER_GUIDE_KO.md`)](docs/USER_GUIDE_KO.md)
- [개발자 SDK 가이드 — Rust · C/C++ · Python · CLI (`docs/DEVELOPER_GUIDE.md`)](docs/DEVELOPER_GUIDE.md)
- [알고리즘 수학적 원리 & `.prsm` v2 포맷 명세 (`docs/ALGORITHM_AND_FORMAT.md`)](docs/ALGORITHM_AND_FORMAT.md)
- [변경 이력 (`CHANGELOG.md`)](CHANGELOG.md)

## 라이선스
Dual-licensed under **[MIT](LICENSE-MIT)** or **[Apache-2.0](LICENSE-APACHE)** at your option.
