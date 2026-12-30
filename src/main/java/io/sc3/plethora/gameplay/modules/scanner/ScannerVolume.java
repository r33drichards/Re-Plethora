package io.sc3.plethora.gameplay.modules.scanner;

import net.minecraft.block.BlockState;
import net.minecraft.util.math.BlockPos;
import net.minecraft.world.World;
import net.minecraft.world.chunk.WorldChunk;

/** A single world-thread read. Neither chunks nor block states survive the call. */
final class ScannerVolume {
    @FunctionalInterface
    interface Sink {
        void accept(int dx, int dy, int dz, BlockState state);
    }

    private ScannerVolume() {}

    static void visit(World world, BlockPos origin, int radius, boolean sparse, Sink sink) {
        int x = origin.getX(), y = origin.getY(), z = origin.getZ();
        int minZ = z - radius, maxZ = z + radius;
        int firstChunkZ = minZ >> 4, lastChunkZ = maxZ >> 4;
        WorldChunk[] strip = new WorldChunk[lastChunkZ - firstChunkZ + 1];
        BlockPos.Mutable pos = new BlockPos.Mutable();

        // Keep scan()'s X/Y/Z ordering. Refresh the strip at each X chunk boundary,
        // including when the cube straddles coordinate zero.
        for (int bx = x - radius; bx <= x + radius; bx++) {
            if (bx == x - radius || (bx & 15) == 0) {
                for (int cz = firstChunkZ; cz <= lastChunkZ; cz++) {
                    strip[cz - firstChunkZ] = sparse
                        ? world.getChunkManager().getWorldChunk(bx >> 4, cz)
                        : world.getChunk(bx >> 4, cz);
                }
            }

            for (int by = y - radius; by <= y + radius; by++) {
                if (world.isOutOfHeightLimit(by)) {
                    // Preserve vanilla's out-of-world state in the dense API.
                    if (!sparse) {
                        BlockState outside = world.getBlockState(pos.set(bx, by, z));
                        for (int bz = minZ; bz <= maxZ; bz++) {
                            sink.accept(bx - x, by - y, bz - z, outside);
                        }
                    }
                    continue;
                }

                for (int cz = firstChunkZ; cz <= lastChunkZ; cz++) {
                    WorldChunk chunk = strip[cz - firstChunkZ];
                    if (chunk == null) continue;
                    if (sparse && chunk.getSection(world.getSectionIndex(by)).isEmpty()) continue;
                    int start = Math.max(minZ, cz << 4);
                    int end = Math.min(maxZ, (cz << 4) + 15);
                    for (int bz = start; bz <= end; bz++) {
                        BlockState state = chunk.getBlockState(pos.set(bx, by, bz));
                        if (!sparse || !state.isAir()) sink.accept(bx - x, by - y, bz - z, state);
                    }
                }
            }
        }
    }
}
