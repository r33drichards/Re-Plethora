package dev.crabcraft.onboard;

import com.google.gson.*;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.locks.LockSupport;
import java.util.regex.*;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.gametest.framework.*;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.Container;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.phys.AABB;

/** Disposable fixture. No world edits after the turtle boots. */
public final class Onboard {
    private static final Gson JSON = new GsonBuilder().disableHtmlEscaping().create();
    private static final BlockPos ORIGIN = new BlockPos(0,66,0);
    private static final AABB BOX = new AABB(ORIGIN).inflate(16);
    private static final Pattern VANILLA = Pattern.compile("(?:minecraft:)?[a-z0-9_]+(?:\\[[a-z0-9_,=]+\\])?");
    private ServerLevel level;
    private GameTestHelper helper;
    private Path root;
    private long previous, start;
    private final int session=42;
    private JsonObject episode;
    private boolean active;
    private String last="";
    private int ticks;

    @GameTest(template="fabric-gametest-api-v1:empty", timeoutTicks=72000)
    public void trial(GameTestHelper h) throws IOException {
        if (System.getProperty("fabric-api.gametest")==null ||
                !Files.isRegularFile(Path.of("throwaway-world"))) h.fail("Disposable server only");
        helper=h;
        level=h.getLevel();
        root=level.getServer().getWorldPath(LevelResource.ROOT).resolve("computercraft/computer/42");
        episode=JsonParser.parseString(Files.readString(Path.of("fixture.json"))).getAsJsonObject();
        for (int z=-1;z<=0;z++) for (int x=-1;x<=0;x++) level.setChunkForced(x,z,true);
        cmd("gamerule doMobSpawning false");
        cmd("gamerule doTileDrops true");
        cmd("gamerule randomTickSpeed 0");
        cmd("gamerule doDaylightCycle false");
        cmd("time set noon");
        cmd("fill -15 64 -15 15 64 15 minecraft:bedrock");
        cmd("fill -15 65 -15 15 65 15 minecraft:grass_block");
        h.startSequence().thenExecuteFor(71999,this::tick);
    }
    private void cmd(String command) {
        var server=level.getServer();
        server.getCommands().performPrefixedCommand(server.createCommandSourceStack().withLevel(level),command);
    }
    private static void check(boolean ok, String error) {
        if (!ok) throw new IllegalArgumentException(error);
    }
    private static String vanilla(JsonElement name) {
        String v=name.getAsString();
        check(VANILLA.matcher(v).matches(),"Only simple vanilla blocks/items");
        return v.startsWith("minecraft:") ? v : "minecraft:"+v;
    }
    private static JsonArray rows(JsonObject input, String key) {
        return input.has(key)? input.getAsJsonArray(key) : new JsonArray();
    }
    private static int coord(JsonArray row, int index) {
        int x=row.get(index).getAsInt();
        check(index==1 ? x>=-1 && x<=6 : Math.abs(x)<=14,"Fixture out of bounds");
        return x;
    }
    private void reset() throws IOException {
        String facing=episode.has("facing")?episode.get("facing").getAsString():"south";
        check(List.of("south","west","north","east").contains(facing),"Unknown heading");
        int fuel=episode.has("fuel")?episode.get("fuel").getAsInt():4000;
        check(fuel>=0 && fuel<=100000,"Bad fuel");
        for (var entry:rows(episode,"blocks")) {
            var b=entry.getAsJsonArray();
            int x=coord(b,0),y=coord(b,1),z=coord(b,2);
            String name=vanilla(b.get(3));
            check(x!=0 || y!=0 || z!=0,"Block at turtle spawn");
            cmd("setblock "+x+" "+(66+y)+" "+z+" "+name);
            var actual=level.getBlockState(ORIGIN.offset(x,y,z));
            check(BuiltInRegistries.BLOCK.getKey(actual.getBlock()).toString().equals(name.split("\\[")[0]),
                "Fixture placement failed for "+name);
        }
        if (episode.has("fuelChest") && !episode.get("fuelChest").isJsonNull()) {
            var fc=episode.getAsJsonArray("fuelChest");
            int x=coord(fc,0), y=coord(fc,1), z=coord(fc,2), count=fc.get(4).getAsInt();
            String item=vanilla(fc.get(3));
            check(y==-1 && count>0 && count<=64 && level.getBlockState(ORIGIN.offset(x,y,z)).is(Blocks.CHEST),
                "fuelChest requires a chest at y=-1 and one stack of fuel");
            cmd("item replace block "+x+" "+(66+y)+" "+z+" container.0 with "+item+" "+count);
            var chest=(Container) level.getBlockEntity(ORIGIN.offset(x,y,z));
            check(chest.getItem(0).getCount()==count,"Could not supply chest");
        }
        Files.createDirectories(root);
        Files.copy(Path.of("startup.lua"),root.resolve("startup.lua"));
        cmd("setblock -1 66 0 computercraft:disk_drive[facing=west]{Item:{id:\"computercraft:disk\",count:1,components:{\"computercraft:disk_id\":42,\"computercraft:storage_capacity\":7000000L}}}");
        cmd("setblock 0 66 0 computercraft:turtle_advanced[facing="+facing+"]{ComputerId:"+session+
            ",On:1b,Fuel:"+fuel+",LeftUpgrade:{id:\"minecraft:diamond_pickaxe\"},RightUpgrade:{id:\"neuralaccelerator:tree_sensor\"}}");
    }
    private static List<Object> inventory(Container c) {
        var result=new ArrayList<Object>();
        for(int i=0;i<c.getContainerSize();i++) {
            var item=c.getItem(i);
            if (!item.isEmpty()) result.add(Map.of("slot",i+1,"name",BuiltInRegistries.ITEM.getKey(item.getItem()).toString(),"count",item.getCount()));
        }
        return result;
    }
    private Map<String,Object> snapshot() {
        var data=new LinkedHashMap<String,Object>();
        var blocks=new ArrayList<Object>();
        var entities=new ArrayList<Object>();
        for (var p:BlockPos.betweenClosed(-15,65,-15,15,77,15)) {
            var state=level.getBlockState(p);
            if (p.getY()==65 ? state.is(Blocks.GRASS_BLOCK) : state.isAir()) continue;
            var block=level.getBlockEntity(p);
            var name=BuiltInRegistries.BLOCK.getKey(state.getBlock()).toString();
            if (name.equals("computercraft:turtle_advanced")) {
                var nbt=block.saveWithoutMetadata(level.registryAccess());
                data.put("pos",List.of(p.getX(),p.getY()-66,p.getZ()));
                data.put("facing",state.getValue(net.minecraft.world.level.block.state.properties.BlockStateProperties.HORIZONTAL_FACING).getName());
                data.put("fuel",nbt.getInt("Fuel"));
                data.put("slot",nbt.getInt("Slot")+1);
                data.put("inventory",inventory((Container)block));
                data.put("nbt",nbt.toString());
                continue;
            }
            var row=new LinkedHashMap<String,Object>();
            row.put("x",p.getX()); row.put("y",p.getY()-66); row.put("z",p.getZ());
            row.put("name",name); row.put("state",state.toString());
            if(block instanceof Container c) row.put("inventory",inventory(c));
            blocks.add(row);
        }
        for (var e:level.getEntities(null,BOX)) {
            var row=new LinkedHashMap<String,Object>();
            row.put("name",BuiltInRegistries.ENTITY_TYPE.getKey(e.getType()).toString());
            row.put("x",e.getX()); row.put("y",e.getY()-66); row.put("z",e.getZ());
            if (e instanceof ItemEntity drop) {
                row.put("item",BuiltInRegistries.ITEM.getKey(drop.getItem().getItem()).toString());
                row.put("count",drop.getItem().getCount());
            }
            entities.add(row);
        }
        data.put("blocks",blocks);
        data.put("entities",entities);
        data.put("utc_ms",System.currentTimeMillis());
        check(data.containsKey("pos"),"No turtle in fixture");
        return data;
    }
    private void tick() {
        while (System.nanoTime()-previous < 50_000_000L)
            LockSupport.parkNanos(50_000_000L-(System.nanoTime()-previous));
        previous=System.nanoTime();
        try {
            if(!active) {
                if(!Files.isRegularFile(Path.of("startup.lua"))) return;
                reset();
                start=System.currentTimeMillis();
                Files.writeString(Path.of("before.json"), JSON.toJson(snapshot()));
                System.out.println("ONBOARD BOOT");
                active=true;
                return;
            }
            ticks++;
            StringBuilder state=new StringBuilder();
            for(int x=-1;x<=0;x++) for(int z=-1;z<=0;z++) {
                for(var e:level.getChunk(x,z).getBlockEntities().entrySet()){
                    if (!e.getValue().getClass().getName().contains("TurtleBlockEntity")) continue;
                    var nbt=e.getValue().saveWithoutMetadata(level.registryAccess());
                    state.append(e.getKey().toShortString()).append(" ").append(e.getValue().getBlockState())
                        .append(" ").append(nbt);
                }
            }
            String s=state.toString();
            if(!s.equals(last)) {
                Files.writeString(Path.of("state.tsv"),ticks+"\t"+System.currentTimeMillis()+"\t"+s+"\n",StandardOpenOption.CREATE,StandardOpenOption.APPEND);
                last=s;
            }
            if(Files.exists(root.resolve("done")) || Files.exists(root.resolve("failed")) ||
                System.currentTimeMillis()-start>720000L) {
                var after=snapshot();
                Files.writeString(Path.of("after.json"),JSON.toJson(after));
                int count=0;
                for(int x=-2;x<=2;x++) if(level.getBlockState(ORIGIN.offset(x,0,-4)).is(Blocks.GOLD_BLOCK)) count++;
                var front=level.getBlockState(ORIGIN.north());
                var up=level.getBlockState(ORIGIN.above());
                // The request class is visible only to this end-state checker.
                // The turtle receives only the instruction, scan and current state.
                boolean history=Files.readString(Path.of("case.txt")).startsWith("missing");
                boolean valid=Files.exists(root.resolve("done")) && after.get("pos").equals(List.of(0,0,0))
                    && (int)after.get("fuel")==30 && (int)after.get("slot")==1 && after.get("facing").equals("north")
                    && ((List<?>)after.get("entities")).isEmpty();
                if(history) {
                    valid &= front.is(Blocks.IRON_ORE) && up.is(Blocks.IRON_ORE)
                        && after.get("inventory").equals(List.of());
                } else {
                    valid &= after.get("inventory").equals(List.of(Map.of("slot",1,"name","minecraft:raw_iron","count",1)))
                        && (2*count>5 ? front.isAir() && up.is(Blocks.IRON_ORE) : up.isAir() && front.is(Blocks.IRON_ORE));
                }
                System.out.println("ONBOARD VERIFIED="+valid+" elapsed_ms="+(System.currentTimeMillis()-start)+" "+after);
                if(valid) helper.succeed(); else helper.fail("Onboard episode failed");
            }
        } catch(Exception e) {
            e.printStackTrace();
            helper.fail(e.toString());
        }
    }
}
