/*
 * PRISM C/C++ Native SDK Example (v1.0.0)
 *
 * Build & run on Linux (after `cargo build --release`):
 *   gcc -O2 examples/c_example.c -Iinclude -Ltarget/release -lprism_codec \
 *       -Wl,-rpath,'$ORIGIN/../target/release' -lm -lpthread -ldl -o /tmp/prism_c_example
 *   /tmp/prism_c_example
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "prism.h"

int main(void) {
    printf("=== PRISM C FFI SDK Example (libprism_codec v%s) ===\n\n", prism_version());

    /* Build a realistic 16 KB NDJSON payload */
    const size_t rows = 200;
    const size_t raw_cap = rows * 128;
    char *raw = (char *)malloc(raw_cap);
    if (!raw) {
        fprintf(stderr, "allocation failed\n");
        return 1;
    }

    size_t raw_len = 0;
    for (size_t i = 0; i < rows; i++) {
        int written = snprintf(
            raw + raw_len,
            raw_cap - raw_len,
            "{\"id\":%zu,\"device\":\"sensor-%02zu\",\"temp_c\":%.2f,\"ok\":true}\n",
            10000 + i,
            i % 8,
            21.50 + (double)(i % 8) * 0.4 + (double)i * 0.01
        );
        if (written < 0) {
            free(raw);
            return 1;
        }
        raw_len += (size_t)written;
    }

    /* 1. Allocate upper-bound buffer and compress at Balanced level (3) */
    size_t comp_cap = prism_compress_bound(raw_len);
    uint8_t *comp = (uint8_t *)malloc(comp_cap);
    if (!comp) {
        free(raw);
        return 1;
    }

    prism_ssize_t comp_len = prism_compress(
        (const uint8_t *)raw,
        raw_len,
        comp,
        comp_cap,
        PRISM_LEVEL_BALANCED
    );
    if (comp_len < 0) {
        fprintf(stderr, "prism_compress failed with error %zd\n", comp_len);
        free(comp);
        free(raw);
        return 1;
    }

    double ratio = (double)raw_len / (double)comp_len;
    printf("Compressed: %zu B -> %zd B (%.2fx ratio, %.3f bpb)\n",
           raw_len, comp_len, ratio, ((double)comp_len * 8.0) / (double)raw_len);

    /* 2. Query uncompressed size directly from frame header and decompress */
    int64_t orig_sz = prism_uncompressed_size(comp, (size_t)comp_len);
    if (orig_sz < 0 || (size_t)orig_sz != raw_len) {
        fprintf(stderr, "prism_uncompressed_size mismatch: %lld vs %zu\n",
                (long long)orig_sz, raw_len);
        free(comp);
        free(raw);
        return 1;
    }

    uint8_t *restored = (uint8_t *)malloc((size_t)orig_sz);
    prism_ssize_t dec_len = prism_decompress(comp, (size_t)comp_len, restored, (size_t)orig_sz);
    if (dec_len != (prism_ssize_t)raw_len || memcmp(restored, raw, raw_len) != 0) {
        fprintf(stderr, "bit-exact verification FAILED!\n");
        free(restored);
        free(comp);
        free(raw);
        return 1;
    }
    printf("Decompressed: %zd B — 100%% bit-exact match verified!\n", dec_len);

    /* 3. Verify 1-bit tamper detection */
    comp[comp_len / 2] ^= 0x01;
    prism_ssize_t bad = prism_decompress(comp, (size_t)comp_len, restored, (size_t)orig_sz);
    if (bad >= 0) {
        fprintf(stderr, "ERROR: 1-bit corruption was not detected!\n");
        free(restored);
        free(comp);
        free(raw);
        return 1;
    }
    printf("Tamper test: 1-bit flip cleanly rejected with PRISM error code %zd!\n", bad);

    free(restored);
    free(comp);
    free(raw);
    return 0;
}
