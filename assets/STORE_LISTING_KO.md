# PRISM 앱 등록용 스토어 자산 & 메타데이터 가이드

Apple App Store, Google Play, Microsoft Store, Chrome Web Store, PWA, NuGet, GitHub 저장소 등록에 바로 업로드할 수 있는 아이콘·배너·스크린샷 및 등록 문구 모음입니다.

---

## 1. 앱 아이콘 목록 (`assets/icons/`)

| 파일명 | 해상도 | 컬러 모드 | 권장 사용처 |
|---|---:|---|---|
| `prism-icon.svg` | 벡터 (`1024×1024`) | SVG | 웹 파비콘, README, 고해상도 인쇄·확대 원본 |
| `store-icon-1024-opaque.png` | `1024×1024` | **RGB (불투명)** | **Apple App Store Connect**, macOS 앱 스토어 (알파 채널 없음) |
| `store-icon-512-opaque.png` | `512×512` | **RGB (불투명)** | **Google Play Console** 고해상도 아이콘, 스토어 등록 기본 아이콘 |
| `apple-touch-icon.png` | `180×180` | **RGB (불투명)** | iOS 홈 화면 추가 (`apple-touch-icon`) |
| `icon-1024.png` / `icon-512.png` | `1024×1024` / `512×512` | RGBA (스쿼클) | PWA 매니페스트, macOS/Linux 데스크톱 아이콘, 홍보 자료 |
| `icon-256.png` / `icon-192.png` | `256×256` / `192×192` | RGBA (스쿼클) | PWA 안드로이드 홈 아이콘, Electron/데스크톱 패키지 |
| `icon-128.png` | `128×128` | RGBA (스쿼클) | **NuGet 패키지 아이콘(`MinaryHub.Prism`)**, Chrome Web Store 아이콘 |
| `icon-64.png` / `48` / `32` / `16` | `64~16 px` | RGBA (스쿼클) | 브라우저 파비콘, 트레이 아이콘, 작은 UI 배지 |
| `prism.ico` | `16~256 px` 멀티 | ICO | Windows 실행 파일(`.exe`) 및 바탕화면 바로가기 아이콘 |

---

## 2. 앱 등록용 스크린샷 & 배너 목록 (`assets/screenshots/`)

모든 스크린샷과 배너는 스토어 심사 기준에 맞춰 **24-bit 불투명 RGB PNG (알파 채널 없음)**로 저장되어 있습니다.

| 파일명 | 해상도 (비율) | 권장 등록 스토어 | 표시 내용 |
|---|---:|---|---|
| `feature-graphic-1024x500.png` | `1024×500` | **Google Play 그래픽 이미지 (Feature Graphic)** | PRISM 아이콘, 핵심 슬로건, 평균 8.11배 압축 지표, 5개 언어 배지 |
| `social-preview-1280x640.png` | `1280×640` (2:1) | **GitHub Social Preview** / OpenGraph | 저장소 공유 카드, 4종 실측 압축률 카드, 5개 언어 SDK 요약 |
| `01-overview-1920x1080.png` | `1920×1080` (16:9) | Microsoft Store / Chrome Web Store / macOS / PWA | PRISM 쉬운 3단계 원리 설명 + 5개 언어 개발자 빠른 시작 |
| `02-live-decomposition-1920x1080.png` | `1920×1080` (16:9) | Microsoft Store / Chrome Web Store / macOS / PWA | 실시간 ASTD 구조 분해 시뮬레이터 (IoT CSV 헤더·수치 변화량 Δ 분리) |
| `03-benchmarks-1920x1080.png` | `1920×1080` (16:9) | Microsoft Store / Chrome Web Store / macOS / PWA | `gzip`·`zstd`·`brotli`·`xz` 대비 7종 코퍼스 실측 벤치마크 비교 |
| `04-sdk-and-cli-1920x1080.png` | `1920×1080` (16:9) | Microsoft Store / Chrome Web Store / macOS / PWA | `prism-demo` 실제 CLI 분석 화면 + 5개 언어 단일 파일 SDK 카드 |
| `mobile-01-lab-1080x1920.png` | `1080×1920` (9:16) | **Google Play / App Store 모바일 스크린샷 1** | 모바일 실시간 NDJSON 스켈레톤·수치 델타 구조 분해 체험 |
| `mobile-02-benchmarks-1080x1920.png` | `1080×1920` (9:16) | **Google Play / App Store 모바일 스크린샷 2** | 모바일 7종 실측 벤치마크 막대 그래프 및 전체 비교표 |

---

## 3. 스토어 등록용 텍스트 템플릿 (바로 복사해 사용)

### 한국어 (KR)
- **앱 이름**: `PRISM — 차세대 100% 무손실 고압축 엔진 & 체험실`
- **짧은 설명 (80자 이내 / 현재 56자)**:
  > 원본 100% 비트 일치 복원! 기존 gzip·xz보다 훨씬 작게 줄여주는 차세대 무손실 압축 엔진 & SDK
- **카테고리**: 개발자 도구 (Developer Tools) / 유틸리티 (Utilities)
- **검색 태그**: `압축`, `무손실 압축`, `PRISM`, `데이터 압축`, `개발자 도구`, `CSV`, `JSON`, `SDK`
- **상세 설명**:
  > **PRISM**은 텍스트·CSV·JSON·서버 로그·수치 바이너리를 단 1비트도 손실 없이 100% 원본 그대로 복원하면서도, 기존 표준 압축기(`gzip`, `zstd`, `brotli`, `xz`)보다 월등히 높은 압축률을 달성하는 차세대 무손실 압축 엔진입니다.
  >
  > **주요 기능**
  > - **ASTD 자동 구조 분해**: CSV·NDJSON·로그의 공통 스켈레톤과 수치 변화량(Delta)을 자동 분리해 최대 40.9배 압축
  > - **실시간 인터랙티브 체험실**: 인터넷 없이 오프라인에서 데이터를 직접 붙여 넣고 구조 분해 과정과 7종 벤치마크를 탐색
  > - **이중 무결성 검증**: 블록별 CRC32와 프레임 64-bit 해시로 1비트 손상도 즉시 탐지
  > - **5개 언어 단일 배포 SDK**: C++17, Rust, Java/Kotlin(`.jar`), C#/.NET(`.nupkg`), Python(`.whl`) 지원 (외부 의존성 0개)
- **개인정보 및 권한 안내**:
  > PRISM은 **100% 로컬·오프라인 환경**에서 동작합니다. 사용자 파일이나 입력 데이터를 외부 서버로 전송하거나 개인정보를 수집하지 않으며, 별도의 네트워크 권한이 필요하지 않습니다.

### English (EN)
- **App Name**: `PRISM — Next-Gen 100% Lossless Compression Engine`
- **Short Description (<=80 chars / 78 chars)**:
  > Bit-exact lossless compression engine beating gzip, zstd, brotli & xz (8.11x).
- **Category**: Developer Tools / Utilities
- **Tags**: `compression`, `lossless`, `codec`, `rans`, `context-mixing`, `csv`, `json`, `sdk`
- **Privacy & Permissions**:
  > PRISM runs **100% locally and offline**. No user files, telemetry, or personal data are collected or transmitted to external servers.

---

## 4. 자산 재생성 방법

아이콘이나 스크린샷 문구·레이아웃을 수정한 뒤 아래 명령으로 전체 아이콘 및 스크린샷을 일괄 재생성하고 해상도·컬러 모드를 자동 검증할 수 있습니다.

```bash
python3 scripts/generate_branding_assets.py
```
