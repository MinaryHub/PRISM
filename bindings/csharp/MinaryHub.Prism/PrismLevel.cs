namespace MinaryHub.Prism;

/// <summary>
/// Compression speed/ratio presets for <see cref="PrismCodec"/>.
/// </summary>
public enum PrismLevel
{
    /// <summary>Fast LZ-rANS + ASTD preset (-1).</summary>
    Fast = 1,

    /// <summary>Recommended balanced CM-ARC Lite + ASTD preset (-3).</summary>
    Balanced = 3,

    /// <summary>Maximum compression CM-ARC Ultra + ASTD preset (-9).</summary>
    Ultra = 9
}
