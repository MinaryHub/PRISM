namespace MinaryHub.Prism;

/// <summary>
/// Exception thrown when PRISM encounters invalid input, corrupt streams, or checksum mismatches.
/// </summary>
public sealed class PrismException : Exception
{
    /// <summary>Native PRISM_ERR_* error code (&lt; 0).</summary>
    public int ErrorCode { get; }

    /// <summary>Creates a new <see cref="PrismException"/>.</summary>
    public PrismException(int errorCode, string? message = null)
        : base(message ?? FormatError(errorCode))
    {
        ErrorCode = errorCode;
    }

    private static string FormatError(int code) => code switch
    {
        -1 => "PRISM error (-1): invalid argument",
        -2 => "PRISM error (-2): destination buffer too small",
        -3 => "PRISM error (-3): corrupt or unsupported PRISM stream",
        -4 => "PRISM error (-4): integrity checksum mismatch (data corrupted or tampered)",
        -99 => "PRISM error (-99): internal codec error",
        _ => $"PRISM error ({code})"
    };
}
