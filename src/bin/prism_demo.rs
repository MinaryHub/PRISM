//! `prism-demo`: Interactive Native Showcase & File Dissector for PRISM v1.0.0.
//!
//! Usage:
//!   prism-demo            — Runs a live 5-domain showcase + 1-bit tamper detection demo
//!   prism-demo <file>     — Analyzes any user file across -1 / -3 / -9 and displays block splits

use std::env;
use std::fs;
use std::process;
use std::time::Instant;

use prism_codec::{
    compress, decompress, inspect, split_into_blocks, CompressOptions, DEFAULT_BLOCK_SIZE,
    LIBRARY_VERSION,
};

fn shannon_entropy(data: &[u8]) -> f64 {
    if data.is_empty() {
        return 0.0;
    }
    let mut counts = [0u64; 256];
    for &b in data {
        counts[b as usize] += 1;
    }
    let n = data.len() as f64;
    let mut h = 0.0;
    for &c in &counts {
        if c > 0 {
            let p = c as f64 / n;
            h -= p * p.log2();
        }
    }
    h
}

fn bar(ratio_to_orig: f64, width: usize) -> String {
    let filled = ((ratio_to_orig.clamp(0.0, 1.0)) * (width as f64)).round() as usize;
    let filled = filled.max(1).min(width);
    format!("{}{}", "#".repeat(filled), ".".repeat(width - filled))
}

fn showcase_dataset(title: &str, data: &[u8]) {
    let h = shannon_entropy(data);
    let splits = split_into_blocks(data, DEFAULT_BLOCK_SIZE);
    println!(
        "\n▶ {} ({:.1} KiB | 원본 엔트로피 {:.2} bpb | 자동 분할 블록 {}개)",
        title,
        data.len() as f64 / 1024.0,
        h,
        splits.len()
    );

    for &level in &[1u8, 3, 9] {
        let t0 = Instant::now();
        let comp = compress(data, &CompressOptions::with_level(level));
        let ct = t0.elapsed().as_secs_f64();

        let t1 = Instant::now();
        let dec = decompress(&comp).expect("decompress failed");
        let dt = t1.elapsed().as_secs_f64();
        assert_eq!(dec, data, "lossless verification failed!");

        let stats = inspect(&comp).unwrap();
        let winners: String = stats
            .blocks
            .iter()
            .map(|b| format!("{}+{}({}s)", b.transform.name(), b.backend.name(), b.stream_count))
            .collect::<Vec<_>>()
            .join(" | ");

        let frac = comp.len() as f64 / data.len().max(1) as f64;
        let ratio = data.len() as f64 / comp.len().max(1) as f64;
        let bpb = (comp.len() as f64 * 8.0) / data.len().max(1) as f64;
        println!(
            "  PRISM -{} [{}] {:>7} B ({:>5.1}% | {:>5.2}x | {:.3} bpb) {:>5.0}ms/{:>4.0}ms  {}",
            level,
            bar(frac, 22),
            comp.len(),
            frac * 100.0,
            ratio,
            bpb,
            ct * 1000.0,
            dt * 1000.0,
            winners
        );
    }
}

fn build_demo_csv() -> Vec<u8> {
    let mut s = String::from("epoch_ms,device_id,zone,temp_c,pressure_hpa,voltage_mv,rpm,health,seq_no\n");
    let mut ep = 1767182400000u64;
    let mut temps = [22.40f64, 23.05, 23.70, 24.35, 25.00, 25.65, 26.30, 26.95];
    let mut press = [1013.25f64; 8];
    let mut volts = [3300i32, 3305, 3310, 3315, 3320, 3325, 3330, 3335];
    let zones = ["KR-SEOUL-A", "KR-SEOUL-B", "KR-BUSAN-A", "KR-DAEGU-C"];
    for i in 0..800usize {
        ep += 250;
        let d = i % 8;
        let jitter = ((i * 17 + d * 7) % 5) as f64 * 0.01 - 0.02;
        temps[d] += jitter;
        press[d] += jitter * 0.5;
        volts[d] += ((i + d) % 3) as i32 - 1;
        s.push_str(&format!(
            "{},DEV-{:03},{},{:.2},{:.2},{},{},NOMINAL,{}\n",
            ep,
            d,
            zones[d % 4],
            temps[d],
            press[d],
            volts[d],
            1800 + d * 40 + (i % 5),
            10000 + i
        ));
    }
    s.into_bytes()
}

fn build_demo_json() -> Vec<u8> {
    let svcs = ["checkout-api", "inventory-svc", "auth-edge", "search-ranker"];
    let regs = ["ap-northeast-2", "us-east-1", "eu-west-1"];
    let mut s = String::new();
    let mut ts = 1767182400000u64;
    for i in 0..350usize {
        ts += 25 + (i as u64 * 13) % 90;
        let sec = (ts / 1000) % 60;
        let min = (ts / 60000) % 60;
        let ms = ts % 1000;
        s.push_str(&format!(
            "{{\"req_id\":{},\"ts\":\"2027-01-01T12:{:02}:{:02}.{:03}Z\",\"service\":\"{}\",\"region\":\"{}\",\"status\":200,\"latency_ms\":{:.2},\"ok\":true}}\n",
            900000 + i * 3,
            min,
            sec,
            ms,
            svcs[i % 4],
            regs[i % 3],
            14.20 + ((i % 15) as f64) * 0.07
        ));
    }
    s.into_bytes()
}

fn build_demo_mixed_binary() -> Vec<u8> {
    // 64 KiB smooth 4-channel float32 tensor + 40 KiB synthetic ASCII logs -> demonstrates auto regime split!
    let mut buf = Vec::new();
    for i in 0..4096u32 {
        let t = i as f32 * 0.006;
        let c0 = t.sin() * 100.0;
        let c1 = (t * 0.7).cos() * 80.0 + 25.0;
        let c2 = 220.0 + (t * 0.25).sin() * 12.0;
        let c3 = (c0 + c1) * 0.5;
        buf.extend_from_slice(&c0.to_le_bytes());
        buf.extend_from_slice(&c1.to_le_bytes());
        buf.extend_from_slice(&c2.to_le_bytes());
        buf.extend_from_slice(&c3.to_le_bytes());
    }
    for i in 0..450usize {
        buf.extend_from_slice(
            format!(
                "10.24.1.{} - - [01/Jan/2027:00:{:02}:{:02} +0900] \"GET /api/v2/items/{} HTTP/2.0\" 200 {}\n",
                10 + (i % 60),
                (i / 60) % 60,
                i % 60,
                100 + (i % 12),
                1024 + (i % 32) * 16
            )
            .as_bytes(),
        );
    }
    buf
}

fn build_demo_korean_docs() -> Vec<u8> {
    let mut s = String::from("# PRISM 무손실 압축 라이브 데모 문서\n");
    for i in 1..=90 {
        s.push_str(&format!(
            "\n## 섹션 {:02}: PRISM은 데이터를 종류별로 정리하고 문맥을 예측해 원본 100% 그대로 더 작게 압축합니다.\n\
             - 블록 #{:02} 무결성 검증: CRC32 + 64-bit 프레임 해시 통과 (Bit-Exact Lossless Guarantee)\n",
            i, i
        ));
    }
    s.into_bytes()
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();

    println!("╔══════════════════════════════════════════════════════════════════════════╗");
    println!("║  PRISM v{} Interactive Showcase — 100% 무손실 차세대 압축 엔진 데모   ║", LIBRARY_VERSION);
    println!("╚══════════════════════════════════════════════════════════════════════════╝");

    if let Some(path) = args.first() {
        if path == "-h" || path == "--help" {
            println!("사용법:\n  prism-demo            기본 4종 라이브 데모 + 1비트 변조 탐지 실행\n  prism-demo <파일경로> 지정한 파일의 구조 분할 및 -1/-3/-9 성능 분석");
            return;
        }
        let data = fs::read(path).unwrap_or_else(|e| {
            eprintln!("파일을 읽을 수 없습니다 '{}': {}", path, e);
            process::exit(1);
        });
        showcase_dataset(&format!("사용자 파일: {}", path), &data);
        println!("\n✓ 모든 모드에서 원본과 100% 비트 일치 복원 완료!");
        return;
    }

    println!("원본을 1비트도 손상시키지 않고 얼마나 작게 줄어드는지 4가지 실제 데이터로 바로 시연합니다.");
    showcase_dataset("1) IoT 센서 시계열 표 (CSV)", &build_demo_csv());
    showcase_dataset("2) 웹·앱 통신 기록 (NDJSON)", &build_demo_json());
    showcase_dataset("3) 이질 혼합 파일 (Float32 4채널 텐서 + Nginx 로그)", &build_demo_mixed_binary());
    showcase_dataset("4) 한국어 + 영문 기술 문서 (Markdown)", &build_demo_korean_docs());

    // Live 1-bit tamper detection showcase
    println!("\n▶ 5) 이중 안전 잠금장치 데모 (1비트 손상 자동 탐지)");
    let sample = build_demo_json();
    let mut comp = compress(&sample, &CompressOptions::with_level(3));
    let flip_pos = comp.len() / 2;
    comp[flip_pos] ^= 0x01;
    match decompress(&comp) {
        Ok(_) => {
            eprintln!("  ✗ 예상치 못하게 변조를 놓쳤습니다!");
            process::exit(1);
        }
        Err(err) => {
            println!(
                "  ✓ 압축 파일 중간({}번째 바이트)의 단 1비트 변조를 즉시 차단했습니다!",
                flip_pos
            );
            println!("    감지된 오류: {}", err);
        }
    }

    println!("\n모든 데모가 성공적으로 완료되었습니다! 내 파일로 테스트하려면 `prism-demo <파일경로>` 를 실행해 보세요.");
}
