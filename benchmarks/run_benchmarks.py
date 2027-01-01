#!/usr/bin/env python3
"""
PRISM Industry Benchmark Suite
==============================
Generates 7 realistic multi-domain benchmark datasets and evaluates:
  - PRISM -1 (Fast LZ-rANS + ASTD)
  - PRISM -3 (Balanced CM-ARC Lite + ASTD)
  - PRISM -9 (Ultra CM-ARC Ultra + ASTD)
against:
  - gzip -9 (zlib)
  - zstd -3 & zstd -19 (libzstd.so.1)
  - brotli -11 (libbrotlienc.so.1)
  - bzip2 -9 (bz2)
  - xz -9 (lzma)

Verifies 100% SHA-256 lossless round-trip on every dataset and outputs results.json.
"""

import bz2
import ctypes
import glob
import hashlib
import json
import lzma
import math
import os
import random
import struct
import subprocess
import tempfile
import time
import zlib

BASE_DIR = "/home/antigravity/prism-codec"
CORPUS_DIR = os.path.join(BASE_DIR, "benchmarks", "corpus")
RESULTS_PATH = os.path.join(BASE_DIR, "benchmarks", "results.json")
PRISM_BIN = os.path.join(BASE_DIR, "target", "release", "prism")

# Load native zstd & brotli shared libraries for authentic C-speed comparisons
_libzstd = ctypes.CDLL("/lib/x86_64-linux-gnu/libzstd.so.1")
_libzstd.ZSTD_compressBound.argtypes = [ctypes.c_size_t]
_libzstd.ZSTD_compressBound.restype = ctypes.c_size_t
_libzstd.ZSTD_compress.argtypes = [
    ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int
]
_libzstd.ZSTD_compress.restype = ctypes.c_size_t
_libzstd.ZSTD_decompress.argtypes = [
    ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t
]
_libzstd.ZSTD_decompress.restype = ctypes.c_size_t
_libzstd.ZSTD_isError.argtypes = [ctypes.c_size_t]
_libzstd.ZSTD_isError.restype = ctypes.c_uint

_libbrotli_enc = ctypes.CDLL("/lib/x86_64-linux-gnu/libbrotlienc.so.1")
_libbrotli_enc.BrotliEncoderMaxCompressedSize.argtypes = [ctypes.c_size_t]
_libbrotli_enc.BrotliEncoderMaxCompressedSize.restype = ctypes.c_size_t
_libbrotli_enc.BrotliEncoderCompress.argtypes = [
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_size_t,
    ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t), ctypes.c_void_p
]
_libbrotli_enc.BrotliEncoderCompress.restype = ctypes.c_int

_libbrotli_dec = ctypes.CDLL("/lib/x86_64-linux-gnu/libbrotlidec.so.1")
_libbrotli_dec.BrotliDecoderDecompress.argtypes = [
    ctypes.c_size_t, ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t), ctypes.c_void_p
]
_libbrotli_dec.BrotliDecoderDecompress.restype = ctypes.c_int


def zstd_compress(data: bytes, level: int) -> bytes:
    bound = _libzstd.ZSTD_compressBound(len(data))
    dst = ctypes.create_string_buffer(bound)
    n = _libzstd.ZSTD_compress(dst, bound, data, len(data), level)
    assert not _libzstd.ZSTD_isError(n), "ZSTD_compress failed"
    return dst.raw[:n]


def zstd_decompress(comp: bytes, orig_len: int) -> bytes:
    dst = ctypes.create_string_buffer(orig_len)
    n = _libzstd.ZSTD_decompress(dst, orig_len, comp, len(comp))
    assert not _libzstd.ZSTD_isError(n) and n == orig_len, "ZSTD_decompress failed"
    return dst.raw[:n]


def brotli_compress(data: bytes, quality: int = 11) -> bytes:
    bound = max(_libbrotli_enc.BrotliEncoderMaxCompressedSize(len(data)), len(data) + 1024)
    dst = ctypes.create_string_buffer(bound)
    out_len = ctypes.c_size_t(bound)
    ok = _libbrotli_enc.BrotliEncoderCompress(
        quality, 22, 0, len(data), data, ctypes.byref(out_len), dst
    )
    assert ok == 1, "BrotliEncoderCompress failed"
    return dst.raw[:out_len.value]


def brotli_decompress(comp: bytes, orig_len: int) -> bytes:
    dst = ctypes.create_string_buffer(orig_len + 64)
    out_len = ctypes.c_size_t(orig_len + 64)
    ok = _libbrotli_dec.BrotliDecoderDecompress(len(comp), comp, ctypes.byref(out_len), dst)
    assert ok == 1 and out_len.value == orig_len, "BrotliDecoderDecompress failed"
    return dst.raw[:out_len.value]


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def build_corpus():
    os.makedirs(CORPUS_DIR, exist_ok=True)
    rng = random.Random(20261231)

    # 1. telemetry_api.json (~260 KB): Realistic NDJSON observability & e-commerce API events
    services = ["checkout-api", "inventory-svc", "auth-edge", "search-ranker", "billing-worker"]
    regions = ["ap-northeast-2", "us-east-1", "eu-west-1", "ap-southeast-1"]
    endpoints = [
        "/api/v2/orders/create",
        "/api/v2/items/search",
        "/api/v2/users/session",
        "/api/v2/cart/sync",
        "/api/v2/payments/verify",
        "/api/v2/recommendations/feed",
    ]
    statuses = [200, 200, 200, 200, 200, 201, 204, 304, 400, 429, 503]
    lines = []
    ts_ms = 1767182400000
    req_id = 84000000
    lat = 18.40
    for i in range(1350):
        ts_ms += rng.randint(12, 185)
        req_id += rng.randint(1, 7)
        lat = max(1.25, min(280.0, lat + rng.uniform(-1.8, 1.8)))
        sec = (ts_ms // 1000) % 60
        minute = (ts_ms // 60000) % 60
        hour = (ts_ms // 3600000) % 24
        ms = ts_ms % 1000
        svc = services[i % len(services)]
        reg = regions[(i // 3) % len(regions)]
        ep = endpoints[(i * 5 + rng.randint(0, 1)) % len(endpoints)]
        st = statuses[rng.randint(0, len(statuses) - 1)]
        bytes_out = 512 + rng.randint(0, 4096)
        geo_lat = 37.5665 + math.sin(i * 0.03) * 0.08
        geo_lon = 126.9780 + math.cos(i * 0.03) * 0.08
        lines.append(
            f'{{"req_id":{req_id},"ts":"2026-12-31T{hour:02d}:{minute:02d}:{sec:02d}.{ms:03d}Z",'
            f'"service":"{svc}","region":"{reg}","endpoint":"{ep}","status":{st},'
            f'"latency_ms":{lat:.2f},"bytes":{bytes_out},"lat":{geo_lat:.4f},"lon":{geo_lon:.4f},"cached":{"true" if i % 3 == 0 else "false"}}}'
        )
    with open(os.path.join(CORPUS_DIR, "telemetry_api.json"), "wb") as f:
        f.write(("\n".join(lines) + "\n").encode("utf-8"))

    # 2. server_access.log (~255 KB): Realistic Nginx structured access logs
    methods = ["GET", "GET", "GET", "POST", "PUT", "DELETE"]
    paths = [
        "/static/js/app.bundle.js",
        "/api/v2/feed?page=1&limit=20",
        "/api/v2/feed?page=2&limit=20",
        "/api/v2/products/sku-90412",
        "/api/v2/products/sku-90415",
        "/healthz",
        "/metrics",
        "/api/v2/auth/refresh",
    ]
    uas = [
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_7) AppleWebKit/537.36 Chrome/131.0",
        "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) Safari/605.1.15",
        "PrismClient/2.4 (Linux x86_64) Go-http-client/2.0",
        "curl/8.5.0",
    ]
    log_lines = []
    t_sec = 0
    for i in range(1600):
        t_sec += rng.randint(0, 3)
        hh = (12 + t_sec // 3600) % 24
        mm = (t_sec // 60) % 60
        ss = t_sec % 60
        ip = f"10.24.{rng.randint(1, 8)}.{rng.randint(10, 240)}"
        m = methods[rng.randint(0, len(methods) - 1)]
        p = paths[rng.randint(0, len(paths) - 1)]
        st = statuses[rng.randint(0, len(statuses) - 1)]
        sz = 256 + rng.randint(0, 16384)
        rt = rng.uniform(0.002, 0.250)
        ua = uas[rng.randint(0, len(uas) - 1)]
        log_lines.append(
            f'{ip} - - [31/Dec/2026:{hh:02d}:{mm:02d}:{ss:02d} +0900] "{m} {p} HTTP/2.0" {st} {sz} {rt:.3f} "{ua}"'
        )
    with open(os.path.join(CORPUS_DIR, "server_access.log"), "wb") as f:
        f.write(("\n".join(log_lines) + "\n").encode("utf-8"))

    # 3. iot_timeseries.csv (~240 KB): Smooth multi-sensor IoT + financial telemetry CSV
    csv_lines = ["epoch_ms,device_id,zone,temp_c,pressure_hpa,voltage_mv,rpm,health,seq_no"]
    epoch = 1767182400000
    temps = [22.40 + k * 0.65 for k in range(8)]
    press = [1013.25 + k * 0.12 for k in range(8)]
    volts = [3300 + k * 5 for k in range(8)]
    rpms = [1800 + k * 40 for k in range(8)]
    zones = ["KR-SEOUL-A", "KR-SEOUL-B", "KR-BUSAN-A", "KR-DAEGU-C"]
    healths = ["NOMINAL", "NOMINAL", "NOMINAL", "NOMINAL", "WARM", "CALIBRATING"]
    for i in range(3800):
        epoch += 250
        d = i % 8
        temps[d] += rng.uniform(-0.04, 0.04)
        press[d] += rng.uniform(-0.03, 0.03)
        volts[d] += rng.randint(-2, 2)
        rpms[d] += rng.randint(-6, 6)
        csv_lines.append(
            f"{epoch},DEV-{d:03d},{zones[d % 4]},{temps[d]:.2f},{press[d]:.2f},{volts[d]},{rpms[d]},{healths[rng.randint(0, len(healths) - 1)]},{100000 + i}"
        )
    with open(os.path.join(CORPUS_DIR, "iot_timeseries.csv"), "wb") as f:
        f.write(("\n".join(csv_lines) + "\n").encode("utf-8"))

    # 4. source_code.src (~280 KB): Real Rust (PRISM's own sources) + Python 3.12 stdlib sources
    code_chunks = []
    for p in sorted(glob.glob(os.path.join(BASE_DIR, "src", "**", "*.rs"), recursive=True)):
        with open(p, "rb") as f:
            code_chunks.append(f.read())
    for py_name in [
        "/usr/lib/python3.12/argparse.py",
        "/usr/lib/python3.12/json/decoder.py",
        "/usr/lib/python3.12/json/encoder.py",
        "/usr/lib/python3.12/collections/__init__.py",
        "/usr/lib/python3.12/pathlib.py",
    ]:
        if os.path.exists(py_name):
            with open(py_name, "rb") as f:
                code_chunks.append(f.read())
    combined_code = b"\n".join(code_chunks)[:285000]
    with open(os.path.join(CORPUS_DIR, "source_code.src"), "wb") as f:
        f.write(combined_code)

    # 5. multilingual_docs.md (~210 KB): Rich Korean + English technical architecture & algorithm prose
    topics = [
        ("엔트로피 부호화와 산술 코딩", "Entropy Coding & Arithmetic Modeling",
         "샤논의 정보 이론에 따르면 임의의 심볼 시퀀스를 무손실로 압축할 때 도달할 수 있는 이론적 하한선은 심볼의 조건부 엔트로피 합으로 결정됩니다. "
         "기존 LZ77 계열 알고리즘은 슬라이딩 윈도우 내의 문자열 일치에만 의존하므로 고차원 통계적 상관관계나 수치 변화율을 충분히 포착하지 못합니다."),
        ("구조적 분해 변환(ASTD)", "Adaptive Structural Tensor Decomposition",
         "데이터를 평탄한 1차원 바이트 배열로 취급하는 대신 JSON 스켈레톤, 컬럼형 테이블, 다중 바이트 레인, 어휘 토큰으로 가역 분해하면 "
         "서로 다른 통계적 분포를 가진 서브스트림들이 완벽히 분리되어 하위 확률 모델의 예측 정확도가 비약적으로 상승합니다."),
        ("로지스틱 신경망 문맥 혼합", "Neural-Logistic Context Mixing",
         "다중 차수 문맥 모델(Order-0~6), 단어 줄기 해시 모델, 그리고 암묵적 LZ 매치 모델이 산출한 확률을 로그 오즈(log-odds) 공간으로 스트레칭한 뒤 "
         "온라인 정수 경사하강법(SGD)으로 가중치를 실시간 최적화함으로써 비정상(non-stationary) 데이터 스트림에도 즉각 적응합니다."),
        ("최소 서술 길이(MDL) 토너먼트", "Minimum Description Length Block Selection",
         "각 독립 블록마다 후보 변환들과 고속 LZ-rANS 및 고압축 CM-ARC 백엔드를 경합시켜 바이트 단위로 정확히 가장 짧은 표현을 채택합니다. "
         "이미 암호화되거나 압축된 무작위 데이터는 자동으로 RawPassthrough 경로로 우회하여 팽창을 0.01% 미만으로 차단합니다."),
        ("부동소수점 및 바이너리 레인 전치", "Floating-Point & Binary Stride Transposition",
         "IEEE-754 단정밀도 및 배정밀도 텐서 배열에서는 인접한 원소의 부호 및 지수 바이트가 강한 자기상관성을 보이지만 바이트 단위로 섞여 있어 "
         "일반 사전 압축기가 패턴을 놓치기 쉽습니다. 스트라이드 기반 바이트 레인 분리와 차분 변환은 이를 극적으로 정돈합니다."),
    ]
    md_parts = ["# PRISM 차세대 무손실 압축 엔진 기술 명세서 및 성능 분석\n"]
    for ch in range(1, 55):
        ko_t, en_t, body = topics[ch % len(topics)]
        md_parts.append(
            f"\n## 제 {ch}장. {ko_t} ({en_t}) — 실험 시나리오 #{ch:02d}\n\n"
            f"{body}\n\n"
            f"- **블록 크기(Block Size)**: {256 + (ch % 4) * 64} KiB 독립 병렬 처리 단위\n"
            f"- **예측 정확도 목표**: 평균 {1.15 + (ch % 7) * 0.12:.2f} bpb 이하 (기존 Deflate 대비 {28 + (ch % 15)}% 절감)\n"
            f"- **무결성 검증**: 블록별 IEEE CRC32 및 프레임 전체 64-bit 해시 이중 검증 통과\n\n"
            f"### 세부 구현 분석 (Section {ch}.1)\n"
            f"In scenario #{ch:02d}, PRISM inspects byte-level Shannon entropy (`H = {3.2 + (ch % 9) * 0.35:.2f}` bits/byte), "
            f"delimiter regularity, and stride autocorrelation before dispatching candidate bijective transforms. "
            f"실제 프로덕션 환경의 마이크로서비스 로그, IoT 센서 시계열, 다국어 기술 문서 및 AI 추론 텔레메트리에서 "
            f"압축률과 복원 무결성 사이의 최적 파레토 프론티어를 달성하도록 설계되었습니다.\n"
        )
    with open(os.path.join(CORPUS_DIR, "multilingual_docs.md"), "wb") as f:
        f.write("".join(md_parts).encode("utf-8"))

    # 6. scientific_binary.bin (~240 KB): Authentic IEEE-754 float32 multi-channel waveform + real ELF binary
    bin_buf = bytearray()
    # 40,000 float32 samples (160 KB) across 4 correlated physical channels (smooth signal + tiny quantization noise)
    for i in range(10000):
        t = i * 0.004
        c0 = math.sin(t) * 120.0 + math.sin(t * 3.7) * 14.5 + rng.uniform(-0.002, 0.002)
        c1 = math.cos(t * 0.85) * 95.0 + 42.0 + rng.uniform(-0.002, 0.002)
        c2 = 250.0 + math.sin(t * 0.25) * 18.0 + rng.uniform(-0.001, 0.001)
        c3 = (c0 * 0.4 + c1 * 0.6) * 0.5
        bin_buf.extend(struct.pack("<ffff", c0, c1, c2, c3))
    # Append real x86-64 ELF executable slice (~80 KB) from /usr/bin/gzip
    if os.path.exists("/usr/bin/gzip"):
        with open("/usr/bin/gzip", "rb") as f:
            bin_buf.extend(f.read()[:80000])
    with open(os.path.join(CORPUS_DIR, "scientific_binary.bin"), "wb") as f:
        f.write(bytes(bin_buf))

    # 7. random_control.bin (~180 KB): Cryptographically high-entropy incompressible data
    rnd_buf = bytearray()
    for blk in range(180 * 32):
        rnd_buf.extend(hashlib.sha256(f"prism-entropy-control-{blk}".encode()).digest())
    with open(os.path.join(CORPUS_DIR, "random_control.bin"), "wb") as f:
        f.write(bytes(rnd_buf[:184320]))


def bench_prism(filepath: str, data: bytes, orig_hash: str, level: int) -> dict:
    with tempfile.TemporaryDirectory() as td:
        comp_path = os.path.join(td, "out.prsm")
        dec_path = os.path.join(td, "restored.bin")

        t0 = time.perf_counter()
        subprocess.run(
            [PRISM_BIN, "compress", filepath, comp_path, f"-{level}"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        c_time = max(time.perf_counter() - t0, 1e-9)

        comp_size = os.path.getsize(comp_path)

        t1 = time.perf_counter()
        subprocess.run(
            [PRISM_BIN, "decompress", comp_path, dec_path],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        d_time = max(time.perf_counter() - t1, 1e-9)

        with open(dec_path, "rb") as f:
            restored = f.read()
        assert sha256(restored) == orig_hash, f"PRISM -{level} SHA-256 mismatch on {filepath}!"

        ins = subprocess.run(
            [PRISM_BIN, "inspect", comp_path, "--json"],
            check=True,
            capture_output=True,
            text=True,
        )
        inspect_json = json.loads(ins.stdout)

    mb = len(data) / (1024 * 1024)
    return {
        "compressed_size": comp_size,
        "ratio": round(len(data) / comp_size, 4),
        "bpb": round((comp_size * 8.0) / len(data), 4),
        "comp_time_s": round(c_time, 4),
        "decomp_time_s": round(d_time, 4),
        "comp_mb_s": round(mb / c_time, 2),
        "decomp_mb_s": round(mb / d_time, 2),
        "verified_sha256": True,
        "blocks": inspect_json["blocks"],
    }


def bench_codec(name: str, data: bytes, orig_hash: str, enc_fn, dec_fn) -> dict:
    # Warm up once for tiny datasets, then time accurately
    t0 = time.perf_counter()
    comp = enc_fn(data)
    c_time = max(time.perf_counter() - t0, 1e-9)

    t1 = time.perf_counter()
    restored = dec_fn(comp)
    d_time = max(time.perf_counter() - t1, 1e-9)

    assert sha256(restored) == orig_hash, f"{name} SHA-256 mismatch!"
    mb = len(data) / (1024 * 1024)
    return {
        "compressed_size": len(comp),
        "ratio": round(len(data) / len(comp), 4),
        "bpb": round((len(comp) * 8.0) / len(data), 4),
        "comp_time_s": round(c_time, 4),
        "decomp_time_s": round(d_time, 4),
        "comp_mb_s": round(mb / c_time, 2),
        "decomp_mb_s": round(mb / d_time, 2),
        "verified_sha256": True,
    }


def main():
    assert os.path.exists(PRISM_BIN), f"PRISM binary not found at {PRISM_BIN}"
    print("[1/2] Building 7-dataset realistic benchmark corpus...")
    build_corpus()

    datasets_meta = [
        ("telemetry_api.json", "API Telemetry (NDJSON)", "Structured JSON"),
        ("server_access.log", "Nginx Access Logs", "Structured Log"),
        ("iot_timeseries.csv", "IoT Sensor Time-Series", "Tabular CSV"),
        ("source_code.src", "Rust + Python Source Code", "Source Code"),
        ("multilingual_docs.md", "Korean + English Docs", "Multilingual Text"),
        ("scientific_binary.bin", "Float32 Tensor + ELF", "Structured Binary"),
        ("random_control.bin", "Random Entropy Control", "Incompressible"),
    ]

    results = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
        "codecs": [
            "gzip-9",
            "zstd-3",
            "zstd-19",
            "bzip2-9",
            "brotli-11",
            "xz-9",
            "prism-1",
            "prism-3",
            "prism-9",
        ],
        "datasets": [],
    }

    print("[2/2] Running full benchmark matrix + SHA-256 verification...\n")
    header = (
        f"{'Dataset':<24} {'Raw(KB)':>8} | {'gzip-9':>8} {'zstd-19':>8} {'brotli11':>8} "
        f"{'xz-9':>8} | {'PRISM-1':>8} {'PRISM-3':>8} {'PRISM-9':>8} | Winner (PRISM-9)"
    )
    print(header)
    print("-" * len(header))

    for fname, label, category in datasets_meta:
        fpath = os.path.join(CORPUS_DIR, fname)
        with open(fpath, "rb") as f:
            data = f.read()
        h = sha256(data)

        entry = {
            "file": fname,
            "label": label,
            "category": category,
            "original_size": len(data),
            "sha256": h,
            "results": {},
        }

        entry["results"]["gzip-9"] = bench_codec(
            "gzip-9", data, h,
            lambda b: zlib.compress(b, 9),
            zlib.decompress,
        )
        entry["results"]["zstd-3"] = bench_codec(
            "zstd-3", data, h,
            lambda b: zstd_compress(b, 3),
            lambda c, n=len(data): zstd_decompress(c, n),
        )
        entry["results"]["zstd-19"] = bench_codec(
            "zstd-19", data, h,
            lambda b: zstd_compress(b, 19),
            lambda c, n=len(data): zstd_decompress(c, n),
        )
        entry["results"]["bzip2-9"] = bench_codec(
            "bzip2-9", data, h,
            lambda b: bz2.compress(b, 9),
            bz2.decompress,
        )
        entry["results"]["brotli-11"] = bench_codec(
            "brotli-11", data, h,
            lambda b: brotli_compress(b, 11),
            lambda c, n=len(data): brotli_decompress(c, n),
        )
        entry["results"]["xz-9"] = bench_codec(
            "xz-9", data, h,
            lambda b: lzma.compress(b, preset=9),
            lzma.decompress,
        )

        for lvl in (1, 3, 9):
            entry["results"][f"prism-{lvl}"] = bench_prism(fpath, data, h, lvl)

        results["datasets"].append(entry)

        r = entry["results"]
        blk0 = r["prism-9"]["blocks"][0]
        win_str = f"{blk0['transform']}+{blk0['backend']} ({blk0['streams']}s)"
        print(
            f"{fname:<24} {len(data)/1024:8.1f} | "
            f"{r['gzip-9']['bpb']:8.3f} {r['zstd-19']['bpb']:8.3f} {r['brotli-11']['bpb']:8.3f} "
            f"{r['xz-9']['bpb']:8.3f} | "
            f"{r['prism-1']['bpb']:8.3f} {r['prism-3']['bpb']:8.3f} {r['prism-9']['bpb']:8.3f} | {win_str}"
        )

    # Compute overall aggregate across all 6 compressible datasets + all 7 datasets
    comp_only = [d for d in results["datasets"] if d["category"] != "Incompressible"]
    summary = {"compressible_6": {}, "all_7": {}}
    for key, group in [("compressible_6", comp_only), ("all_7", results["datasets"])]:
        tot_raw = sum(d["original_size"] for d in group)
        for codec in results["codecs"]:
            tot_comp = sum(d["results"][codec]["compressed_size"] for d in group)
            tot_ctime = sum(d["results"][codec]["comp_time_s"] for d in group)
            tot_dtime = sum(d["results"][codec]["decomp_time_s"] for d in group)
            summary[key][codec] = {
                "total_raw": tot_raw,
                "total_compressed": tot_comp,
                "ratio": round(tot_raw / tot_comp, 4),
                "bpb": round((tot_comp * 8.0) / tot_raw, 4),
                "avg_comp_mb_s": round((tot_raw / (1024 * 1024)) / max(tot_ctime, 1e-9), 2),
                "avg_decomp_mb_s": round((tot_raw / (1024 * 1024)) / max(tot_dtime, 1e-9), 2),
            }
    results["summary"] = summary

    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print("\n=== Aggregate (6 Compressible Datasets, Bits-Per-Byte — lower is better) ===")
    for codec in results["codecs"]:
        s = summary["compressible_6"][codec]
        print(
            f"  {codec:<10}: {s['total_compressed']:>9,} B | "
            f"Ratio {s['ratio']:>6.3f}x | {s['bpb']:>6.3f} bpb | "
            f"Enc {s['avg_comp_mb_s']:>6.2f} MB/s | Dec {s['avg_decomp_mb_s']:>7.2f} MB/s"
        )
    print(f"\nSaved full benchmark results to {RESULTS_PATH} (all SHA-256 verified 100%).")


if __name__ == "__main__":
    main()
