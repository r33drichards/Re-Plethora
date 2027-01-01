package dev.crabcraft.accelerator;

import dan200.computercraft.api.lua.LuaException;
import dan200.computercraft.api.lua.LuaFunction;
import dan200.computercraft.api.peripheral.IPeripheral;
import dan200.computercraft.api.turtle.*;
import dan200.computercraft.api.upgrades.UpgradeType;
import com.google.gson.Gson;
import java.util.*;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.AABB;

/** A read-only scanner for the test rig. It cannot move a turtle or change a block. */
public final class TreeSensorUpgrade extends AbstractTurtleUpgrade {
    static final UpgradeType<TreeSensorUpgrade> TYPE = UpgradeType.simpleWithCustomItem(TreeSensorUpgrade::new);
    private TreeSensorUpgrade(ItemStack item) {
        super(TurtleUpgradeType.PERIPHERAL, "upgrade.neuralaccelerator.tree_sensor.adjective", item);
    }
    @Override public UpgradeType<TreeSensorUpgrade> getType() { return TYPE; }
    @Override public IPeripheral createPeripheral(ITurtleAccess turtle, TurtleSide side) {
        return Boolean.getBoolean("tree.mobile") ? new Mobile(turtle) : new Sensor(turtle);
    }

    /** Optional mobile numerical peripheral for the single-action experiment. */
    public static final class Mobile extends NeuralAccelerator {
        private final Sensor sensor;
        Mobile(ITurtleAccess turtle) { sensor = new Sensor(turtle); }
        @Override public String getType() { return "tree_sensor"; }
        @Override public Set<String> getAdditionalTypes() { return Set.of("neural_accelerator"); }
        @LuaFunction(mainThread = true)
        public final List<Map<String,Object>> scan() throws LuaException { return sensor.scan(); }
        @LuaFunction(mainThread = true)
        public final List<Map<String,Object>> sense() throws LuaException { return sensor.sense(); }
        @LuaFunction(mainThread = true)
        public final Object[] observe() throws LuaException { return sensor.observe(); }
    }

    public static final class Sensor implements IPeripheral {
        private static final int R = 24;
        private static final Gson JSON = new Gson();
        // BlockPos.betweenClosed traverses X fastest, then Y, then Z.
        private static final Comparator<Map<String,Object>> ORDER = Comparator
                .comparingInt((Map<String,Object> row) -> (int)row.get("z"))
                .thenComparingInt(row -> (int)row.get("y"))
                .thenComparingInt(row -> (int)row.get("x"));
        private final ITurtleAccess turtle;
        Sensor(ITurtleAccess turtle) { this.turtle = turtle; }
        @Override public String getType() { return "tree_sensor"; }
        @Override public boolean equals(IPeripheral other) { return this == other; }

        private void trace(String type, BlockPos origin, List<Map<String,Object>> rows) throws LuaException {
            if (!Boolean.getBoolean("tree.trace") || System.getProperty("fabric-api.gametest") == null) return;
            var frame = Map.of("utc_ms",System.currentTimeMillis(), "type",type,
                    "origin", List.of(origin.getX(),origin.getY(),origin.getZ()),
                    "direction",turtle.getDirection().getName(), "rows",rows);
            try {
                java.nio.file.Files.writeString(java.nio.file.Path.of("sensors.jsonl"),
                        JSON.toJson(frame)+"\n",
                        java.nio.file.StandardOpenOption.CREATE, java.nio.file.StandardOpenOption.APPEND);
            } catch (java.io.IOException e) {
                throw new LuaException("Could not write GameTest trace: "+e.getMessage());
            }
        }

        private static Map<String,Object> entry(BlockPos origin, BlockPos pos, String name) {
            Map<String,Object> row = new HashMap<>();
            row.put("name", name);
            row.put("x", pos.getX()-origin.getX());
            row.put("y", pos.getY()-origin.getY());
            row.put("z", pos.getZ()-origin.getZ());
            return row;
        }

        private static boolean background(BlockState state) {
            return state.isAir() || state.is(Blocks.GRASS_BLOCK) || state.is(Blocks.DIRT);
        }

        private List<Map<String,Object>> blocks(BlockPos origin, Map<String,Object> stats) throws LuaException {
            var level = turtle.getLevel();
            var source = level.getChunkSource();
            int minX = origin.getX()-R, maxX = origin.getX()+R;
            int minY = Math.max(origin.getY()-R, level.getMinBuildHeight());
            int maxY = Math.min(origin.getY()+R, level.getMaxBuildHeight()-1);
            int minZ = origin.getZ()-R, maxZ = origin.getZ()+R;
            int chunks = 0, sections = 0, visited = 0;
            var pos = new BlockPos.MutableBlockPos();
            List<Map<String,Object>> result = new ArrayList<>();
            // Read current loaded sections directly. Never request a chunk load or
            // retain a chunk, palette, block state or entity between observations.
            for (int cz = minZ >> 4; cz <= maxZ >> 4; cz++) {
                int z0 = Math.max(minZ, cz << 4), z1 = Math.min(maxZ, (cz << 4)+15);
                for (int cx = minX >> 4; cx <= maxX >> 4; cx++) {
                    var chunk = source.getChunkNow(cx,cz);
                    if (chunk == null) continue;
                    chunks++;
                    int x0 = Math.max(minX, cx << 4), x1 = Math.min(maxX, (cx << 4)+15);
                    for (int sy = minY >> 4; sy <= maxY >> 4; sy++) {
                        var section = chunk.getSection(level.getSectionIndexFromSectionY(sy));
                        if (section.hasOnlyAir() || !section.maybeHas(s -> !background(s))) continue;
                        sections++;
                        int y0 = Math.max(minY, sy << 4), y1 = Math.min(maxY, (sy << 4)+15);
                        visited += (x1-x0+1) * (y1-y0+1) * (z1-z0+1);
                        for (int y=y0; y<=y1; y++) {
                            for (int z=z0; z<=z1; z++) {
                                for (int x=x0; x<=x1; x++) {
                                    var state = section.getBlockState(x & 15, y & 15, z & 15);
                                    if (background(state)) continue;
                                    pos.set(x,y,z);
                                    if (pos.equals(origin) || (state.is(Blocks.BEDROCK) && pos.getY() < 66)) continue;
                                    if (result.size() >= 4096) throw new LuaException("scan volume too dense");
                                    result.add(entry(origin,pos,BuiltInRegistries.BLOCK.getKey(state.getBlock()).toString()));
                                }
                            }
                        }
                    }
                }
            }
            result.sort(ORDER);
            if (stats != null) {
                stats.put("chunks",chunks);
                stats.put("sections",sections);
                stats.put("visited",visited);
            }
            return result;
        }

        private List<Map<String,Object>> entities(BlockPos origin) throws LuaException {
            List<Map<String,Object>> result = new ArrayList<>();
            for (var e : turtle.getLevel().getEntities(null,new AABB(origin).inflate(R))) {
                if (result.size() >= 1024) throw new LuaException("too many entities");
                var row = entry(origin,e.blockPosition(),BuiltInRegistries.ENTITY_TYPE.getKey(e.getType()).toString());
                if (e instanceof ItemEntity drop) {
                    row.put("item",BuiltInRegistries.ITEM.getKey(drop.getItem().getItem()).toString());
                    row.put("count",drop.getItem().getCount());
                }
                result.add(row);
            }
            return result;
        }

        @LuaFunction(mainThread = true)
        public final List<Map<String,Object>> scan() throws LuaException {
            var origin = turtle.getPosition();
            var result = blocks(origin,null);
            trace("scan", origin, result);
            return result;
        }

        @LuaFunction(mainThread = true)
        public final List<Map<String,Object>> sense() throws LuaException {
            var origin = turtle.getPosition();
            var result = entities(origin);
            trace("sense", origin, result);
            return result;
        }

        /** Fresh blocks, entities and unfiltered floor in one server-thread turn.
         * Durations exclude the CC queue and marshalling. */
        @LuaFunction(mainThread = true)
        public final Object[] observe() throws LuaException {
            long start = System.nanoTime();
            Map<String,Object> stats = new HashMap<>();
            var origin = turtle.getPosition();
            var blocks = blocks(origin,stats);
            long scanned = System.nanoTime();
            var entities = entities(origin);
            long sensed = System.nanoTime();
            var below = turtle.getLevel().getBlockState(origin.below());
            String floor = below.isAir() ? "air" : BuiltInRegistries.BLOCK.getKey(below.getBlock()).toString();
            long read = System.nanoTime();
            trace("scan", origin, blocks);
            trace("sense", origin, entities);
            long traced = System.nanoTime();
            stats.put("blocks_ns",scanned-start);
            stats.put("entities_ns",sensed-scanned);
            stats.put("floor_ns",read-sensed);
            stats.put("trace_ns",traced-read);
            stats.put("java_total_ns",traced-start);
            return new Object[]{blocks,entities,floor,stats};
        }
    }
}
