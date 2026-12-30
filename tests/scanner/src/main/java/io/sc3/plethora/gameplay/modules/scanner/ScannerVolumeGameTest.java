package io.sc3.plethora.gameplay.modules.scanner;

import net.minecraft.block.BlockState;
import net.minecraft.block.Blocks;
import net.minecraft.test.GameTest;
import net.minecraft.test.TestContext;
import net.minecraft.util.math.BlockPos;
import net.minecraft.world.World;

import java.util.ArrayList;
import java.util.List;

public class ScannerVolumeGameTest {
    private record Row(int dx, int dy, int dz, BlockState state) {}

    @GameTest(templateName = "fabric-gametest-api-v1:empty", tickLimit = 120)
    public void matchesWorldReads(TestContext test) {
        World world = test.getWorld();
        // A disposable world. Straddle X/Z zero and Y section boundaries.
        BlockPos origin = new BlockPos(0, 80, 0);
        world.setBlockState(origin.add(-16, -16, 16), Blocks.IRON_ORE.getDefaultState(), 2);
        world.setBlockState(origin.add(16, 16, -16), Blocks.GOLD_ORE.getDefaultState(), 2);
        world.setBlockState(origin.down(), Blocks.CHEST.getDefaultState(), 2);
        compare(world, origin, 1);
        compare(world, origin, 16);
        world.setBlockState(origin.down(), Blocks.AIR.getDefaultState(), 2);
        world.setBlockState(origin.up(), Blocks.STONE.getDefaultState(), 2);
        compare(world, origin, 1);
        compare(world, origin.add(-3, -1, 5), 8);
        compare(world, new BlockPos(-16, world.getBottomY(), -16), 2);
        compare(world, new BlockPos(16, world.getTopY() - 1, 16), 2);

        BlockPos far = new BlockPos(160000, 80, 160000);
        var chunks = world.getChunkManager();
        if (chunks.getWorldChunk(10000, 10000) != null) throw new AssertionError("Expected unloaded chunk");
        ScannerVolume.visit(world, far, 8, true, (dx, dy, dz, state) -> {
            throw new AssertionError("Unexpected data from unloaded chunk");
        });
        if (chunks.getWorldChunk(10000, 10000) != null) throw new AssertionError("Loaded a chunk");
        test.complete();
    }

    private static void compare(World world, BlockPos origin, int radius) {
        // The old scan() loop also loads every chunk before the sparse comparison.
        List<Row> expected = new ArrayList<>();
        for (int x = -radius; x <= radius; x++) {
            for (int y = -radius; y <= radius; y++) {
                for (int z = -radius; z <= radius; z++) {
                    expected.add(new Row(x, y, z, world.getBlockState(origin.add(x, y, z))));
                }
            }
        }
        check(world, origin, radius, false, expected);
        check(world, origin, radius, true, expected.stream().filter(row -> !row.state.isAir()).toList());
    }

    private static void check(World world, BlockPos origin, int radius, boolean sparse, List<Row> expected) {
        List<Row> actual = new ArrayList<>();
        ScannerVolume.visit(world, origin, radius, sparse, (x, y, z, state) -> actual.add(new Row(x, y, z, state)));
        if (!actual.equals(expected)) {
            throw new AssertionError("Scan mismatch at " + origin + ", radius=" + radius + ", sparse=" + sparse
                + ", expected " + expected.size() + " rows, got " + actual.size());
        }
    }
}
