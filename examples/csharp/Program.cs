using System.Text;
using MinaryHub.Prism;

Console.WriteLine($"=== PRISM C# / .NET Library Example (native v{PrismCodec.Version}) ===\n");

var sb = new StringBuilder();
sb.AppendLine("epoch_ms,device_id,temp_c,status");
for (int i = 0; i < 300; i++)
{
    sb.Append(1767182400000L + i * 250L)
      .Append(",DEV-0").Append(i % 8)
      .Append(',').Append((22.0 + (i % 8) * 0.5 + i * 0.01).ToString("F2"))
      .AppendLine(",NOMINAL");
}
byte[] raw = Encoding.UTF8.GetBytes(sb.ToString());

foreach (PrismLevel lvl in new[] { PrismLevel.Fast, PrismLevel.Balanced, PrismLevel.Ultra })
{
    byte[] comp = PrismCodec.Compress(raw, lvl);
    long origSz = PrismCodec.GetUncompressedSize(comp);
    byte[] restored = PrismCodec.Decompress(comp);

    if (origSz != raw.Length || !raw.AsSpan().SequenceEqual(restored))
        throw new Exception($"Round-trip mismatch at {lvl}");

    double ratio = (double)raw.Length / comp.Length;
    Console.WriteLine($"{lvl,-10} | {raw.Length} B -> {comp.Length} B ({ratio:F2}x) OK");
}

// Korean UTF-8 round-trip
string ko = string.Concat(Enumerable.Repeat("PRISM C# .NET 라이브러리는 NuGet 패키지 하나로 바로 압축·복원합니다.\n", 20));
byte[] koComp = PrismCodec.CompressString(ko, PrismLevel.Balanced);
if (PrismCodec.DecompressString(koComp) != ko)
    throw new Exception("Korean UTF-8 round-trip failed!");
Console.WriteLine($"\nKorean UTF-8: {Encoding.UTF8.GetByteCount(ko)} B -> {koComp.Length} B OK");

// 1-bit tamper test
byte[] tampered = PrismCodec.Compress(raw, PrismLevel.Balanced);
tampered[tampered.Length / 2] ^= 0x01;
try
{
    PrismCodec.Decompress(tampered);
    throw new Exception("Tampered stream was not rejected!");
}
catch (PrismException ex)
{
    Console.WriteLine($"Tamper test PASSED — caught PrismException (code={ex.ErrorCode}): {ex.Message}");
}
