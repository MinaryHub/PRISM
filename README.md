<p align="left">
  <img src="assets/icons/icon-128.png" alt="PRISM App Icon" width="88" height="88" />
</p>

# PRISM v1.1.0 — 5개 언어 개발자 라이브러리 & 차세대 무손실 압축 엔진

> **C++ · Rust · Java (Kotlin) · C# (.NET) · Python** — 바로 가져다 쓰는 단일 배포 라이브러리 파일 제공
> 외부 의존성 0개 · 원본 100% 비트 일치 무손실 복원 · 평균 8.11배 압축 (`0.986 bpb`)

[![Release](https://img.shields.io/badge/release-v1.1.0-blue)](https://github.com/MinaryHub/PRISM/releases/tag/v1.1.0)
[![Languages](https://img.shields.io/badge/SDK-C%2B%2B%20%7C%20Rust%20%7C%20Java%20%7C%20C%23%20%7C%20Python-brightgreen)](https://github.com/MinaryHub/PRISM/releases/tag/v1.1.0)
[![License](https://img.shields.io/badge/license-MIT%20%2F%20Apache--2.0-green)](LICENSE-MIT)

---

## 언어별 라이브러리 바로 다운로드 (`v1.1.0`)

[GitHub Releases (`v1.1.0`)](https://github.com/MinaryHub/PRISM/releases/tag/v1.1.0)에서 내 개발 언어에 맞는 **라이브러리 파일만 받아서 바로 프로젝트에 넣으면 됩니다.** (별도 Rust 빌드 불필요!)

| 언어 | 다운로드 파일 | 포함 내용 & 설치 방법 |
|---|---|---|
| **Python** | `prism_codec-1.1.0-py3-none-any.whl` | **만능 단일 Wheel** (Win/Mac/Linux 네이티브 내장) → `pip install prism_codec-1.1.0-py3-none-any.whl` |
| **Java / Kotlin** | `prism-codec-1.1.0.jar` (+ `-sources.jar`) | **만능 단일 JAR** (Java 8+, Win/Mac/Linux JNI 내장) → 클래스패스 추가만으로 즉시 실행 |
| **C# / .NET** | `MinaryHub.Prism.1.1.0.nupkg` / `prism-csharp-1.1.0.zip` | **만능 NuGet 패키지** (.NET 8+, Win/Mac/Linux 네이티브 내장) 또는 `.dll` 직접 참조 |
| **C++ / C** | `prism-cpp-1.1.0-{linux-x86_64,windows-x86_64,macos-arm64,macos-x86_64}.{tar.gz,zip}` | `prism.hpp`(C++17), `prism.h`(C), 공유·정적 라이브러리(`.so/.dylib/.dll/.a/.lib`), `PrismCodecConfig.cmake` |
| **Rust** | `prism-codec-1.1.0.crate` 또는 `Cargo.toml` Git 태그 | `prism-codec = { git = "https://github.com/MinaryHub/PRISM", tag = "v1.1.0" }` |

---

## 언어별 3줄 사용 예시

### 1. C++ (C++17, `prism.hpp` + CMake `Prism::PrismCodec`)
```cpp
#include "prism.hpp"

auto compressed = prism::compress(raw_text, prism::Level::Balanced);
std::string restored = prism::decompress_string(compressed);
```

### 2. Rust (`prism_codec`)
```rust
use prism_codec::{compress, decompress, CompressOptions};

let compressed = compress(raw_bytes, &CompressOptions::with_level(3));
let restored = decompress(&compressed)?;
```

### 3. Java / Kotlin (`prism-codec-1.1.0.jar`, 추가 설정 없음)
```java
import com.minaryhub.prism.Prism;

byte[] compressed = Prism.compress(rawBytes, Prism.LEVEL_BALANCED);
byte[] restored   = Prism.decompress(compressed);
```

### 4. C# / .NET (`MinaryHub.Prism.1.1.0.nupkg`)
```csharp
using MinaryHub.Prism;

byte[] compressed = PrismCodec.Compress(rawBytes, PrismLevel.Balanced);
byte[] restored   = PrismCodec.Decompress(compressed);
```

### 5. Python (`pip install prism_codec-1.1.0-py3-none-any.whl`)
```python
import prism

compressed = prism.compress(raw_bytes, level=prism.LEVEL_BALANCED)
restored   = prism.decompress(compressed)
```

---

## 쉬운 말로 보는 PRISM (30초 소개)

**PRISM**은 사진 화질이 깨지는 손실 압축이 아니라, **글자·숫자·바이너리가 단 1비트도 틀리지 않고 100% 원본 그대로 돌아오면서도** 기존 압축기(`gzip`, `zstd`, `brotli`, `xz`)보다 훨씬 작게 줄여주는 차세대 무손실 압축 엔진입니다.

1. **여행 가방 싸듯 종류별로 먼저 분류해요**: CSV·JSON·로그에서 날짜는 날짜끼리, 숫자는 숫자끼리 모으고 변하는 숫자는 **변화량(`+0.02`)**만 적습니다. 숫자 텐서와 실행코드가 섞여 있어도 경계선을 자동 분리합니다.
2. **스마트폰 자동완성처럼 다음 내용을 예측해요**: 10개의 작은 예측 모델이 문맥·단어·들여쓰기 패턴을 실시간 학습해 최소 비트만 기록합니다.
3. **제일 작은 상자만 고르고, 이중 안전 검사해요**: 여러 압축 방식 중 최단 결과만 채택하며, 복원 시 블록별 CRC32 + 프레임 64-bit 해시로 1비트 손상도 즉시 차단합니다.

---

## 실측 벤치마크 (7종 코퍼스 · SHA-256 100% 무손실 검증)

| 데이터셋 | 원본 크기 | `gzip -9` | `zstd -19` | `brotli -11` | `xz -9` | **PRISM -1** | **PRISM -3** | **PRISM -9** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| IoT 센서 표 (`CSV`) | 267.8 KB | 45.3 KB | 36.4 KB | 30.5 KB | 28.6 KB | 7.0 KB | 6.7 KB | **6.7 KB (40.9x)** |
| 웹·앱 기록 (`JSON`) | 296.0 KB | 32.3 KB | 25.3 KB | 23.2 KB | 25.5 KB | 11.6 KB | 8.7 KB | **8.7 KB (35.0x)** |
| 서버 접속 로그 (`Log`) | 236.9 KB | 24.2 KB | 21.4 KB | 20.3 KB | 20.5 KB | 14.5 KB | 11.7 KB | **11.5 KB (21.1x)** |
| 한글+영문 문서 (`MD`) | 64.1 KB | 3.5 KB | 2.9 KB | 2.6 KB | 2.9 KB | 3.6 KB | 2.5 KB | **2.3 KB (28.4x)** |
| Rust+Python 소스코드 | 278.3 KB | 65.0 KB | 57.4 KB | 54.7 KB | 56.0 KB | 62.0 KB | 49.0 KB | **47.3 KB (6.0x)** |
| Float32 텐서 + ELF | 234.4 KB | 186.8 KB | 183.9 KB | 179.2 KB | 142.6 KB | 103.3 KB | **97.3 KB** | **97.3 KB (2.5x)** |
| **6종 전체 합계** | **1,410.6 KB** | **357.1 KB** | **327.3 KB** | **310.5 KB** | **276.3 KB** | **201.9 KB** | **175.9 KB** | **173.8 KB (8.11x)** |
| 난수 대조군 (비압축성) | 180.0 KB | +66 B | +15 B | +5 B | +72 B | **+42 B** | **+42 B** | **+42 B** |

---

## 앱 아이콘 & 앱 등록용 스크린샷 (`assets/`)

App Store · Google Play · Microsoft Store · Chrome Web Store · PWA · NuGet · GitHub 등록에 바로 사용할 수 있는 아이콘 세트와 불투명 RGB 스토어 스크린샷을 포함하고 있습니다. 전체 규격과 복사용 스토어 등록 문구는 **[스토어 등록 가이드 (`assets/STORE_LISTING_KO.md`)](assets/STORE_LISTING_KO.md)** 를 참고하세요.

| 01. 개요 & 5개 언어 SDK (`1920×1080`) | 02. 실시간 ASTD 구조 분해 (`1920×1080`) |
|---|---|
| ![PRISM Overview](assets/screenshots/01-overview-1920x1080.png) | ![PRISM Live Decomposition](assets/screenshots/02-live-decomposition-1920x1080.png) |
| **03. 7종 실측 벤치마크 (`1920×1080`)** | **04. 5개 언어 SDK & CLI (`1920×1080`)** |
| ![PRISM Benchmarks](assets/screenshots/03-benchmarks-1920x1080.png) | ![PRISM SDK & CLI](assets/screenshots/04-sdk-and-cli-1920x1080.png) |

- **아이콘 세트 (`assets/icons/`)**: 마스터 벡터(`prism-icon.svg`), 다중 해상도 PNG(`16px~1024px`), Windows 멀티 아이콘(`prism.ico`), 스토어 심사 기준 불투명 RGB 아이콘(`store-icon-1024-opaque.png`, `store-icon-512-opaque.png`, `apple-touch-icon.png`)
- **모바일 & 스토어 배너 (`assets/screenshots/`)**: 모바일 9:16 스크린샷 2종(`mobile-01-lab-1080x1920.png`, `mobile-02-benchmarks-1080x1920.png`), Google Play 그래픽 이미지(`feature-graphic-1024x500.png`), GitHub 소셜 프리뷰(`social-preview-1280x640.png`)
- **PWA 매니페스트**: [`demo/manifest.json`](demo/manifest.json)

---

## 상세 문서 & 데모
- [쉬운 사용자 설명서 (`docs/USER_GUIDE_KO.md`)](docs/USER_GUIDE_KO.md)
- [5개 언어 개발자 SDK 가이드 (`docs/DEVELOPER_GUIDE.md`)](docs/DEVELOPER_GUIDE.md)
- [앱 등록용 아이콘·스크린샷·문구 가이드 (`assets/STORE_LISTING_KO.md`)](assets/STORE_LISTING_KO.md)
- [알고리즘 수학적 원리 & `.prsm` v2 명세 (`docs/ALGORITHM_AND_FORMAT.md`)](docs/ALGORITHM_AND_FORMAT.md)
- [변경 이력 (`CHANGELOG.md`)](CHANGELOG.md)
- 데모 프로그램: 터미널 쇼케이스 `prism-demo` 및 오프라인 브라우저 체험실 [`demo/prism_interactive_lab.html`](demo/prism_interactive_lab.html)

## 라이선스
Dual-licensed under **[MIT](LICENSE-MIT)** or **[Apache-2.0](LICENSE-APACHE)**.
