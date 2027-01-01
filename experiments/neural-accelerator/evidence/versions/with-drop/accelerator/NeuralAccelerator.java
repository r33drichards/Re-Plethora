package dev.crabcraft.accelerator;

import dan200.computercraft.api.lua.LuaException;
import dan200.computercraft.api.lua.LuaFunction;
import dan200.computercraft.api.peripheral.IPeripheral;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/**
 * Stateless row-major numeric operations, run on the CC computer thread. No world,
 * filesystem or network access. All input and output arrays are binary Lua strings.
 * Multibyte elements are little endian. Packed integers start at the low bits.
 * Arithmetic follows the TACT authors' MIT-licensed docs/engine/tact.js.
 */
public final class NeuralAccelerator implements IPeripheral {
    @Override public String getType() { return "neural_accelerator"; }
    @Override public boolean equals(IPeripheral other) { return this == other; }

    private static final int MAX_DIM = 4096;
    private static final int MAX_ELEMENTS = 1 << 20;
    private static final int MAX_MACS = 1 << 26;

    private static void require(boolean valid, String message) throws LuaException {
        if (!valid) throw new LuaException(message);
    }

    private static void dim(int d) throws LuaException {
        require(d > 0 && d <= MAX_DIM, "dimension outside 1..4096");
    }

    private static void scale(double value) throws LuaException {
        require(Double.isFinite(value) && Math.abs(value) <= Float.MAX_VALUE, "bad scale");
    }

    private static void matrix(ByteBuffer w, int rows, int cols) throws LuaException {
        dim(rows);
        dim(cols);
        require(cols % 4 == 0 && rows * cols <= MAX_ELEMENTS, "invalid packed i2 matrix shape");
        require(w.remaining() == rows * cols / 4, "weight length mismatch");
    }

    private static ByteBuffer little(ByteBuffer b) {
        return b.slice().order(ByteOrder.LITTLE_ENDIAN);
    }

    private static float[] floats(ByteBuffer b, int width) throws LuaException {
        dim(width);
        int bytes = b.remaining();
        require(bytes > 0 && bytes <= 4 * MAX_ELEMENTS && bytes % (4 * width) == 0, "bad f32 shape");
        float[] result = new float[bytes / 4];
        little(b).asFloatBuffer().get(result);
        for (float v : result) require(Float.isFinite(v), "nonfinite f32");
        return result;
    }

    private static byte[] binary(float[] values) throws LuaException {
        for (float v : values) require(Float.isFinite(v), "f32 overflow");
        ByteBuffer b = ByteBuffer.allocate(4 * values.length).order(ByteOrder.LITTLE_ENDIAN);
        b.asFloatBuffer().put(values);
        return b.array();
    }

    // One i2 row against one signed byte vector. Arithmetic shifts sign-extend each field.
    private static int dot(ByteBuffer w, int offset, byte[] x) {
        int acc = 0;
        for (int j = 0; j < x.length; j += 4) {
            int v = w.get(offset++);
            acc += (v << 30 >> 30) * x[j] + (v << 28 >> 30) * x[j + 1]
                 + (v << 26 >> 30) * x[j + 2] + (v >> 6) * x[j + 3];
        }
        return acc;
    }

    /** [rows, cols] i2 times [cols] i8 -> [rows] i32. */
    @LuaFunction
    public final byte[] project(ByteBuffer w, ByteBuffer x, int rows, int cols) throws LuaException {
        matrix(w, rows, cols);
        require(x.remaining() == cols, "vector length mismatch");
        byte[] input = new byte[cols];
        x.duplicate().get(input);
        ByteBuffer y = ByteBuffer.allocate(4 * rows).order(ByteOrder.LITTLE_ENDIAN);
        for (int r = 0; r < rows; r++) y.putInt(dot(w, w.position() + r * (cols / 4), input));
        return y.array();
    }

    /** Quantize each f32 input row to i8, project to i32, and apply both scales. */
    @LuaFunction
    public final byte[] linear(ByteBuffer w, ByteBuffer x, int rows, int cols, double weightScale) throws LuaException {
        matrix(w, rows, cols);
        scale(weightScale);
        float[] f = floats(x, cols);
        int count = f.length / cols;
        require((long) f.length * rows <= MAX_MACS && count * (long) rows <= MAX_ELEMENTS, "linear too large");
        float[] y = new float[count * rows];
        byte[] q = new byte[cols];
        for (int t = 0; t < count; t++) {
            int start = t * cols;
            double max = 1e-5;
            for (int j = 0; j < cols; j++) max = Math.max(max, Math.abs(f[start + j]));
            float s = (float) (127.0 / max);
            for (int j = 0; j < cols; j++) {
                int v = (int) Math.rint(f[start + j] * s);
                q[j] = (byte) Math.clamp(v, -128, 127);
            }
            double factor = weightScale * (1.0f / s);
            for (int r = 0; r < rows; r++) {
                y[t * rows + r] = (float) (factor * dot(w, w.position() + r * (cols / 4), q));
            }
        }
        return binary(y);
    }

    /** Row-wise RMS normalization using one f32 gain per column. */
    @LuaFunction
    public final byte[] norm(ByteBuffer x, ByteBuffer gains) throws LuaException {
        require(gains.remaining() <= MAX_DIM * 4, "too many gains");
        float[] g = floats(gains, 1);
        int d = g.length;
        float[] y = floats(x, d);
        for (int row = 0; row < y.length; row += d) {
            double sum = 0;
            for (int j = row; j < row + d; j++) sum += (double) y[j] * y[j];
            double r = 1.0 / Math.sqrt(sum / d + 1e-6);
            for (int j = 0; j < d; j++) y[row + j] = (float) ((double) g[j] * y[row + j] * r);
        }
        return binary(y);
    }

    private static void heads(int d, int headWidth) throws LuaException {
        dim(d);
        dim(headWidth);
        require(d % headWidth == 0, "head width must divide row width");
    }

    /** Rotary position encoding, interleaved channel pairs. */
    @LuaFunction
    public final byte[] rotate(ByteBuffer x, int d, int headWidth, int first) throws LuaException {
        heads(d, headWidth);
        require(headWidth % 2 == 0 && first >= 0 && first <= MAX_ELEMENTS, "bad rotary arguments");
        float[] y = floats(x, d);
        for (int j = 0; j < headWidth; j += 2) {
            double freq = Math.exp(-Math.log(10000) * j / headWidth);
            for (int row = 0; row < y.length; row += d) {
                double angle = (first + row / d) * freq, c = Math.cos(angle), s = Math.sin(angle);
                for (int i = row + j; i < row + d; i += headWidth) {
                    double a = y[i], b = y[i + 1];
                    y[i] = (float) (a * c - b * s);
                    y[i + 1] = (float) (a * s + b * c);
                }
            }
        }
        return binary(y);
    }

    /** Scaled dot-product attention over all supplied key/value rows. */
    @LuaFunction
    public final byte[] attend(ByteBuffer queries, ByteBuffer keys, ByteBuffer values, int d, int headWidth) throws LuaException {
        heads(d, headWidth);
        require(keys.remaining() == values.remaining(), "key and value shapes differ");
        float[] q = floats(queries, d), k = floats(keys, d), v = floats(values, d);
        int n = k.length / d;
        require(n <= MAX_DIM && 2L * q.length * n <= MAX_MACS, "attention too large");
        float[] y = new float[q.length];
        double[] p = new double[n];
        double factor = 1.0 / Math.sqrt(headWidth);
        for (int row = 0; row < q.length; row += d) {
            for (int h = 0; h < d; h += headWidth) {
                double top = Double.NEGATIVE_INFINITY;
                for (int s = 0; s < n; s++) {
                    double sum = 0;
                    for (int j = 0; j < headWidth; j++) sum += (double) q[row + h + j] * k[s * d + h + j];
                    p[s] = sum * factor;
                    top = Math.max(top, p[s]);
                }
                double sum = 0;
                for (int s = 0; s < n; s++) sum += (p[s] = Math.exp(p[s] - top));
                for (int s = 0; s < n; s++) {
                    double a = p[s] / sum;
                    for (int j = 0; j < headWidth; j++) y[row + h + j] += a * v[s * d + h + j];
                }
            }
        }
        return binary(y);
    }

    @LuaFunction
    public final byte[] add(ByteBuffer x, ByteBuffer y) throws LuaException {
        require(x.remaining() == y.remaining(), "shapes differ");
        float[] a = floats(x, 1), b = floats(y, 1);
        for (int i = 0; i < a.length; i++) a[i] += b[i];
        return binary(a);
    }

    @LuaFunction
    public final byte[] relu(ByteBuffer x) throws LuaException {
        float[] a = floats(x, 1);
        for (int i = 0; i < a.length; i++) if (a[i] < 0) a[i] = 0;
        return binary(a);
    }

    // Each element is a signed 4-bit integer. Scale once, preserving f32 rounding.
    private static float[] lookup(ByteBuffer table, int d, double factor) throws LuaException {
        dim(d);
        scale(factor);
        require(d % 2 == 0 && table.remaining() > 0 && table.remaining() <= MAX_ELEMENTS
            && table.remaining() % (d / 2) == 0, "bad i4 table");
        float[] lut = new float[16];
        for (int i = 0; i < 16; i++) {
            lut[i] = (float) ((i < 8 ? i : i - 16) * factor);
            require(Float.isFinite(lut[i]), "embedding overflow");
        }
        return lut;
    }

    /** Gather zero-based u16 indices from a packed i4 table and return f32 rows. */
    @LuaFunction
    public final byte[] embedding(ByteBuffer table, ByteBuffer ids, int d, double factor) throws LuaException {
        float[] lut = lookup(table, d, factor);
        int n = ids.remaining() / 2;
        require(n > 0 && ids.remaining() % 2 == 0 && (long) n * d <= MAX_ELEMENTS, "bad index array");
        float[] y = new float[n * d];
        ByteBuffer index = little(ids);
        for (int i = 0; i < n; i++) {
            int row = index.getChar();
            require(row < table.remaining() / (d / 2), "index out of range");
            int offset = table.position() + row * (d / 2);
            for (int j = 0; j < d; j += 2) {
                int b = table.get(offset++) & 255;
                y[i * d + j] = lut[b & 15];
                y[i * d + j + 1] = lut[b >>> 4];
            }
        }
        return binary(y);
    }

    /** Return the zero-based index with highest dot product against one f32 row. */
    @LuaFunction
    public final int argmax(ByteBuffer table, ByteBuffer x, int d, double factor) throws LuaException {
        float[] lut = lookup(table, d, factor);
        require(x.remaining() == d * 4, "expected one row");
        float[] a = floats(x, d);
        double best = Double.NEGATIVE_INFINITY;
        int id = 0;
        for (int row = 0, offset = table.position(); offset < table.limit(); row++) {
            double sum = 0;
            for (int j = 0; j < d; j += 2) {
                int b = table.get(offset++) & 255;
                sum += (double) a[j] * lut[b & 15];
                sum += (double) a[j + 1] * lut[b >>> 4];
            }
            if (sum > best) { best = sum; id = row; }
        }
        return id;
    }
}
