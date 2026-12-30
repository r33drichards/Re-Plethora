package io.sc3.plethora.gameplay.modules.scanner;

import dan200.computercraft.api.lua.IArguments;
import dan200.computercraft.api.lua.LuaException;
import dan200.computercraft.api.turtle.ITurtleAccess;
import dan200.computercraft.api.turtle.TurtleSide;
import io.sc3.plethora.Plethora;
import io.sc3.plethora.api.IWorldLocation;
import io.sc3.plethora.api.WorldLocation;
import io.sc3.plethora.api.method.FutureMethodResult;
import io.sc3.plethora.api.method.IContext;
import io.sc3.plethora.api.method.IUnbakedContext;
import io.sc3.plethora.api.module.IModuleContainer;
import io.sc3.plethora.api.module.SubtargetedModuleMethod;
import io.sc3.plethora.api.reference.BlockReference;
import io.sc3.plethora.core.TurtleUpgradeModule;
import io.sc3.plethora.gameplay.modules.RangeInfo;
import io.sc3.plethora.gameplay.modules.sensor.SensorMethods;
import io.sc3.plethora.gameplay.modules.sensor.SensorModuleItem;
import io.sc3.plethora.integration.vanilla.meta.block.BlockStateMeta;
import net.minecraft.block.BlockState;
import net.minecraft.registry.Registries;
import net.minecraft.util.Identifier;
import net.minecraft.util.math.BlockPos;
import net.minecraft.util.math.Vec3d;
import net.minecraft.world.World;

import javax.annotation.Nonnull;
import javax.annotation.Nullable;
import java.util.*;
import java.util.concurrent.Callable;

import static io.sc3.plethora.api.method.ArgumentExt.assertIntBetween;
import static io.sc3.plethora.api.method.ContextKeys.ORIGIN;
import static io.sc3.plethora.core.ContextHelpers.fromContext;
import static io.sc3.plethora.gameplay.registry.PlethoraModules.SCANNER_M;
import static io.sc3.plethora.gameplay.registry.PlethoraModules.SCANNER_S;
import static io.sc3.plethora.gameplay.registry.PlethoraModules.SENSOR_M;

public class ScannerMethods {
    public static final SubtargetedModuleMethod<IWorldLocation> SCAN = SubtargetedModuleMethod.of(
        "scan", SCANNER_M, IWorldLocation.class,
        "function():table -- Scan all blocks in the vicinity",
        ScannerMethods::scan
    );
    private static FutureMethodResult scan(@Nonnull IUnbakedContext<IModuleContainer> unbaked,
                                           @Nonnull IArguments args) throws LuaException {
        ScannerMethodContext ctx = getContext(unbaked);
        World world = ctx.loc.getWorld();
        BlockPos pos = ctx.loc.getPos();
        return ctx.context.getCostHandler().await(ctx.range.getBulkCost(), () ->
            FutureMethodResult.result(scan(world, pos, ctx.range.getRange(), false)));
    }

    private static List<Map<String, ?>> scan(World world, BlockPos origin, int radius, boolean sparse) {
        List<Map<String, ?>> result = new ArrayList<>();
        Map<BlockState, String> names = new IdentityHashMap<>();
        ScannerVolume.visit(world, origin, radius, sparse, (dx, dy, dz, state) -> {
            Map<String, Object> row = new HashMap<>(8);
            row.put("x", dx);
            row.put("y", dy);
            row.put("z", dz);
            row.put("name", names.computeIfAbsent(state, s -> Registries.BLOCK.getId(s.getBlock()).toString()));
            // Keep each row and its state metadata independent, including repeated blocks.
            BlockStateMeta.fillBasicMeta(row, state);
            result.add(row);
        });
        return result;
    }

    public static final SubtargetedModuleMethod<IWorldLocation> OBSERVE = SubtargetedModuleMethod.of(
        "observe", SCANNER_M, IWorldLocation.class,
        "function([radius:integer]):table -- Loaded non-air blocks and the block below, plus entities if a sensor is fitted",
        ScannerMethods::observe
    );

    @Nullable
    private static RangeInfo sensorRange(IContext<IModuleContainer> context) {
        if (context.getTarget().hasModule(SENSOR_M)) return fromContext(context, RangeInfo.class, SENSOR_M);

        // CC exposes the turtle's upgrades as two independent module containers.
        // Check the live peripheral as well as the item, so a disabled module cannot grant access.
        ITurtleAccess turtle = fromContext(context, ITurtleAccess.class, ORIGIN);
        if (turtle != null) {
            for (TurtleSide side : TurtleSide.values()) {
                if (turtle.getUpgrade(side) instanceof TurtleUpgradeModule upgrade
                    && upgrade.getHandler() instanceof SensorModuleItem sensor && turtle.getPeripheral(side) != null) {
                    return sensor.rangeInfo(upgrade.getCraftingItem());
                }
            }
        }
        return null;
    }

    private record Limits(int radius, boolean entities, double scannerCost, double sensorCost) {
        static Limits of(ScannerMethodContext ctx) {
            RangeInfo sensor = sensorRange(ctx.context);
            int radius = ctx.range.getRange();
            // Preserve the two existing configurable base prices, including the legacy scan registry key.
            var prices = Plethora.config.costSystem.getBaseCosts();
            double scan = ctx.range.getBulkCost() + (double) Math.max(0, prices.getOrDefault("plethora:scanner:sense", 0));
            if (sensor == null) return new Limits(radius, false, scan, 0);
            double sense = sensor.getBulkCost() + (double) Math.max(0, prices.getOrDefault("plethora:sensor:sense", 0));
            return new Limits(Math.min(radius, sensor.getRange()), true, scan, sense);
        }
    }

    private static FutureMethodResult observe(@Nonnull IUnbakedContext<IModuleContainer> unbaked,
                                               @Nonnull IArguments args) throws LuaException {
        ScannerMethodContext ctx = getContext(unbaked);
        Limits limits = Limits.of(ctx);
        int radius = assertIntBetween(args.optInt(0, limits.radius), 1, limits.radius, "Radius out of bounds (%s)");
        Callable<FutureMethodResult> read = () -> {
            // The turtle may have moved or swapped an upgrade while regenerating energy.
            ScannerMethodContext current = getContext(unbaked);
            if (!limits.equals(Limits.of(current))) throw new LuaException("Modules changed during observation");
            World world = current.loc.getWorld();
            BlockPos origin = current.loc.getPos();
            Map<String, Object> frame = new HashMap<>();
            frame.put("radius", radius);
            frame.put("blocks", scan(world, origin, radius, true));
            var home = world.getChunkManager().getWorldChunk(origin.getX() >> 4, origin.getZ() >> 4);
            if (home != null) {
                BlockState below = home.getBlockState(origin.down());
                frame.put("below", Registries.BLOCK.getId(below.getBlock()).toString());
            }
            if (limits.entities) frame.put("entities", SensorMethods.readEntities(current.loc, radius, world, origin));
            return FutureMethodResult.result(frame);
        };

        var cost = ctx.context.getCostHandler();
        var cfg = Plethora.config.costSystem;
        double total = limits.scannerCost + limits.sensorCost;
        if (cfg.awaitRegen && !cfg.allowNegative && total > cfg.limit && limits.entities
            && limits.scannerCost <= cfg.limit && limits.sensorCost <= cfg.limit) {
            // High-level modules may need more than one full charge.
            return cost.await(limits.scannerCost, () -> cost.await(limits.sensorCost, read));
        }
        return cost.await(total, read);
    }

    public static final SubtargetedModuleMethod<IWorldLocation> GET_BLOCK_META = SubtargetedModuleMethod.of(
        "getBlockMeta", SCANNER_M, IWorldLocation.class,
        "function(x:integer, y:integer, z:integer):table|nil -- -- Get metadata about a nearby block",
        ScannerMethods::getBlockMeta
    );
    private static FutureMethodResult getBlockMeta(@Nonnull IUnbakedContext<IModuleContainer> unbaked,
                                                   @Nonnull IArguments args) throws LuaException {
        ScannerMethodContext ctx = getContext(unbaked);
        int radius = ctx.range.getRange();

        int x = assertIntBetween(args, 0, -radius, radius, "X coordinate out of bounds (%s)");
        int y = assertIntBetween(args, 1, -radius, radius, "Y coordinate out of bounds (%s)");
        int z = assertIntBetween(args, 2, -radius, radius, "Z coordinate out of bounds (%s)");

        return FutureMethodResult.result(ctx.context
            .makeChild(new BlockReference(new WorldLocation(ctx.loc.getWorld(), ctx.loc.getPos().add(x, y, z))))
            .getMeta());
    }
  private static double rayLengthForCube(Vec3d dir, int range) {
    final double EPS = 1.0e-8;

    double t = Double.POSITIVE_INFINITY;

    if (Math.abs(dir.x) > EPS) {
      t = Math.min(t, range / Math.abs(dir.x));
    }
    if (Math.abs(dir.y) > EPS) {
      t = Math.min(t, range / Math.abs(dir.y));
    }
    if (Math.abs(dir.z) > EPS) {
      t = Math.min(t, range / Math.abs(dir.z));
    }

    return t;
  }
  private static List<BlockPos> raycastBlocksWithinDistance(
    World world,
    Vec3d origin,
    BlockPos originPos,
    Vec3d direction,
    double maxDistance
  ) {
    List<BlockPos> hits = new ArrayList<>();

    Vec3d dir = direction.normalize();

    int x = originPos.getX();
    int y = originPos.getY();
    int z = originPos.getZ();

    int stepX = dir.x > 0 ? 1 : dir.x < 0 ? -1 : 0;
    int stepY = dir.y > 0 ? 1 : dir.y < 0 ? -1 : 0;
    int stepZ = dir.z > 0 ? 1 : dir.z < 0 ? -1 : 0;

    double tDeltaX = stepX == 0 ? Double.POSITIVE_INFINITY : Math.abs(1.0 / dir.x);
    double tDeltaY = stepY == 0 ? Double.POSITIVE_INFINITY : Math.abs(1.0 / dir.y);
    double tDeltaZ = stepZ == 0 ? Double.POSITIVE_INFINITY : Math.abs(1.0 / dir.z);

    double xDist = stepX > 0
      ? (x + 1 - origin.x)
      : (origin.x - x);
    double yDist = stepY > 0
      ? (y + 1 - origin.y)
      : (origin.y - y);
    double zDist = stepZ > 0
      ? (z + 1 - origin.z)
      : (origin.z - z);

    double tMaxX = stepX == 0 ? Double.POSITIVE_INFINITY : xDist / Math.abs(dir.x);
    double tMaxY = stepY == 0 ? Double.POSITIVE_INFINITY : yDist / Math.abs(dir.y);
    double tMaxZ = stepZ == 0 ? Double.POSITIVE_INFINITY : zDist / Math.abs(dir.z);

    double t = 0.0;

    while (t <= maxDistance) {
      BlockPos pos = new BlockPos(x, y, z);

      if (!pos.equals(originPos)) {
        BlockState state = world.getBlockState(pos);
        if (!state.isAir()) {
          hits.add(pos);
        }
      }

      if (tMaxX < tMaxY) {
        if (tMaxX < tMaxZ) {
          x += stepX;
          t = tMaxX;
          tMaxX += tDeltaX;
        } else {
          z += stepZ;
          t = tMaxZ;
          tMaxZ += tDeltaZ;
        }
      } else {
        if (tMaxY < tMaxZ) {
          y += stepY;
          t = tMaxY;
          tMaxY += tDeltaY;
        } else {
          z += stepZ;
          t = tMaxZ;
          tMaxZ += tDeltaZ;
        }
      }
    }

    return hits;
  }





  public static final SubtargetedModuleMethod<IWorldLocation> RAYCAST = SubtargetedModuleMethod.of(
    "raycast", SCANNER_M, IWorldLocation.class,
    "function(yaw:number, pitch:number, distance:number):table|nil -- Raycast in a direction and return all blocks in its path",
    ScannerMethods::raycast
  );
  private static FutureMethodResult raycast(
    @Nonnull IUnbakedContext<IModuleContainer> unbaked,
    @Nonnull IArguments args
  ) throws LuaException {
    ScannerMethodContext ctx = getContext(unbaked);

    // --- Argument validation ---
    if (args.count() < 2) {
      throw new LuaException("Expected yaw and pitch");
    }

    double yaw = args.getDouble(0);
    double pitch = args.getDouble(1);
    Optional<Double> userDistance = args.optDouble(2);
    if (userDistance.orElse(Double.POSITIVE_INFINITY) < 0) {
      throw new LuaException("Distance must be non-negative");
    }





    if (yaw < -180 || yaw > 180 ) {
      throw new LuaException("Yaw must be between -180 and 180 degrees");
    }
    if (pitch < -90.0 || pitch > 90.0) {
      throw new LuaException("Pitch must be between -90 and 90 degrees");
    }


    World world = ctx.loc.getWorld();
    BlockPos originPos = ctx.loc.getPos();

    int range = ctx.range.getRange();

    double yawRad = Math.toRadians(yaw);
    double pitchRad = Math.toRadians(pitch);

    Vec3d direction = new Vec3d(
      -Math.sin(yawRad) * Math.cos(pitchRad),
      -Math.sin(pitchRad),
      Math.cos(yawRad) * Math.cos(pitchRad)
    ).normalize();
    double maxRayLength = rayLengthForCube(direction, range);
    double rayLength = userDistance.orElse(maxRayLength);
    if (rayLength > maxRayLength) {
        throw new LuaException("Distance exceeds scanner range");
    }
    Vec3d origin = Vec3d.ofCenter(originPos);






    List<BlockPos> hits = raycastBlocksWithinDistance(
      world,
      origin,
      originPos,
      direction,
      rayLength
    );

    if (hits.isEmpty()) {
      return FutureMethodResult.result((Object) null);
    }

    List<Map<String, Object>> result = new ArrayList<>();
    for (BlockPos hitPos : hits) {
      int dx = hitPos.getX() - originPos.getX();
      int dy = hitPos.getY() - originPos.getY();
      int dz = hitPos.getZ() - originPos.getZ();

      if (Math.abs(dx) > range || Math.abs(dy) > range || Math.abs(dz) > range) {
        continue;
      }

      BlockState state = world.getBlockState(hitPos);
      Identifier name = Registries.BLOCK.getId(state.getBlock());

      Map<String, Object> entry = new HashMap<>(6);
      entry.put("x", dx);
      entry.put("y", dy);
      entry.put("z", dz);
      entry.put("name", name.toString());

      BlockStateMeta.fillBasicMeta(entry, state);


      result.add(entry);
    }

    return FutureMethodResult.result(result);
  }


  private record ScannerMethodContext(IContext<IModuleContainer> context, IWorldLocation loc, RangeInfo range) {}
    private static ScannerMethodContext getContext(@Nonnull IUnbakedContext<IModuleContainer> unbaked) throws LuaException {
        IContext<IModuleContainer> ctx = unbaked.bake();
        IWorldLocation location = fromContext(ctx, IWorldLocation.class, ORIGIN);
        RangeInfo range = fromContext(ctx, RangeInfo.class, SCANNER_S);
        return new ScannerMethodContext(ctx, location, range);
    }
}
