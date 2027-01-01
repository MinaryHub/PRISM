//! `prism`: Command-line interface for the PRISM v0.2.0 Lossless Compression Engine.
//!
//! Subcommands:
//!   prism compress   <input|-> <output|-> [-1|-3|-9] [--block-kb N] [--threads N]
//!   prism decompress <input.prsm|-> <output|->
//!   prism inspect    <input.prsm> [--json]
//!   prism verify     <input> [-1|-3|-9]
//!   prism bench      <input>

use std::env;
use std::fs::{self, File};
use std::io::{self, BufReader, BufWriter};
use std::process;
use std::time::Instant;

use prism_codec::{
    compress, compress_stream, decompress, decompress_stream, inspect, CompressOptions,
    DEFAULT_BLOCK_SIZE,
};

fn print_usage() {
    eprintln!(
        "PRISM v{} — 원본 100% 그대로, 더 작게 줄여주는 똑똑한 무손실 압축 앱\n\
         \n\
         [쉬운 소개]\n\
           1) 표·JSON·로그·코드·숫자 데이터를 종류별로 먼저 깔끔하게 분류하고,\n\
           2) 스마트폰 자동완성처럼 다음 내용을 예측해 꼭 필요한 정보만 기록한 뒤,\n\
           3) 여러 포장 방식 중 가장 작은 결과만 골라 담습니다. (손상 여부 자동 검증)\n\
         \n\
         [사용법]\n\
           prism compress   <원본파일|-> <압축파일|-> [-1|-3|-9] [--block-kb <KB>] [--threads <N>]\n\
                            파일을 압축합니다. ('-'를 쓰면 표준 입출력 파이프로 동작)\n\
           prism decompress <압축파일|-> <복원파일|->\n\
                            압축을 100% 원본 그대로 풀고 손상 여부를 검증합니다.\n\
           prism inspect    <압축파일.prsm> [--json]\n\
                            각 구간이 어떤 방식으로 얼마나 줄어들었는지 확인합니다.\n\
           prism verify     <원본파일> [-1|-3|-9]\n\
                            압축 후 즉시 복원해 원본과 1비트도 틀리지 않는지 검사합니다.\n\
           prism bench      <원본파일>\n\
                            -1(빠름), -3(균형 추천), -9(최대 압축) 성능을 한 번에 비교합니다.\n\
         \n\
         [압축 모드 선택]\n\
           -1  빠른 모드      : 빠른 속도가 필요할 때 (그래도 일반 gzip/xz보다 높은 압축률)\n\
           -3  균형 추천 모드 : 대부분의 파일에 추천 (기본값)\n\
           -9  최대 압축 모드 : 용량을 끝까지 줄여 보관·전송할 때\n\
         \n\
         [빠른 예시]\n\
           prism compress data.csv data.prsm -3\n\
           prism decompress data.prsm restored.csv\n\
           prism bench data.csv",
        env!("CARGO_PKG_VERSION")
    );
}

fn format_bytes(n: u64) -> String {
    if n >= 1024 * 1024 {
        format!("{:.2} MiB ({} B)", n as f64 / (1024.0 * 1024.0), n)
    } else if n >= 1024 {
        format!("{:.2} KiB ({} B)", n as f64 / 1024.0, n)
    } else {
        format!("{} B", n)
    }
}

fn parse_opts(args: &[String]) -> CompressOptions {
    let mut opts = CompressOptions::default();
    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "-1" | "--fast" => opts.level = 1,
            "-3" | "--balanced" => opts.level = 3,
            "-9" | "--ultra" => opts.level = 9,
            "-l" | "--level" if i + 1 < args.len() => {
                opts.level = args[i + 1].parse::<u8>().unwrap_or(3).clamp(1, 9);
                i += 1;
            }
            "--block-kb" if i + 1 < args.len() => {
                let kb = args[i + 1]
                    .parse::<usize>()
                    .unwrap_or(DEFAULT_BLOCK_SIZE / 1024);
                opts.block_size = kb.max(4) * 1024;
                i += 1;
            }
            "--threads" | "-t" if i + 1 < args.len() => {
                opts.threads = args[i + 1].parse::<usize>().unwrap_or(0);
                i += 1;
            }
            _ => {}
        }
        i += 1;
    }
    opts
}

fn cmd_compress(args: &[String]) {
    if args.len() < 2 {
        print_usage();
        process::exit(1);
    }
    let input_path = &args[0];
    let output_path = &args[1];
    let opts = parse_opts(&args[2..]);

    let t0 = Instant::now();

    if input_path == "-" || output_path == "-" {
        let mut reader: Box<dyn io::Read> = if input_path == "-" {
            Box::new(BufReader::new(io::stdin().lock()))
        } else {
            Box::new(BufReader::new(File::open(input_path).unwrap_or_else(|e| {
                eprintln!("Failed to open '{}': {}", input_path, e);
                process::exit(1);
            })))
        };
        let mut writer: Box<dyn io::Write> = if output_path == "-" {
            Box::new(BufWriter::new(io::stdout().lock()))
        } else {
            Box::new(BufWriter::new(File::create(output_path).unwrap_or_else(|e| {
                eprintln!("Failed to create '{}': {}", output_path, e);
                process::exit(1);
            })))
        };

        let (n_in, n_out) = compress_stream(&mut reader, &mut writer, &opts).unwrap_or_else(|e| {
            eprintln!("Streaming compression failed: {}", e);
            process::exit(1);
        });
        let elapsed = t0.elapsed().as_secs_f64();
        let ratio = if n_out > 0 { n_in as f64 / n_out as f64 } else { 1.0 };
        let bpb = if n_in > 0 { (n_out as f64 * 8.0) / n_in as f64 } else { 0.0 };
        if output_path != "-" {
            println!(
                "Stream-compressed {} -> {} | ratio {:.3}x ({:.3} bpb) | level -{} | {:.3}s",
                format_bytes(n_in),
                format_bytes(n_out),
                ratio,
                bpb,
                opts.level,
                elapsed
            );
        }
        return;
    }

    let data = fs::read(input_path).unwrap_or_else(|e| {
        eprintln!("Failed to read '{}': {}", input_path, e);
        process::exit(1);
    });

    let compressed = compress(&data, &opts);
    let elapsed = t0.elapsed().as_secs_f64();

    fs::write(output_path, &compressed).unwrap_or_else(|e| {
        eprintln!("Failed to write '{}': {}", output_path, e);
        process::exit(1);
    });

    let ratio = if !compressed.is_empty() {
        data.len() as f64 / compressed.len() as f64
    } else {
        1.0
    };
    let bpb = if !data.is_empty() {
        (compressed.len() as f64 * 8.0) / data.len() as f64
    } else {
        0.0
    };
    let speed = if elapsed > 0.0 {
        (data.len() as f64 / (1024.0 * 1024.0)) / elapsed
    } else {
        0.0
    };

    println!(
        "Compressed {} -> {} | ratio {:.3}x ({:.3} bpb) | level -{} | {:.2} MB/s ({:.3}s)",
        format_bytes(data.len() as u64),
        format_bytes(compressed.len() as u64),
        ratio,
        bpb,
        opts.level,
        speed,
        elapsed
    );
}

fn cmd_decompress(args: &[String]) {
    if args.len() < 2 {
        print_usage();
        process::exit(1);
    }
    let input_path = &args[0];
    let output_path = &args[1];

    let t0 = Instant::now();

    if input_path == "-" || output_path == "-" {
        let mut reader: Box<dyn io::Read> = if input_path == "-" {
            Box::new(BufReader::new(io::stdin().lock()))
        } else {
            Box::new(BufReader::new(File::open(input_path).unwrap_or_else(|e| {
                eprintln!("Failed to open '{}': {}", input_path, e);
                process::exit(1);
            })))
        };
        let mut writer: Box<dyn io::Write> = if output_path == "-" {
            Box::new(BufWriter::new(io::stdout().lock()))
        } else {
            Box::new(BufWriter::new(File::create(output_path).unwrap_or_else(|e| {
                eprintln!("Failed to create '{}': {}", output_path, e);
                process::exit(1);
            })))
        };

        let n_out = decompress_stream(&mut reader, &mut writer).unwrap_or_else(|e| {
            eprintln!("Streaming decompression failed: {}", e);
            process::exit(1);
        });
        let elapsed = t0.elapsed().as_secs_f64();
        if output_path != "-" {
            println!(
                "Stream-decompressed -> {} | integrity OK | {:.3}s",
                format_bytes(n_out),
                elapsed
            );
        }
        return;
    }

    let data = fs::read(input_path).unwrap_or_else(|e| {
        eprintln!("Failed to read '{}': {}", input_path, e);
        process::exit(1);
    });

    let restored = decompress(&data).unwrap_or_else(|e| {
        eprintln!("Decompression failed: {}", e);
        process::exit(1);
    });
    let elapsed = t0.elapsed().as_secs_f64();

    fs::write(output_path, &restored).unwrap_or_else(|e| {
        eprintln!("Failed to write '{}': {}", output_path, e);
        process::exit(1);
    });

    let speed = if elapsed > 0.0 {
        (restored.len() as f64 / (1024.0 * 1024.0)) / elapsed
    } else {
        0.0
    };
    println!(
        "Decompressed {} -> {} | integrity OK | {:.2} MB/s ({:.3}s)",
        format_bytes(data.len() as u64),
        format_bytes(restored.len() as u64),
        speed,
        elapsed
    );
}

fn cmd_inspect(args: &[String]) {
    if args.is_empty() {
        print_usage();
        process::exit(1);
    }
    let input_path = &args[0];
    let as_json = args.iter().any(|a| a == "--json");

    let data = fs::read(input_path).unwrap_or_else(|e| {
        eprintln!("Failed to read '{}': {}", input_path, e);
        process::exit(1);
    });

    let stats = inspect(&data).unwrap_or_else(|e| {
        eprintln!("Inspect failed: {}", e);
        process::exit(1);
    });

    if as_json {
        println!("{{");
        println!("  \"version\": {},", stats.version);
        println!("  \"level\": {},", stats.level);
        println!("  \"original_size\": {},", stats.original_size);
        println!("  \"compressed_size\": {},", stats.compressed_size);
        println!("  \"frame_hash\": \"{:016x}\",", stats.frame_hash);
        println!("  \"blocks\": [");
        for (i, b) in stats.blocks.iter().enumerate() {
            let comma = if i + 1 < stats.blocks.len() { "," } else { "" };
            println!(
                "    {{\"index\": {}, \"raw_size\": {}, \"compressed_size\": {}, \"transform\": \"{}\", \"backend\": \"{}\", \"streams\": {}, \"crc32\": \"{:08x}\"}}{}",
                b.index,
                b.raw_size,
                b.compressed_size,
                b.transform.name(),
                b.backend.name(),
                b.stream_count,
                b.crc32,
                comma
            );
        }
        println!("  ]");
        println!("}}");
    } else {
        let ratio = if stats.compressed_size > 0 {
            stats.original_size as f64 / stats.compressed_size as f64
        } else {
            1.0
        };
        let bpb = if stats.original_size > 0 {
            (stats.compressed_size as f64 * 8.0) / stats.original_size as f64
        } else {
            0.0
        };
        println!(
            "PRISM Frame v{} | level -{} | {} -> {} | {:.3}x ({:.3} bpb) | hash {:016x}",
            stats.version,
            stats.level,
            format_bytes(stats.original_size),
            format_bytes(stats.compressed_size as u64),
            ratio,
            bpb,
            stats.frame_hash
        );
        println!(
            "{:<6} {:<12} {:<12} {:<9} {:<18} {:<14} {:<7} {:<10}",
            "Block", "Raw(B)", "Comp(B)", "BPB", "Transform", "Backend", "Streams", "CRC32"
        );
        for b in &stats.blocks {
            let bbpb = if b.raw_size > 0 {
                (b.compressed_size as f64 * 8.0) / b.raw_size as f64
            } else {
                0.0
            };
            println!(
                "{:<6} {:<12} {:<12} {:<9.3} {:<18} {:<14} {:<7} {:08x}",
                b.index,
                b.raw_size,
                b.compressed_size,
                bbpb,
                b.transform.name(),
                b.backend.name(),
                b.stream_count,
                b.crc32
            );
        }
    }
}

fn cmd_verify(args: &[String]) {
    if args.is_empty() {
        print_usage();
        process::exit(1);
    }
    let input_path = &args[0];
    let opts = parse_opts(&args[1..]);
    let data = fs::read(input_path).unwrap_or_else(|e| {
        eprintln!("Failed to read '{}': {}", input_path, e);
        process::exit(1);
    });

    let t0 = Instant::now();
    let comp = compress(&data, &opts);
    let c_time = t0.elapsed().as_secs_f64();

    let t1 = Instant::now();
    let dec = decompress(&comp).unwrap_or_else(|e| {
        eprintln!("Verification FAILED (decompress error): {}", e);
        process::exit(1);
    });
    let d_time = t1.elapsed().as_secs_f64();

    if dec != data {
        eprintln!("Verification FAILED: byte mismatch!");
        process::exit(1);
    }

    let ratio = data.len() as f64 / comp.len().max(1) as f64;
    let bpb = (comp.len() as f64 * 8.0) / data.len().max(1) as f64;
    println!(
        "PASS [100% bit-exact] {} -> {} ({:.3}x, {:.3} bpb) | comp {:.3}s, decomp {:.3}s",
        data.len(),
        comp.len(),
        ratio,
        bpb,
        c_time,
        d_time
    );
}

fn cmd_bench(args: &[String]) {
    if args.is_empty() {
        print_usage();
        process::exit(1);
    }
    let input_path = &args[0];
    let data = fs::read(input_path).unwrap_or_else(|e| {
        eprintln!("Failed to read '{}': {}", input_path, e);
        process::exit(1);
    });

    println!(
        "Benchmarking '{}' ({}):",
        input_path,
        format_bytes(data.len() as u64)
    );
    println!(
        "{:<10} {:<12} {:<9} {:<9} {:<11} {:<11} {:<32}",
        "Preset", "Comp(B)", "Ratio", "BPB", "Comp MB/s", "Dec MB/s", "Winners"
    );
    for &level in &[1u8, 3u8, 9u8] {
        let opts = CompressOptions::with_level(level);
        let t0 = Instant::now();
        let comp = compress(&data, &opts);
        let ct = t0.elapsed().as_secs_f64().max(1e-9);

        let t1 = Instant::now();
        let dec = decompress(&comp).expect("round-trip failed");
        let dt = t1.elapsed().as_secs_f64().max(1e-9);
        assert_eq!(dec, data, "bit-exact mismatch!");

        let stats = inspect(&comp).unwrap();
        let win: String = stats
            .blocks
            .iter()
            .take(2)
            .map(|b| format!("{}+{}", b.transform.name(), b.backend.name()))
            .collect::<Vec<_>>()
            .join(" | ");

        let ratio = data.len() as f64 / comp.len().max(1) as f64;
        let bpb = (comp.len() as f64 * 8.0) / data.len().max(1) as f64;
        let mb = data.len() as f64 / (1024.0 * 1024.0);
        println!(
            "PRISM -{:<3} {:<12} {:<9.3} {:<9.3} {:<11.2} {:<11.2} {:<32}",
            level,
            comp.len(),
            ratio,
            bpb,
            mb / ct,
            mb / dt,
            win
        );
    }
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.is_empty() {
        print_usage();
        process::exit(1);
    }

    match args[0].as_str() {
        "compress" | "c" => cmd_compress(&args[1..]),
        "decompress" | "d" => cmd_decompress(&args[1..]),
        "inspect" | "i" => cmd_inspect(&args[1..]),
        "verify" | "v" => cmd_verify(&args[1..]),
        "bench" | "b" => cmd_bench(&args[1..]),
        "-h" | "--help" | "help" => print_usage(),
        "-V" | "--version" | "version" => println!("prism {}", env!("CARGO_PKG_VERSION")),
        other => {
            eprintln!("Unknown subcommand: '{}'", other);
            print_usage();
            process::exit(1);
        }
    }
}
