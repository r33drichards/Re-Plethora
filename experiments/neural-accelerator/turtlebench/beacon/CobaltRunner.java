import org.squiddev.cobalt.*;
import org.squiddev.cobalt.compiler.LoadState;
import org.squiddev.cobalt.lib.system.SystemLibraries;

/** Offline only. The test driver supplies Lua stubs for CC and actual sensor inputs. */
public class CobaltRunner {
    public static void main(String[] args) throws Exception {
        var state = new LuaState();
        var globals = SystemLibraries.standardGlobals(state);
        var fn = LoadState.load(state, System.in, ValueFactory.valueOf("@replay.lua"), globals);
        try {
            LuaThread.runMain(state, fn);
        } catch (LuaError e) {
            e.fillTraceback(state);
            throw e;
        }
    }
}
