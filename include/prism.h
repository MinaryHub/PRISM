/*
 * PRISM Lossless Compression Engine — C/C++ Native SDK Header (v1.0.0)
 * Repository: https://github.com/MinaryHub/PRISM
 * License: MIT OR Apache-2.0
 */

#ifndef PRISM_CODEC_H
#define PRISM_CODEC_H

#include <stddef.h>
#include <stdint.h>

#ifdef _WIN32
  #include <BaseTsd.h>
  typedef SSIZE_T prism_ssize_t;
#else
  #include <sys/types.h>
  typedef ssize_t prism_ssize_t;
#endif

#ifdef __cplusplus
extern "C" {
#endif

/* Error codes returned by PRISM C API functions (< 0). */
#define PRISM_ERR_INVALID_ARG      (-1)
#define PRISM_ERR_BUFFER_TOO_SMALL (-2)
#define PRISM_ERR_CORRUPT          (-3)
#define PRISM_ERR_CHECKSUM         (-4)
#define PRISM_ERR_INTERNAL         (-99)

/* Recommended compression levels */
#define PRISM_LEVEL_FAST     1
#define PRISM_LEVEL_BALANCED 3
#define PRISM_LEVEL_ULTRA    9

/**
 * Returns a static NUL-terminated UTF-8 library version string (e.g. "1.0.0").
 */
const char *prism_version(void);

/**
 * Returns the conservative maximum compressed size (in bytes) for an input of `raw_len` bytes.
 * Allocate at least `prism_compress_bound(src_len)` bytes for `dst` when calling `prism_compress`.
 */
size_t prism_compress_bound(size_t raw_len);

/**
 * Compresses `src[0..src_len]` into `dst[0..dst_cap]` using compression `level` (1, 3, or 9).
 *
 * @return Compressed byte length (>= 0) on success, or negative PRISM_ERR_* on failure.
 */
prism_ssize_t prism_compress(
    const uint8_t *src,
    size_t src_len,
    uint8_t *dst,
    size_t dst_cap,
    int level
);

/**
 * Reads a `.prsm` frame header without decompressing payloads and returns the exact
 * uncompressed byte length (>= 0), or negative PRISM_ERR_* on failure.
 */
int64_t prism_uncompressed_size(
    const uint8_t *src,
    size_t src_len
);

/**
 * Decompresses `src[0..src_len]` into `dst[0..dst_cap]`, verifying per-block CRC32
 * and frame-level integrity checksums.
 *
 * @return Restored byte length (>= 0) on success, or negative PRISM_ERR_* on failure.
 */
prism_ssize_t prism_decompress(
    const uint8_t *src,
    size_t src_len,
    uint8_t *dst,
    size_t dst_cap
);

#ifdef __cplusplus
}
#endif

#endif /* PRISM_CODEC_H */
