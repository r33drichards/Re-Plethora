package dev.crabcraft.accelerator;

import dan200.computercraft.api.lua.LuaException;
import dan200.computercraft.api.lua.LuaFunction;
import dan200.computercraft.api.peripheral.IPeripheral;
import dan200.computercraft.api.turtle.*;
import dan200.computercraft.api.upgrades.UpgradeType;
import java.util.*;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Blocks;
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
    }

    public static final class Sensor implements IPeripheral {
        private static final int R = 24;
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
                        new com.google.gson.Gson().toJson(frame)+"\n",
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

        @LuaFunction(mainThread = true)
        public final List<Map<String,Object>> scan() throws LuaException {
            var level = turtle.getLevel();
            var origin = turtle.getPosition();
            List<Map<String,Object>> result = new ArrayList<>();
            for (var pos : BlockPos.betweenClosed(origin.offset(-R,-R,-R),origin.offset(R,R,R))) {
                if (pos.equals(origin) || level.isOutsideBuildHeight(pos) || !level.hasChunkAt(pos)) continue;
                var state = level.getBlockState(pos);
                if (state.isAir() || state.is(Blocks.GRASS_BLOCK) || state.is(Blocks.DIRT) || (state.is(Blocks.BEDROCK) && pos.getY() < 66)) continue;
                if (result.size() >= 4096) throw new LuaException("scan volume too dense");
                result.add(entry(origin,pos,BuiltInRegistries.BLOCK.getKey(state.getBlock()).toString()));
            }
            trace("scan", origin, result);
            return result;
        }

        @LuaFunction(mainThread = true)
        public final List<Map<String,Object>> sense() throws LuaException {
            var origin = turtle.getPosition();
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
            trace("sense", origin, result);
            return result;
        }
    }
}
