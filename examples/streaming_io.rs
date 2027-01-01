//! PRISM Rust Library Example 2: Bounded-Memory Streaming Compression & Decompression
//!
//! Run with:
//!   cargo run --release --example streaming_io

use std::io::Cursor;

use prism_codec::{compress_stream, decompress_stream, inspect, CompressOptions};

fn main() {
    println!("=== PRISM Rust SDK Example: Bounded-Memory Streaming I/O ===\n");

    // Build a heterogeneous stream: 120 KiB NDJSON followed by 64 KiB structured float32 waveform
    let mut input = Vec::new();
    for i in 0..800 {
        input.extend_from_slice(
            format!(
                "{{\"seq\":{},\"svc\":\"edge-{}\",\"latency_ms\":{:.2},\"status\":200}}\n",
                50_000 + i,
                i % 4,
                11.50 + ((i % 20) as f64) * 0.08
            )
            .as_bytes(),
        );
    }
    for i in 0..16_000u32 {
        let sample = ((i as f32) * 0.02).sin() * 100.0;
        input.extend_from_slice(&sample.to_le_bytes());
    }

    let opts = CompressOptions {
        level: 3,
        block_size: 64 * 1024, // 64 KiB streaming block cap
        threads: 0,            // auto-detect CPU cores
    };

    let mut wire = Vec::new();
    let (bytes_in, bytes_out) =
        compress_stream(&mut Cursor::new(&input), &mut wire, &opts).expect("compress_stream failed");

    println!(
        "Stream-compressed {} B -> {} B ({:.2}x, {:.3} bpb)",
        bytes_in,
        bytes_out,
        bytes_in as f64 / bytes_out as f64,
        (bytes_out as f64 * 8.0) / bytes_in as f64
    );

    // Inspect auto-split blocks inside the streaming frame
    let stats = inspect(&wire).expect("inspect failed");
    println!("Blocks emitted: {}", stats.blocks.len());
    for blk in &stats.blocks {
        println!(
            "  Block {:>2}: {:>6} B -> {:>5} B | {:<18} + {:<12} ({} streams)",
            blk.index,
            blk.raw_size,
            blk.compressed_size,
            blk.transform.name(),
            blk.backend.name(),
            blk.stream_count
        );
    }

    let mut restored = Vec::new();
    let dec_bytes =
        decompress_stream(&mut Cursor::new(&wire), &mut restored).expect("decompress_stream failed");
    assert_eq!(dec_bytes as usize, input.len());
    assert_eq!(restored, input);

    println!("\nStreaming round-trip PASSED ({} bytes verified 100% bit-exact)!", dec_bytes);
}
