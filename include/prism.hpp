/*
 * PRISM Lossless Compression Engine — Modern C++17 Header-Only Wrapper (v1.1.0)
 * Repository: https://github.com/MinaryHub/PRISM
 * License: MIT OR Apache-2.0
 *
 * Drop-in C++17 API built on top of `prism.h` (`libprism_codec`).
 *
 * Quickstart:
 *   #include "prism.hpp"
 *   auto compressed = prism::compress("hello world hello world", prism::Level::Balanced);
 *   std::string restored = prism::decompress_string(compressed);
 */

#ifndef PRISM_CODEC_HPP
#define PRISM_CODEC_HPP

#include "prism.h"

#include <cstdint>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace prism {

/// Compression speed/ratio presets.
enum class Level : int {
    Fast     = PRISM_LEVEL_FAST,     // -1: Fast LZ-rANS + ASTD (beats xz -9 on average)
    Balanced = PRISM_LEVEL_BALANCED, // -3: Recommended default (CM-ARC Lite + ASTD)
    Ultra    = PRISM_LEVEL_ULTRA,    // -9: Maximum compression (CM-ARC Ultra + ASTD)
};

/// Exception thrown when PRISM rejects corrupt, truncated, or tampered data.
class Error : public std::runtime_error {
public:
    explicit Error(int code, const std::string& msg)
        : std::runtime_error(msg), code_(code) {}

    /// Native PRISM_ERR_* error code (< 0).
    int code() const noexcept { return code_; }

private:
    int code_;
};

namespace detail {

inline std::string error_message(int code) {
    switch (code) {
        case PRISM_ERR_INVALID_ARG:      return "PRISM error (-1): invalid argument";
        case PRISM_ERR_BUFFER_TOO_SMALL: return "PRISM error (-2): destination buffer too small";
        case PRISM_ERR_CORRUPT:          return "PRISM error (-3): corrupt or unsupported PRISM stream";
        case PRISM_ERR_CHECKSUM:         return "PRISM error (-4): integrity checksum mismatch (data corrupted)";
        case PRISM_ERR_INTERNAL:         return "PRISM error (-99): internal codec error";
        default:                         return "PRISM error (" + std::to_string(code) + ")";
    }
}

} // namespace detail

/// Returns the native PRISM library version string (e.g. "1.1.0").
inline std::string version() {
    const char* v = ::prism_version();
    return v ? std::string(v) : std::string("unknown");
}

/// Compresses raw byte buffer losslessly into a `.prsm` frame.
inline std::vector<uint8_t> compress(const void* data, size_t len, Level level = Level::Balanced) {
    const size_t cap = ::prism_compress_bound(len);
    std::vector<uint8_t> out(cap);
    const prism_ssize_t n = ::prism_compress(
        static_cast<const uint8_t*>(data),
        len,
        out.data(),
        out.size(),
        static_cast<int>(level)
    );
    if (n < 0) {
        throw Error(static_cast<int>(n), detail::error_message(static_cast<int>(n)));
    }
    out.resize(static_cast<size_t>(n));
    return out;
}

/// Compresses a `std::vector<uint8_t>` losslessly.
inline std::vector<uint8_t> compress(const std::vector<uint8_t>& input, Level level = Level::Balanced) {
    return compress(input.empty() ? nullptr : input.data(), input.size(), level);
}

/// Compresses a UTF-8 `std::string_view` losslessly.
inline std::vector<uint8_t> compress(std::string_view text, Level level = Level::Balanced) {
    return compress(text.empty() ? nullptr : text.data(), text.size(), level);
}

/// Reads the exact original uncompressed size from a `.prsm` frame header without decompressing.
inline uint64_t uncompressed_size(const void* data, size_t len) {
    const int64_t sz = ::prism_uncompressed_size(static_cast<const uint8_t*>(data), len);
    if (sz < 0) {
        throw Error(static_cast<int>(sz), detail::error_message(static_cast<int>(sz)));
    }
    return static_cast<uint64_t>(sz);
}

inline uint64_t uncompressed_size(const std::vector<uint8_t>& compressed) {
    return uncompressed_size(compressed.empty() ? nullptr : compressed.data(), compressed.size());
}

/// Decompresses a `.prsm` frame into exact original bytes, verifying per-block CRC32 & frame hash.
inline std::vector<uint8_t> decompress(const void* data, size_t len) {
    const uint64_t orig_sz = uncompressed_size(data, len);
    if (orig_sz == 0) {
        return {};
    }
    std::vector<uint8_t> out(static_cast<size_t>(orig_sz));
    const prism_ssize_t n = ::prism_decompress(
        static_cast<const uint8_t*>(data),
        len,
        out.data(),
        out.size()
    );
    if (n < 0) {
        throw Error(static_cast<int>(n), detail::error_message(static_cast<int>(n)));
    }
    out.resize(static_cast<size_t>(n));
    return out;
}

inline std::vector<uint8_t> decompress(const std::vector<uint8_t>& compressed) {
    return decompress(compressed.empty() ? nullptr : compressed.data(), compressed.size());
}

/// Decompresses a `.prsm` frame directly into a `std::string`.
inline std::string decompress_string(const std::vector<uint8_t>& compressed) {
    auto bytes = decompress(compressed);
    return std::string(reinterpret_cast<const char*>(bytes.data()), bytes.size());
}

} // namespace prism

#endif /* PRISM_CODEC_HPP */
