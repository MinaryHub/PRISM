using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;

namespace MinaryHub.Prism;

/// <summary>
/// High-performance 100% lossless PRISM compression library for C# / .NET.
/// Automatically resolves bundled native libraries for Windows, Linux, and macOS.
/// </summary>
public static class PrismCodec
{
    private const string NativeLibName = "prism_codec";

    static PrismCodec()
    {
        NativeLibrary.SetDllImportResolver(typeof(PrismCodec).Assembly, ResolveNativeLibrary);
    }

    private static IntPtr ResolveNativeLibrary(string libraryName, Assembly assembly, DllImportSearchPath? searchPath)
    {
        if (libraryName != NativeLibName)
            return IntPtr.Zero;

        // 1. Explicit environment variable override
        string? envPath = Environment.GetEnvironmentVariable("PRISM_LIB_PATH");
        if (!string.IsNullOrEmpty(envPath) && File.Exists(envPath) &&
            NativeLibrary.TryLoad(envPath, out IntPtr envHandle))
        {
            return envHandle;
        }

        string fileName;
        string rid;
        if (RuntimeInformation.IsOSPlatform(OSPlatform.Windows))
        {
            fileName = "prism_codec.dll";
            rid = RuntimeInformation.ProcessArchitecture == Architecture.Arm64 ? "win-arm64" : "win-x64";
        }
        else if (RuntimeInformation.IsOSPlatform(OSPlatform.OSX))
        {
            fileName = "libprism_codec.dylib";
            rid = RuntimeInformation.ProcessArchitecture == Architecture.Arm64 ? "osx-arm64" : "osx-x64";
        }
        else
        {
            fileName = "libprism_codec.so";
            rid = RuntimeInformation.ProcessArchitecture == Architecture.Arm64 ? "linux-arm64" : "linux-x64";
        }

        string baseDir = AppContext.BaseDirectory;
        string? asmDir = Path.GetDirectoryName(assembly.Location);
        string[] candidates =
        [
            Path.Combine(baseDir, "runtimes", rid, "native", fileName),
            Path.Combine(baseDir, fileName),
            asmDir is not null ? Path.Combine(asmDir, "runtimes", rid, "native", fileName) : string.Empty,
            asmDir is not null ? Path.Combine(asmDir, fileName) : string.Empty,
        ];

        foreach (string cand in candidates)
        {
            if (!string.IsNullOrEmpty(cand) && File.Exists(cand) &&
                NativeLibrary.TryLoad(cand, out IntPtr handle))
            {
                return handle;
            }
        }

        return NativeLibrary.TryLoad(libraryName, assembly, searchPath, out IntPtr fallback)
            ? fallback
            : IntPtr.Zero;
    }

    [DllImport(NativeLibName, CallingConvention = CallingConvention.Cdecl)]
    private static extern IntPtr prism_version();

    [DllImport(NativeLibName, CallingConvention = CallingConvention.Cdecl)]
    private static extern nuint prism_compress_bound(nuint rawLen);

    [DllImport(NativeLibName, CallingConvention = CallingConvention.Cdecl)]
    private static extern unsafe nint prism_compress(byte* src, nuint srcLen, byte* dst, nuint dstCap, int level);

    [DllImport(NativeLibName, CallingConvention = CallingConvention.Cdecl)]
    private static extern unsafe long prism_uncompressed_size(byte* src, nuint srcLen);

    [DllImport(NativeLibName, CallingConvention = CallingConvention.Cdecl)]
    private static extern unsafe nint prism_decompress(byte* src, nuint srcLen, byte* dst, nuint dstCap);

    /// <summary>Gets the native PRISM library version string (e.g. "1.1.0").</summary>
    public static string Version => Marshal.PtrToStringUTF8(prism_version()) ?? "unknown";

    /// <summary>Compresses a byte span losslessly into a <c>.prsm</c> frame.</summary>
    public static unsafe byte[] Compress(ReadOnlySpan<byte> input, PrismLevel level = PrismLevel.Balanced)
    {
        nuint bound = prism_compress_bound((nuint)input.Length);
        byte[] buffer = new byte[(int)bound];
        nint written;
        fixed (byte* srcPtr = input)
        fixed (byte* dstPtr = buffer)
        {
            written = prism_compress(srcPtr, (nuint)input.Length, dstPtr, bound, (int)level);
        }
        if (written < 0)
            throw new PrismException((int)written);

        byte[] result = new byte[(int)written];
        Buffer.BlockCopy(buffer, 0, result, 0, (int)written);
        return result;
    }

    /// <summary>Compresses a byte array losslessly into a <c>.prsm</c> frame.</summary>
    public static byte[] Compress(byte[] input, PrismLevel level = PrismLevel.Balanced)
    {
        ArgumentNullException.ThrowIfNull(input);
        return Compress(input.AsSpan(), level);
    }

    /// <summary>Compresses a UTF-8 string losslessly.</summary>
    public static byte[] CompressString(string text, PrismLevel level = PrismLevel.Balanced)
    {
        ArgumentNullException.ThrowIfNull(text);
        return Compress(Encoding.UTF8.GetBytes(text), level);
    }

    /// <summary>Reads the exact original uncompressed size from a <c>.prsm</c> frame header.</summary>
    public static unsafe long GetUncompressedSize(ReadOnlySpan<byte> compressed)
    {
        if (compressed.IsEmpty)
            throw new PrismException(-1, "Compressed buffer must not be empty");

        long size;
        fixed (byte* srcPtr = compressed)
        {
            size = prism_uncompressed_size(srcPtr, (nuint)compressed.Length);
        }
        if (size < 0)
            throw new PrismException((int)size);
        return size;
    }

    /// <summary>Decompresses a <c>.prsm</c> frame and verifies per-block CRC32 &amp; frame integrity.</summary>
    public static unsafe byte[] Decompress(ReadOnlySpan<byte> compressed)
    {
        long origSize = GetUncompressedSize(compressed);
        if (origSize == 0)
            return Array.Empty<byte>();

        byte[] output = new byte[origSize];
        nint written;
        fixed (byte* srcPtr = compressed)
        fixed (byte* dstPtr = output)
        {
            written = prism_decompress(srcPtr, (nuint)compressed.Length, dstPtr, (nuint)output.Length);
        }
        if (written < 0)
            throw new PrismException((int)written);
        return output;
    }

    /// <summary>Decompresses a <c>.prsm</c> frame directly into a UTF-8 string.</summary>
    public static string DecompressString(ReadOnlySpan<byte> compressed) =>
        Encoding.UTF8.GetString(Decompress(compressed));

    /// <summary>Compresses a file on disk into <c>.prsm</c> format. Returns compressed size.</summary>
    public static long CompressFile(string srcPath, string dstPath, PrismLevel level = PrismLevel.Balanced)
    {
        byte[] comp = Compress(File.ReadAllBytes(srcPath), level);
        File.WriteAllBytes(dstPath, comp);
        return comp.LongLength;
    }

    /// <summary>Decompresses a <c>.prsm</c> file on disk after full integrity verification. Returns restored size.</summary>
    public static long DecompressFile(string srcPath, string dstPath)
    {
        byte[] raw = Decompress(File.ReadAllBytes(srcPath));
        File.WriteAllBytes(dstPath, raw);
        return raw.LongLength;
    }
}
