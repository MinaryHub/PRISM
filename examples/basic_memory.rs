//! PRISM Rust Library Example 1: In-Memory Compression, Frame Inspection & Lossless Verification
//!
//! Run with:
//!   cargo run --release --example basic_memory

use std::fs;
use std::path::Path;
use std::time::Instant;

use prism_codec::{compress, decompress, inspect, CompressOptions, LIBRARY_VERSION};

fn main() {
    println!("=== PRISM Rust SDK Example: In-Memory Compression (v{}) ===\n", LIBRARY_VERSION);

    let sample_path = Path::new("examples/sample_data/sample_sensors.csv");
    let raw = fs::read(sample_path).unwrap_or_else(|_| {
        // Fallback synthetic CSV if executed from outside repository root
        let mut s = String::from("epoch_ms,device_id,temp_c,seq_no\n");
        for i in 0..300 {
            s.push_str(&format!(
                "{},DEV-{:02},{:.2},{}\n",
                1767182400000u64 + i * 250,
                i % 8,
                22.4 + (i % 8) as f64 * 0.5 + (i as f64) * 0.01,
                10000 + i
            ));
        }
        s.into_bytes()
    });

    println!("Input size: {} bytes\n", raw.len());

    for &level in &[1u8, 3, 9] {
        let opts = CompressOptions::with_level(level);
        let t0 = Instant::now();
        let compressed = compress(&raw, &opts);
        let enc_ms = t0.elapsed().as_secs_f64() * 1000.0;

        let stats = inspect(&compressed).expect("failed to inspect PRISM frame");

        let t1 = Instant::now();
        let restored = decompress(&compressed).expect("failed to decompress PRISM frame");
        let dec_ms = t1.elapsed().as_secs_f64() * 1000.0;

        assert_eq!(restored, raw, "bit-exact round-trip check failed!");

        let ratio = raw.len() as f64 / compressed.len() as f64;
        let bpb = (compressed.len() as f64 * 8.0) / raw.len() as f64;
        let blk0 = &stats.blocks[0];

        println!(
            "Level -{} | {:>6} B -> {:>5} B | {:>6.2}x ({:.3} bpb) | enc {:5.1} ms, dec {:5.1} ms | {} + {} ({} streams)",
            level,
            raw.len(),
            compressed.len(),
            ratio,
            bpb,
            enc_ms,
            dec_ms,
            blk0.transform.name(),
            blk0.backend.name(),
            blk0.stream_count
        );
    }

    println!("\n100% bit-exact lossless restoration verified across all levels!");
}
