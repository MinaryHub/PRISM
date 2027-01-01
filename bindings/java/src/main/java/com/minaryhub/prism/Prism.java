package com.minaryhub.prism;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Locale;

/**
 * PRISM Lossless Compression Engine — Java / Kotlin Library (v1.1.0).
 *
 * <p>Drop {@code prism-codec-1.1.0.jar} onto your classpath — native libraries for
 * Linux, macOS (Apple Silicon &amp; Intel), and Windows are embedded inside the JAR
 * and extracted automatically on first use (Java 8+ compatible, zero external dependencies).
 *
 * <pre>{@code
 * byte[] compressed = Prism.compress(rawBytes, Prism.LEVEL_BALANCED);
 * byte[] restored   = Prism.decompress(compressed);
 * }</pre>
 */
public final class Prism {

    /** Fast LZ-rANS + ASTD preset (-1). */
    public static final int LEVEL_FAST = 1;
    /** Recommended balanced CM-ARC Lite + ASTD preset (-3). */
    public static final int LEVEL_BALANCED = 3;
    /** Maximum compression CM-ARC Ultra + ASTD preset (-9). */
    public static final int LEVEL_ULTRA = 9;

    static {
        loadNativeLibrary();
    }

    private Prism() {}

    private static void loadNativeLibrary() {
        // 1. Explicit override via -Dprism.library.path or PRISM_LIB_PATH
        String explicit = System.getProperty("prism.library.path");
        if (explicit == null || explicit.isEmpty()) {
            explicit = System.getenv("PRISM_LIB_PATH");
        }
        if (explicit != null && !explicit.isEmpty()) {
            System.load(explicit);
            return;
        }

        // 2. Embedded multi-OS native binary inside /native/<os>-<arch>/<libName>
        String osName = System.getProperty("os.name", "").toLowerCase(Locale.ROOT);
        String osArch = System.getProperty("os.arch", "").toLowerCase(Locale.ROOT);

        final String os;
        final String libName;
        if (osName.contains("win")) {
            os = "windows";
            libName = "prism_codec.dll";
        } else if (osName.contains("mac") || osName.contains("darwin")) {
            os = "macos";
            libName = "libprism_codec.dylib";
        } else {
            os = "linux";
            libName = "libprism_codec.so";
        }

        final String arch = (osArch.contains("aarch64") || osArch.contains("arm64"))
                ? "aarch64"
                : "x86_64";

        String resourcePath = "/native/" + os + "-" + arch + "/" + libName;
        try (InputStream in = Prism.class.getResourceAsStream(resourcePath)) {
            if (in != null) {
                Path tmpDir = Files.createTempDirectory("prism-jni-");
                Path tmpLib = tmpDir.resolve(libName);
                Files.copy(in, tmpLib, StandardCopyOption.REPLACE_EXISTING);
                tmpLib.toFile().deleteOnExit();
                tmpDir.toFile().deleteOnExit();
                System.load(tmpLib.toAbsolutePath().toString());
                return;
            }
        } catch (IOException e) {
            throw new UnsatisfiedLinkError("Failed to extract embedded PRISM library " + resourcePath + ": " + e);
        }

        // 3. Fallback to standard java.library.path
        System.loadLibrary("prism_codec");
    }

    private static native String nativeVersion();
    private static native byte[] nativeCompress(byte[] input, int level);
    private static native byte[] nativeDecompress(byte[] input);
    private static native long nativeUncompressedSize(byte[] input);

    /** Returns the native PRISM codec version string (e.g. "1.1.0"). */
    public static String version() {
        return nativeVersion();
    }

    /** Compresses bytes losslessly at the recommended Balanced preset (-3). */
    public static byte[] compress(byte[] input) {
        return compress(input, LEVEL_BALANCED);
    }

    /** Compresses bytes losslessly at {@code level} (1 = Fast, 3 = Balanced, 9 = Ultra). */
    public static byte[] compress(byte[] input, int level) {
        if (input == null) {
            throw new PrismException("input byte[] must not be null");
        }
        return nativeCompress(input, level);
    }

    /** Decompresses a {@code .prsm} byte array and verifies CRC32 + 64-bit frame checksums. */
    public static byte[] decompress(byte[] compressed) {
        if (compressed == null || compressed.length == 0) {
            throw new PrismException("compressed byte[] must not be null or empty");
        }
        return nativeDecompress(compressed);
    }

    /** Inspects the {@code .prsm} header and returns the exact original uncompressed byte count. */
    public static long uncompressedSize(byte[] compressed) {
        if (compressed == null || compressed.length == 0) {
            throw new PrismException("compressed byte[] must not be null or empty");
        }
        return nativeUncompressedSize(compressed);
    }

    /** Compresses a UTF-8 String losslessly. */
    public static byte[] compressString(String text, int level) {
        if (text == null) {
            throw new PrismException("input String must not be null");
        }
        return compress(text.getBytes(StandardCharsets.UTF_8), level);
    }

    /** Decompresses a {@code .prsm} byte array into a UTF-8 String. */
    public static String decompressString(byte[] compressed) {
        return new String(decompress(compressed), StandardCharsets.UTF_8);
    }

    /** Compresses a file on disk to {@code .prsm} format. Returns compressed byte count. */
    public static long compressFile(Path src, Path dst, int level) throws IOException {
        byte[] raw = Files.readAllBytes(src);
        byte[] comp = compress(raw, level);
        Files.write(dst, comp);
        return comp.length;
    }

    /** Decompresses a {@code .prsm} file on disk with full integrity verification. Returns restored byte count. */
    public static long decompressFile(Path src, Path dst) throws IOException {
        byte[] comp = Files.readAllBytes(src);
        byte[] raw = decompress(comp);
        Files.write(dst, raw);
        return raw.length;
    }
}
