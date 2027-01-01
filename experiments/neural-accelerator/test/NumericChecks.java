import dan200.computercraft.api.lua.LuaException;
import dev.crabcraft.accelerator.NeuralAccelerator;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;

/** Boundary tests against the same class exported to ComputerCraft. */
public final class NumericChecks {
    private static final NeuralAccelerator a = new NeuralAccelerator();
    private static int rejected;
    @FunctionalInterface private interface Call { void run() throws LuaException; }

    private static void reject(String name, Call call) {
        try {
            call.run();
            throw new AssertionError("accepted invalid " + name);
        } catch (LuaException expected) {
            rejected++;
        }
    }

    private static ByteBuffer f32(float... values) {
        var b = ByteBuffer.allocate(values.length * 4).order(ByteOrder.LITTLE_ENDIAN);
        b.asFloatBuffer().put(values);
        return b;
    }

    private static void exact(String name, byte[] got, float... values) {
        if (!Arrays.equals(got, f32(values).array())) throw new AssertionError(name);
    }

    public static void main(String[] args) throws LuaException {
        // Two's complement [0,1,-2,-1] in a read-only slice with a nonzero start.
        var w = ByteBuffer.wrap(new byte[]{0, (byte) 0xe4, 1}, 1, 1).asReadOnlyBuffer();
        var x = ByteBuffer.wrap(new byte[]{1,-128,-1,127,-128,1}, 1, 4).asReadOnlyBuffer();
        byte[] raw = a.project(w,x,1,4);
        if (!Arrays.equals(raw,new byte[]{-127,-1,-1,-1}) || x.position()!=1 || w.position()!=1) {
            throw new AssertionError("project i2 signed bytes and buffer boundaries");
        }
        // Exact halving checks ties-to-even activation quantization.
        exact("linear",a.linear(w,f32(127,0.5f,1.5f,-2.5f),1,4,0.5f),-1);
        exact("norm",a.norm(f32(0,0),f32(1,1)),0,0);
        exact("rotate",a.rotate(f32(1,-1),2,2,0),1,-1);
        exact("attend",a.attend(f32(0,0),f32(1,1,1,1),f32(2,4,4,8),2,2),3,6);
        exact("add",a.add(f32(-1),f32(1)),0);
        exact("relu",a.relu(f32(-1,1)),0,1);
        var table = ByteBuffer.wrap(new byte[]{0,(byte)0x78,0x12,0},1,2).asReadOnlyBuffer();
        var ids = ByteBuffer.wrap(new byte[]{1,0,0,0});
        exact("embedding",a.embedding(table,ids,2,.5),1,.5f,-4,3.5f);
        if (a.argmax(table,f32(1,0),2,.5)!=1 || a.argmax(table,f32(0,0),2,.5)!=0) {
            throw new AssertionError("argmax or tie order");
        }

        var nan = f32(Float.NaN);
        var inf = f32(Float.POSITIVE_INFINITY);
        var huge = f32(Float.MAX_VALUE);
        reject("column count",()->a.project(w,x,1,Integer.MAX_VALUE));
        reject("unaligned weights",()->a.project(w,x,1,3));
        reject("negative rows",()->a.project(w,x,-1,4));
        reject("linear scale",()->a.linear(w,f32(1,2,3,4),1,4,Double.NaN));
        reject("linear MAC budget",()->a.linear(ByteBuffer.allocate(262144),ByteBuffer.allocate(65*4096),1024,1024,1));
        reject("linear infinity",()->a.linear(w,f32(1,2,3,Float.NEGATIVE_INFINITY),1,4,1));
        reject("norm gain",()->a.norm(f32(1),nan));
        reject("norm rows",()->a.norm(f32(1),f32(1,1)));
        reject("rotary head",()->a.rotate(f32(1),1,1,0));
        reject("rotary position",()->a.rotate(f32(1,2),2,2,-1));
        reject("attention shape",()->a.attend(f32(1),f32(2),f32(1,1),1,1));
        reject("attention MAC budget",()->a.attend(ByteBuffer.allocate(257*512*4),ByteBuffer.allocate(256*512*4),
            ByteBuffer.allocate(256*512*4),512,64));
        reject("sum overflow",()->a.add(huge,huge));
        reject("relu NaN",()->a.relu(nan));
        reject("relu infinity",()->a.relu(inf));
        reject("relu empty",()->a.relu(ByteBuffer.allocate(0)));
        reject("relu partial f32",()->a.relu(ByteBuffer.allocate(3)));
        reject("relu element limit",()->a.relu(ByteBuffer.allocate(4194308)));
        reject("embedding index",()->a.embedding(table,ByteBuffer.wrap(new byte[]{2,0}),2,1));
        reject("embedding clipping",()->a.embedding(table,ids,2,Float.MAX_VALUE));
        reject("argmax short row",()->a.argmax(table,f32(0),2,1));
        reject("argmax scale",()->a.argmax(table,f32(0,0),2,Double.POSITIVE_INFINITY));
        System.out.println("PASS all 9 operations, " + rejected + " malformed/oversized inputs rejected");
    }
}
