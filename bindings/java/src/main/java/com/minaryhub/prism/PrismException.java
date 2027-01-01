package com.minaryhub.prism;

/**
 * Thrown when PRISM encounters an invalid argument, corrupt frame,
 * or CRC32 / 64-bit integrity checksum mismatch.
 */
public class PrismException extends RuntimeException {
    private static final long serialVersionUID = 1L;

    public PrismException(String message) {
        super(message);
    }

    public PrismException(String message, Throwable cause) {
        super(message, cause);
    }
}
