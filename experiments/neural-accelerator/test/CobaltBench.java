import dan200.computercraft.api.lua.LuaFunction;
import dev.crabcraft.accelerator.NeuralAccelerator;
import org.squiddev.cobalt.*;
import org.squiddev.cobalt.compiler.LoadState;
import org.squiddev.cobalt.function.LibFunction;
import org.squiddev.cobalt.lib.Bit32Lib;
import org.squiddev.cobalt.lib.system.SystemLibraries;
import java.io.ByteArrayInputStream;
import java.lang.reflect.InvocationTargetException;
import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.nio.file.Path;
import static org.squiddev.cobalt.ValueFactory.*;

/** Standalone only. No Minecraft API is invoked in the bridge. */
public class CobaltBench {
    public static void main(String[] args) throws Exception {
        var state = new LuaState();
        var globals = SystemLibraries.standardGlobals(state);
        Bit32Lib.add(state, globals);
        var accelerator = new NeuralAccelerator();
        var functions = new LuaTable();
        for (var method : NeuralAccelerator.class.getDeclaredMethods()) {
            if (!method.isAnnotationPresent(LuaFunction.class)) continue;
            var types = method.getParameterTypes();
            functions.rawset(method.getName(), LibFunction.createV((s, values) -> {
                Object[] converted = new Object[types.length];
                for (int i = 0; i < types.length; i++) {
                    var v = values.arg(i + 1);
                    if (types[i] == ByteBuffer.class) converted[i] = v.checkLuaString().toBuffer();
                    else if (types[i] == int.class) converted[i] = v.checkInteger();
                    else if (types[i] == double.class) converted[i] = v.checkDouble();
                    else throw new LuaError("Unexpected parameter");
                }
                try {
                    var output = method.invoke(accelerator, converted);
                    return output instanceof byte[] b ? valueOf(b) : valueOf((int) output);
                } catch (InvocationTargetException e) {
                    throw new LuaError(e.getCause().getMessage());
                } catch (IllegalAccessException e) {
                    throw new LuaError(e);
                }
            }));
        }
        globals.rawset("cobaltPeripheral", functions);
        globals.rawset("cobaltMilliseconds", LibFunction.create(s -> valueOf(System.nanoTime() * 1e-6)));
        var path = Path.of("test/cobalt.lua");
        var fn = LoadState.load(state, new ByteArrayInputStream(Files.readAllBytes(path)),
            valueOf("@" + path), globals);
        try {
            LuaThread.runMain(state, fn, valueOf(args.length == 0 ? "bench" : args[0]));
        } catch (LuaError e) {
            e.fillTraceback(state);
            throw e;
        }
    }
}
