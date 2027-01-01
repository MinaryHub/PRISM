import com.minaryhub.prism.Prism;
import com.minaryhub.prism.PrismException;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;

/**
 * PRISM Java Library Example (v1.1.0)
 *
 * Compile & run using ONLY the single universal JAR (no -Djava.library.path needed!):
 *   javac -cp dist/prism-codec-1.1.0.jar examples/JavaExample.java -d /tmp
 *   java  -cp /tmp:dist/prism-codec-1.1.0.jar JavaExample
 */
public class JavaExample {
    public static void main(String[] args) {
        System.out.println("=== PRISM Java Library Example (native v" + Prism.version() + ") ===\n");

        StringBuilder sb = new StringBuilder();
        sb.append("epoch_ms,device_id,temp_c,status\n");
        for (int i = 0; i < 300; i++) {
            sb.append(1767182400000L + i * 250L)
              .append(",DEV-0").append(i % 8)
              .append(',').append(String.format("%.2f", 22.0 + (i % 8) * 0.5 + i * 0.01))
              .append(",NOMINAL\n");
        }
        byte[] raw = sb.toString().getBytes(StandardCharsets.UTF_8);

        int[] levels = {Prism.LEVEL_FAST, Prism.LEVEL_BALANCED, Prism.LEVEL_ULTRA};
        for (int lvl : levels) {
            byte[] comp = Prism.compress(raw, lvl);
            long origSz = Prism.uncompressedSize(comp);
            byte[] restored = Prism.decompress(comp);

            if (origSz != raw.length || !Arrays.equals(raw, restored)) {
                throw new AssertionError("Bit-exact round-trip mismatch at level " + lvl);
            }
            double ratio = (double) raw.length / comp.length;
            System.out.printf("Level -%d | %d B -> %d B (%.2fx) OK%n", lvl, raw.length, comp.length, ratio);
        }

        // Korean UTF-8 string test
        StringBuilder ko = new StringBuilder();
        for (int i = 0; i < 20; i++) {
            ko.append("PRISM Java 라이브러리는 단일 JAR만으로 Windows/macOS/Linux에서 바로 동작합니다.\n");
        }
        String koStr = ko.toString();
        byte[] koComp = Prism.compressString(koStr, Prism.LEVEL_BALANCED);
        if (!koStr.equals(Prism.decompressString(koComp))) {
            throw new AssertionError("Korean UTF-8 round-trip failed!");
        }
        System.out.printf("%nKorean UTF-8: %d B -> %d B OK%n",
                koStr.getBytes(StandardCharsets.UTF_8).length, koComp.length);

        // 1-bit tamper detection test
        byte[] tampered = Prism.compress(raw, Prism.LEVEL_BALANCED);
        tampered[tampered.length / 2] ^= 0x01;
        try {
            Prism.decompress(tampered);
            throw new AssertionError("Tampered stream was not rejected!");
        } catch (PrismException expected) {
            System.out.println("Tamper test PASSED — caught PrismException: " + expected.getMessage());
        }
    }
}
