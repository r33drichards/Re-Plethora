package dev.crabcraft.rig;

import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.locks.LockSupport;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.*;
import net.minecraft.gametest.framework.*;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.RandomSource;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.*;
import net.minecraft.world.item.crafting.*;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.phys.AABB;

/** Test-only mod. Set up the scene before powering the turtle, then observe passively. */
public final class MangroveTest {
    private ServerLevel level;
    private GameTestHelper helper;
    private static final BlockPos DOCK = new BlockPos(0,66,0);
    private static final Path NEXT = Path.of("next");
    private static final AABB BOX = new AABB(DOCK).inflate(24);
    private long previous, t0;
    private String mode = "", last = "";
    private boolean running, verified;
    private int observedTick;
    private Path cc;
    private PrintWriter trace;
    private final Set<Integer> drops = new HashSet<>();

    @GameTest(template = "fabric-gametest-api-v1:empty", timeoutTicks = 108000)
    public void harvest(GameTestHelper h) {
        if (System.getProperty("fabric-api.gametest") == null) h.fail("Requires isolated GameTest server");
        helper = h;
        level = h.getLevel();
        cc = level.getServer().getWorldPath(LevelResource.ROOT).resolve("computercraft");
        for (int z=-2; z<2; z++) for (int x=-2; x<2; x++) level.setChunkForced(x,z,true);
        cmd("gamerule doMobSpawning false");
        cmd("gamerule doTileDrops true");
        cmd("gamerule randomTickSpeed 3");
        var i = Items.IRON_INGOT;
        var q = Items.QUARTZ;
        var r = Items.REDSTONE;
        var input = CraftingInput.of(3,3,List.of(i,r,i,q,Items.COMPARATOR,q,i,r,i).stream().map(ItemStack::new).toList());
        var recipe = level.getServer().getRecipeManager().getRecipeFor(RecipeType.CRAFTING,input,level).orElseThrow();
        var output = recipe.value().assemble(input,level.registryAccess());
        if (!BuiltInRegistries.ITEM.getKey(output.getItem()).toString().equals("neuralaccelerator:accelerator")) h.fail("Recipe failed");
        System.out.println("RIG crafted " + output + " at " + cc.toAbsolutePath());
        cmd("fill -24 64 -24 24 64 24 minecraft:dirt");
        cmd("fill -24 65 -24 24 65 24 minecraft:grass_block");
        System.out.println("RIG READY");
        h.onEachTick(this::tick);
    }

    private void cmd(String s) {
        var server = level.getServer();
        server.getCommands().performPrefixedCommand(server.createCommandSourceStack().withLevel(level), s);
    }

    private List<BlockPos> turtles() {
        var out = new ArrayList<BlockPos>();
        for (int z=-1;z<=1;z++) for (int x=-1;x<=0;x++) {
            for (var e : level.getChunk(x,z).getBlockEntities().entrySet()) {
                if (e.getKey().getY()>=66 && e.getValue().getClass().getName().contains("TurtleBlockEntity"))
                    out.add(e.getKey());
            }
        }
        return out;
    }

    private String data(BlockPos p) {
        var be=level.getBlockEntity(p);
        return be==null ? "-" : be.saveWithoutMetadata(level.registryAccess()).toString();
    }

    private String snapshot() {
        StringBuilder s = new StringBuilder();
        for (var p:turtles())
            s.append(p.toShortString()).append(" ").append(level.getBlockState(p)).append(" ").append(data(p));
        s.append(" chest=").append(data(DOCK.below()));
        s.append(" east=").append(level.getBlockState(DOCK.east()));
        return s.toString();
    }

    private void scene(String label) throws IOException {
        var counts = new TreeMap<String,Integer>();
        try (var f = Files.newBufferedWriter(Path.of(mode+"-"+label+".csv"))) {
            f.write("x,y,z,block\n");
            for (var p : BlockPos.betweenClosed(-24,65,-24,24,90,24)) {
                var state = level.getBlockState(p);
                if (state.isAir() || state.is(Blocks.GRASS_BLOCK) || state.is(Blocks.DIRT)) continue;
                String id=BuiltInRegistries.BLOCK.getKey(state.getBlock()).toString();
                counts.merge(id,1,Integer::sum);
                f.write(p.getX()+","+p.getY()+","+p.getZ()+","+id+"\n");
            }
        }
        var loose = level.getEntitiesOfClass(ItemEntity.class, BOX);
        System.out.println("RIG "+mode+" "+label+" "+counts+" loose="+loose+" "+snapshot());
        if (label.equals("after") && (mode.equals("harvest") || mode.equals("primitive")) && counts.size()==4 &&
            loose.isEmpty() && turtles().equals(List.of(DOCK)) && data(DOCK.below()).contains("mangrove_log")
            && !data(DOCK).contains("minecraft:mangrove") && Files.exists(cc.resolve("computer/42/ok"))) verified=true;
    }

    private void start(String name) throws IOException {
        mode=name;
        for (var p:turtles()) level.setBlockAndUpdate(p,Blocks.AIR.defaultBlockState());
        for (var p:List.of(DOCK.north(),DOCK.above(),DOCK.below())) level.setBlockAndUpdate(p,Blocks.AIR.defaultBlockState());
        // All clearing is restricted to this disposable fixture, before any measurement.
        for (var p:BlockPos.betweenClosed(-14,66,-6,14,90,23)) {
            if (!level.isEmptyBlock(p)) level.setBlock(p,Blocks.AIR.defaultBlockState(),2);
        }
        cmd("fill -14 65 -6 14 65 23 minecraft:grass_block");
        for (var drop:level.getEntitiesOfClass(ItemEntity.class,BOX)) drop.discard();
        if ((mode.equals("harvest") || mode.equals("primitive"))) {
            var feature = level.registryAccess().registryOrThrow(Registries.CONFIGURED_FEATURE)
                .get(ResourceLocation.withDefaultNamespace("mangrove"));
            long seed=Long.getLong("tree.seed",42L);
            if (!feature.place(level,level.getChunkSource().getGenerator(),RandomSource.create(seed),DOCK.south(8)))
                helper.fail("Minecraft mangrove feature failed");
            System.out.println("RIG minecraft:mangrove seed="+seed);
            if (Boolean.getBoolean("tree.control")) {
                cmd("summon minecraft:item 5.5 66 2.5 {Item:{id:\"minecraft:apple\",count:1},PickupDelay:0s}");
                System.out.println("RIG loose-item control enabled, one apple external to the tree");
            }
        }
        cmd("setblock 0 65 0 minecraft:chest[facing=south]");
        cmd("setblock 0 67 0 neuralaccelerator:accelerator");
        cmd("setblock 0 66 -1 computercraft:disk_drive[facing=north]{Item:{id:\"computercraft:disk\",count:1,components:{\"computercraft:disk_id\":42,\"computercraft:storage_capacity\":8388608L}}}");
        System.out.println("RIG disk "+data(DOCK.north()));
        if (mode.equals("check")) cmd("setblock 1 66 0 minecraft:dirt");
        var root=cc.resolve("computer/42");
        Files.createDirectories(root);
        Files.deleteIfExists(root.resolve("ok"));
        Files.deleteIfExists(root.resolve("failed"));
        Files.writeString(root.resolve("mode"),mode);
        Files.copy(Path.of("startup.lua"),root.resolve("startup.lua"),StandardCopyOption.REPLACE_EXISTING);
        cmd("setblock 0 66 0 computercraft:turtle_advanced[facing=south]{ComputerId:42,On:1b,Fuel:4000,LeftUpgrade:{id:\"minecraft:diamond_pickaxe\"},RightUpgrade:{id:\"neuralaccelerator:tree_sensor\"}}");
        if (mode.equals("check")) cmd("item replace block 0 66 0 container.0 with minecraft:coal");
        trace = new PrintWriter(Files.newBufferedWriter(Path.of(mode+"-server.tsv")));
        trace.println("tick\tutc_ms\ttick_interval_ms\twork_ms\tstate_change");
        drops.clear();
        scene("before");
        t0=System.nanoTime();
        running=true;
        observedTick=0;
        last="";
    }

    private void tick() {
        try {
            // Vanilla GameTest normally ticks uncapped. Pace to 20 TPS, never accelerate lagged ticks.
            long work=System.nanoTime()-previous;
            while (System.nanoTime()-previous<50_000_000L)
                LockSupport.parkNanos(50_000_000L-(System.nanoTime()-previous));
            long now=System.nanoTime();
            long delta=now-previous;
            previous=now;
            if (!running && Files.exists(NEXT)) {
                String label=Files.readString(NEXT).trim();
                Files.delete(NEXT);
                if (label.equals("finish")) {
                    if (!verified) helper.fail("No verified harvest");
                    helper.succeed();
                    return;
                }
                if (List.of("bench","check","harvest","baselines","probe","primitive").contains(label)) start(label);
                return;
            }
            if (!running) return;
            observedTick++;
            String state=snapshot();
            String changes=state.equals(last) ? "" : state;
            last=state;
            for (var drop:level.getEntitiesOfClass(ItemEntity.class,BOX))
                if (drops.add(drop.getId())) changes+=" NEW_DROP "+drop.getItem()+" "+drop.position();
            trace.println(observedTick+"\t"+System.currentTimeMillis()+"\t"+delta/1e6+"\t"+work/1e6+"\t"+changes);
            if (observedTick%20==0) trace.flush();
            if (observedTick%200==0) System.out.println("RIG "+mode+" tick="+observedTick+" "+state);
            var root=cc.resolve("computer/42");
            if (Files.exists(root.resolve("ok")) || Files.exists(root.resolve("failed")) || Files.exists(Path.of("abort-stage"))) {
                Files.deleteIfExists(Path.of("abort-stage"));
                running=false;
                trace.close();
                scene("after");
                System.out.println("RIG "+mode+" done, boot-inclusive seconds="+(System.nanoTime()-t0)/1e9+" verified="+verified);
            }
        } catch (IOException ex) {
            helper.fail(ex.toString());
        }
    }
}
