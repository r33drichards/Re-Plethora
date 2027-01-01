package dev.crabcraft.bench;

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
import net.minecraft.world.level.block.entity.BeaconBlockEntity;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.phys.AABB;

/** Only runs in a disposable Fabric GameTest process. Fixtures are configured
 * before boot. Every action after boot goes through the real CC turtle API. */
public final class LiveBench {
    private static final Gson JSON = new GsonBuilder().disableHtmlEscaping().create();
    private static final Path REQ=Path.of("request.json"), READY=Path.of("ready");
    private static final boolean AUDIT=Boolean.getBoolean("bench.ledger");
    // GameTestServer skips normal server pacing. Keep a 50 ms tick for timings.
    // Smaller tick floors are explicitly for additional coverage runs only.
    private static final int TICK_MS=Integer.getInteger("bench.tick_ms",50);
    private static final Path LEDGER=Path.of("ledger");
    private static final BlockPos ORIGIN = new BlockPos(0,66,0);
    private static final AABB BOX = new AABB(ORIGIN).inflate(16);
    private static final Pattern VANILLA = Pattern.compile("(?:minecraft:)?[a-z0-9_]+(?:\\[[a-z0-9_,=]+\\])?");
    private ServerLevel level;
    private GameTestHelper helper;
    private Path computers, root;
    private long previous, start;
    private int session=100, settling, observing;
    private JsonObject episode;
    private Map<String,Object> before;

    @GameTest(template="fabric-gametest-api-v1:empty", timeoutTicks=720000)
    public void episodes(GameTestHelper h) throws IOException {
        if (System.getProperty("fabric-api.gametest")==null ||
                !Files.isRegularFile(Path.of("throwaway-world"))) h.fail("Disposable server only");
        helper=h;
        level=h.getLevel();
        check(TICK_MS>=5 && TICK_MS<=50,"Tick interval out of bounds");
        computers=level.getServer().getWorldPath(LevelResource.ROOT).resolve("computercraft/computer");
        for (int z=-1;z<=0;z++) for (int x=-1;x<=0;x++) level.setChunkForced(x,z,true);
        cmd("gamerule doMobSpawning false");
        cmd("gamerule doTileDrops true");
        cmd("gamerule randomTickSpeed 0");
        cmd("gamerule doDaylightCycle false");
        cmd("time set noon");
        if (TICK_MS!=50) cmd("tick rate "+(1000/TICK_MS));
        cmd("fill -15 64 -15 15 64 15 minecraft:bedrock");
        cmd("fill -15 65 -15 15 65 15 minecraft:grass_block");
        if (AUDIT) Files.createDirectories(LEDGER);
        Files.writeString(READY, "MC 1.21.1 CC:Tweaked 1.123.0\n");
        h.startSequence().thenExecuteFor(719999, this::tick);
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
        check(index==1 ? x>=-1 && x<=6 : Math.abs(x)<=15,"Fixture out of bounds");
        return x;
    }
    private void clearPlot() {
        for (var p:BlockPos.betweenClosed(-15,65,-15,15,77,15)) {
            var b=p.getY()==65 ? Blocks.GRASS_BLOCK : Blocks.AIR;
            if (!level.getBlockState(p).is(b)) level.setBlock(p,b.defaultBlockState(),2);
        }
        for (var e:level.getEntitiesOfClass(ItemEntity.class,BOX)) e.discard();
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
        for (var entry:rows(episode,"drops")) {
            var d=entry.getAsJsonArray();
            int count=d.get(4).getAsInt();
            check(count>0 && count<=64,"Bad drop count");
            cmd("summon minecraft:item "+(coord(d,0)+0.5)+" "+(66+coord(d,1))+" "+(coord(d,2)+0.5)
                +" {Item:{id:\""+vanilla(d.get(3))+"\",count:"+count+"},PickupDelay:0s}");
        }
        do { root=computers.resolve(Integer.toString(++session)); } while(Files.exists(root));
        Files.createDirectories(root);
        Files.copy(Path.of("startup.lua"),root.resolve("startup.lua"));
        cmd("setblock 0 66 0 computercraft:turtle_advanced[facing="+facing+"]{ComputerId:"+session+
            ",On:1b,Fuel:"+fuel+",LeftUpgrade:{id:\"minecraft:diamond_pickaxe\"},RightUpgrade:{id:\"neuralaccelerator:tree_sensor\"}}");
        for (var entry:rows(episode,"items")) {
            var row=entry.getAsJsonArray();
            int slot=row.get(0).getAsInt(), count=row.get(2).getAsInt();
            check(slot>=1 && slot<=16 && count>=1 && count<=64,"Bad stack or slot");
            cmd("item replace block 0 66 0 container."+(slot-1)+" with "+vanilla(row.get(1))+" "+count);
        }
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
            if(block instanceof BeaconBlockEntity beacon) {
                row.put("beacon_levels",beacon.saveWithoutMetadata(level.registryAccess()).getInt("Levels"));
                row.put("beam_segments",beacon.getBeamSections().size());
                row.put("sky_visible",level.canSeeSky(p.above()));
            }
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
    private static void write(Path file,String text) throws IOException {
        Path temp=file.resolveSibling(file.getFileName()+".tmp");
        Files.writeString(temp,text);
        Files.move(temp,file,StandardCopyOption.ATOMIC_MOVE);
    }
    private void reply(JsonObject response) throws IOException {
        response.add("id",episode.get("id"));
        response.add("nonce",episode.get("nonce"));
        response.addProperty("session",session);
        response.addProperty("elapsed_ms",System.currentTimeMillis()-start);
        if (AUDIT && !episode.get("kind").getAsString().equals("stop")) {
            String record=JSON.toJson(Map.of("request",episode,"response",response));
            Files.writeString(LEDGER.resolve(session+".jsonl"),record+"\n",
                StandardOpenOption.CREATE,StandardOpenOption.APPEND);
        }
        write(Path.of("response.json"),JSON.toJson(response));
        episode=null;
    }
    private void tick() {
        while (System.nanoTime()-previous<TICK_MS*1_000_000L)
            LockSupport.parkNanos(TICK_MS*1_000_000L-(System.nanoTime()-previous));
        previous=System.nanoTime();
        try {
            if (episode==null && Files.exists(REQ)) {
                start=System.currentTimeMillis();
                episode=JsonParser.parseString(Files.readString(REQ)).getAsJsonObject();
                Files.delete(REQ);
                String kind=episode.get("kind").getAsString();
                if (kind.equals("stop")) {
                    Files.deleteIfExists(READY);
                    reply(new JsonObject());
                    helper.succeed();
                    return;
                }
                if (kind.equals("finish") || kind.equals("step")) {
                    check(root!=null && session==episode.get("session").getAsInt(),"Stale session");
                    if (kind.equals("finish")) {
                        // Wait passively for vanilla beacon activation. No commands go to Lua.
                        observing=episode.get("ticks").getAsInt();
                        check(observing>=1 && observing<=200,"Invalid final observation interval");
                        return;
                    }
                }
                else {
                    check(kind.equals("run"),"Unknown request");
                    // Let stale lighting from a tall previous fixture settle before placing crops.
                    clearPlot();
                    settling=4;
                    return;
                }
                before=snapshot();
                var actions=episode.get("commands");
                write(root.resolve("job.json"),JSON.toJson(AUDIT? Map.of("actions",actions) : actions));
            } else if (episode!=null && observing>0) {
                if (--observing>0) return;
                var result=new JsonObject();
                result.add("after",JSON.toJsonTree(snapshot()));
                result.add("ticks",episode.get("ticks"));
                reply(result);
                root=null;
            } else if (episode!=null && settling>0) {
                if (--settling>0) return;
                reset();
                before=snapshot();
                write(root.resolve("job.json"),JSON.toJson(episode.get("commands")));
            } else if (episode!=null) {
                var file=root.resolve("response.json");
                check(System.currentTimeMillis()-start<180000,"Turtle timeout");
                if (!Files.exists(file)) return;
                var response=JsonParser.parseString(Files.readString(file)).getAsJsonObject();
                Files.delete(file);
                response.add("before",JSON.toJsonTree(before));
                response.add("after",JSON.toJsonTree(snapshot()));
                reply(response);
            }
        } catch(Exception e) {
            e.printStackTrace();
            if (episode==null) helper.fail(e.toString());
            else try {
                var error=new JsonObject();
                error.addProperty("error",e.toString());
                reply(error);
            } catch(IOException err) { helper.fail(err.toString()); }
        }
    }
}
