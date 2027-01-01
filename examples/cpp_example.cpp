/*
 * PRISM Modern C++17 Library Example (v1.1.0)
 *
 * Build & run on Linux (after `cargo build --release`):
 *   g++ -std=c++17 -O2 examples/cpp_example.cpp -Iinclude -Ltarget/release -lprism_codec \
 *       -Wl,-rpath,"$PWD/target/release" -o /tmp/prism_cpp_example
 *   /tmp/prism_cpp_example
 */

#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>

#include "prism.hpp"

int main() {
    std::cout << "=== PRISM C++17 Library Example (v" << prism::version() << ") ===\n\n";

    // Build realistic IoT CSV payload
    std::ostringstream oss;
    oss << "epoch_ms,device_id,temp_c,status\n";
    for (int i = 0; i < 300; ++i) {
        oss << (1767182400000LL + i * 250LL)
            << ",DEV-0" << (i % 8)
            << "," << std::fixed << std::setprecision(2) << (22.0 + (i % 8) * 0.5 + i * 0.01)
            << ",NOMINAL\n";
    }
    const std::string raw = oss.str();

    // Compress at Fast, Balanced, and Ultra presets
    for (auto [name, lvl] : {
             std::pair{"Fast (-1)",     prism::Level::Fast},
             std::pair{"Balanced (-3)", prism::Level::Balanced},
             std::pair{"Ultra (-9)",    prism::Level::Ultra},
         }) {
        auto comp = prism::compress(raw, lvl);
        auto orig_sz = prism::uncompressed_size(comp);
        std::string restored = prism::decompress_string(comp);

        if (orig_sz != raw.size() || restored != raw) {
            std::cerr << "Verification FAILED for " << name << "!\n";
            return 1;
        }
        double ratio = static_cast<double>(raw.size()) / static_cast<double>(comp.size());
        std::cout << std::left << std::setw(14) << name
                  << " | " << raw.size() << " B -> " << comp.size() << " B"
                  << " (" << std::fixed << std::setprecision(2) << ratio << "x) OK\n";
    }

    // Korean UTF-8 string round-trip
    std::string ko = "PRISM C++17 라이브러리는 한글과 바이너리를 100% 무손실로 복원합니다.\n";
    for (int i = 0; i < 4; ++i) ko += ko;
    auto ko_comp = prism::compress(ko, prism::Level::Balanced);
    if (prism::decompress_string(ko_comp) != ko) {
        std::cerr << "Korean UTF-8 round-trip FAILED!\n";
        return 1;
    }
    std::cout << "\nKorean UTF-8: " << ko.size() << " B -> " << ko_comp.size() << " B OK\n";

    // 1-bit tamper detection test
    auto tampered = prism::compress(raw, prism::Level::Balanced);
    tampered[tampered.size() / 2] ^= 0x01;
    try {
        (void)prism::decompress(tampered);
        std::cerr << "ERROR: Tampered buffer was not rejected!\n";
        return 1;
    } catch (const prism::Error& e) {
        std::cout << "Tamper test PASSED — caught prism::Error (code=" << e.code()
                  << "): " << e.what() << "\n";
    }
    return 0;
}
