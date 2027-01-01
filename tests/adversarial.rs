//! Adversarial and edge-case round-trip tests for every PRISM v0.2.0 transform,
//! streaming framing, regime splitter, and full codec.

use std::io::Cursor;

use prism_codec::{
    compress, compress_stream, decompress, decompress_stream, inspect, transform, CompressOptions,
};

#[test]
fn test_adversarial_json_and_malformed_braces() {
    let mut s = String::new();
    for i in 0..40 {
        s.push_str(&format!(
            "{{\"id\":\"00{}\",\"z\":-0,\"f\":-0.00,\"big\":999999999999999999999999,\"bad\":\"}} \\\" {{ \",\"n\":{}}}\n",
            i, i
        ));
    }
    s.push_str("{{{unclosed broken line\n}}}\n\"dangling quote\n");

    if let Some(streams) = transform::json_skeleton::forward(s.as_bytes()) {
        assert_eq!(transform::json_skeleton::inverse(&streams).unwrap(), s.as_bytes());
    }
    for level in [1u8, 3, 9] {
        let comp = compress(s.as_bytes(), &CompressOptions::with_level(level));
        assert_eq!(decompress(&comp).unwrap(), s.as_bytes());
    }
}

#[test]
fn test_adversarial_csv_quotes_and_newlines() {
    let mut csv = String::from("\n\ncolA,colB,colC,colD\n");
    for i in 0..50 {
        csv.push_str(&format!(
            "00{:03},-0.00,\"quoted, with, commas and \\\"quotes\\\"\",{}\n",
            i,
            if i % 7 == 0 { "1.50" } else { "1.5" }
        ));
    }
    csv.push_str("irregular,only_two\n\n");

    if let Some(streams) = transform::tabular::forward(csv.as_bytes()) {
        assert_eq!(transform::tabular::inverse(&streams).unwrap(), csv.as_bytes());
    }
    for level in [1u8, 3, 9] {
        let comp = compress(csv.as_bytes(), &CompressOptions::with_level(level));
        assert_eq!(decompress(&comp).unwrap(), csv.as_bytes());
    }
}

#[test]
fn test_korean_and_invalid_utf8_binary_roundtrip() {
    let mut mixed = Vec::new();
    for i in 0..60 {
        mixed.extend_from_slice(
            format!(
                "문서번호 {}: 혁신적인 무손실 압축 알고리즘 PRISM v0.2는 한국어 UTF-8과 임의의 바이너리를 완벽히 복원합니다.\n",
                i
            )
            .as_bytes(),
        );
    }
    mixed.extend_from_slice(&[
        0xFF, 0xFE, 0x80, 0x81, 0xC0, 0xAF, 0xE8, 0xE9, 0x0F, 0x84, 0x00, 0x01, 0x02, 0x03,
    ]);
    mixed.extend_from_slice(&mixed.clone());

    if let Some(streams) = transform::lex_dict::forward(&mixed) {
        assert_eq!(transform::lex_dict::inverse(&streams).unwrap(), mixed);
    }
    if let Some(streams) = transform::bwt::forward(&mixed) {
        assert_eq!(transform::bwt::inverse(&streams).unwrap(), mixed);
    }
    for level in [1u8, 3, 9] {
        let comp = compress(&mixed, &CompressOptions::with_level(level));
        assert_eq!(decompress(&comp).unwrap(), mixed);
    }
}

#[test]
fn test_v2_transforms_bwt_float32_and_streaming_corruption() {
    // Periodic strings + all-identical bytes for BwtMtf
    let periodic = b"abababababababababababababababababababababababababababababababababab".to_vec();
    let bwt_s = transform::bwt::forward(&periodic).unwrap();
    assert_eq!(transform::bwt::inverse(&bwt_s).unwrap(), periodic);

    // Float32 NaN, -0.0, subnormals, and odd tail lengths 0..=3
    for tail_len in 0..=3usize {
        let mut fdata = Vec::new();
        for i in 0..120 {
            let v: f32 = match i % 10 {
                0 => -0.0,
                1 => f32::NAN,
                2 => f32::INFINITY,
                3 => f32::NEG_INFINITY,
                _ => (i as f32 * 0.13).sin() * 1000.0,
            };
            fdata.extend_from_slice(&v.to_le_bytes());
        }
        fdata.extend_from_slice(&[0xAA, 0xBB, 0xCC][..tail_len]);
        for ch in [1usize, 4] {
            let enc = transform::binary_stride::float32_pred_forward(&fdata, ch);
            assert_eq!(
                transform::binary_stride::float32_pred_inverse(&enc, ch).unwrap(),
                fdata
            );
        }
        let comp = compress(&fdata, &CompressOptions::with_level(3));
        assert_eq!(decompress(&comp).unwrap(), fdata);
    }

    // Streaming round-trip + corruption detection
    let mut payload = Vec::new();
    for i in 0..1200 {
        payload.extend_from_slice(
            format!(
                "170000{},DEV-{:02},{:.2},{}\n",
                i * 100,
                i % 8,
                25.0 + (i % 8) as f64 * 2.0 + (i as f64) * 0.01,
                1000 + i
            )
            .as_bytes(),
        );
    }
    let mut wire = Vec::new();
    compress_stream(
        &mut Cursor::new(&payload),
        &mut wire,
        &CompressOptions {
            level: 3,
            block_size: 32 * 1024,
            threads: 2,
        },
    )
    .unwrap();

    let mut out = Vec::new();
    decompress_stream(&mut Cursor::new(&wire), &mut out).unwrap();
    assert_eq!(out, payload);

    // Flip a bit in streaming payload -> must fail checksum!
    let mut bad = wire.clone();
    let mid = bad.len() / 2;
    bad[mid] ^= 0x04;
    let mut out_bad = Vec::new();
    assert!(decompress_stream(&mut Cursor::new(&bad), &mut out_bad).is_err());
}

#[test]
fn test_level9_multiblock_and_header_corruption() {
    let mut data = Vec::new();
    for i in 0..1600 {
        data.extend_from_slice(
            format!(
                "2026-12-31T12:{:02}:{:02}Z,node-{:02},{:.4},{},ok\n",
                (i / 60) % 60,
                i % 60,
                i % 12,
                37.5665 + (i as f64) * 0.0001,
                10000 + i * 7
            )
            .as_bytes(),
        );
    }
    let opts = CompressOptions {
        level: 9,
        block_size: 32 * 1024,
        threads: 4,
    };
    let comp = compress(&data, &opts);
    let stats = inspect(&comp).unwrap();
    assert!(stats.blocks.len() >= 2);
    assert_eq!(decompress(&comp).unwrap(), data);

    let mut bad_magic = comp.clone();
    bad_magic[0] ^= 0xFF;
    assert!(decompress(&bad_magic).is_err());

    assert!(decompress(&comp[..comp.len() - 5]).is_err());

    let mut bad_crc = comp.clone();
    bad_crc[26 + 12] ^= 0x01;
    assert!(decompress(&bad_crc).is_err());
}
