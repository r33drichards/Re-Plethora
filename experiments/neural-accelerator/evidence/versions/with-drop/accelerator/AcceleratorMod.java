package dev.crabcraft.accelerator;

import dan200.computercraft.api.peripheral.PeripheralLookup;
import dan200.computercraft.api.turtle.ITurtleUpgrade;
import dan200.computercraft.api.upgrades.UpgradeType;
import net.fabricmc.api.ModInitializer;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.BlockItem;
import net.minecraft.world.item.Item;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockBehaviour;

public final class AcceleratorMod implements ModInitializer {
    private static ResourceLocation id(String name) {
        return ResourceLocation.fromNamespaceAndPath("neuralaccelerator", name);
    }

    @Override
    @SuppressWarnings("unchecked")
    public void onInitialize() {
        var key = id("accelerator");
        var block = Registry.register(BuiltInRegistries.BLOCK, key,
            new Block(BlockBehaviour.Properties.ofFullCopy(Blocks.IRON_BLOCK)));
        Registry.register(BuiltInRegistries.ITEM, key, new BlockItem(block, new Item.Properties()));
        var accelerator = new NeuralAccelerator();
        PeripheralLookup.get().registerForBlocks((world, pos, state, be, side) -> accelerator, block);

        var types = (Registry<UpgradeType<? extends ITurtleUpgrade>>)
            BuiltInRegistries.REGISTRY.get(ITurtleUpgrade.typeRegistry().location());
        Registry.register(types, id("tree_sensor"), TreeSensorUpgrade.TYPE);
    }
}
