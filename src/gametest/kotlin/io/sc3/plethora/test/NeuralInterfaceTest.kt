package io.sc3.plethora.test

import dan200.computercraft.shared.computer.core.ServerContext
import dev.emi.trinkets.api.TrinketItem
import io.sc3.plethora.gameplay.neural.NeuralComputer
import io.sc3.plethora.gameplay.neural.NeuralComputerHandler.tryGetServer
import io.sc3.plethora.gameplay.neural.NeuralHelpers
import io.sc3.plethora.gameplay.registry.Registration.ModItems.NEURAL_INTERFACE
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest
import net.minecraft.block.Blocks
import net.minecraft.entity.EntityType
import net.minecraft.entity.EquipmentSlot.HEAD
import net.minecraft.entity.player.PlayerEntity
import net.minecraft.item.ItemStack
import net.minecraft.test.GameTest
import net.minecraft.test.TestContext
import net.minecraft.util.Hand.MAIN_HAND
import net.minecraft.util.math.BlockPos
import net.minecraft.world.GameMode

class NeuralInterfaceTest : FabricGameTest {
  @GameTest(templateName = "plethora-gametest:arena", tickLimit = 1600)
  fun heldInterfaceTimesOut(context: TestContext) {
    context.unequipRunningInterface { player, original ->
      // CC:Tweaked checks ticksSincePing > 100 before incrementing the counter.
      context.waitAndRun(101) {
        val held = tryGetServer(player.mainHandStack, player)
        context.assertTrue(held === original && original.isOn, "Held computer stopped before the timeout")
      }
      context.waitAndRun(102) {
        val registry = ServerContext.get(context.world.server).registry()
        context.assertTrue(player.mainHandStack.isOf(NEURAL_INTERFACE), "Player lost the interface")
        context.assertTrue(registry.get(original.instanceUUID) == null, "Held computer did not unload on tick 102")
        context.complete()
      }
    }
  }

  @GameTest(templateName = "plethora-gametest:arena", tickLimit = 1600)
  fun transferToHorseStartsNewInstance(context: TestContext) {
    context.unequipRunningInterface { player, original ->
      context.setBlockState(3, 0, 4, Blocks.STONE)
      val horse = context.spawnEntity(EntityType.HORSE, 3, 1, 4)
      horse.isAiDisabled = true
      context.createTimedTaskRunner().expectMinDurationAndRun(1) {
        val held = tryGetServer(player.mainHandStack, player)
        context.assertTrue(held === original && original.isOn, "Player's computer stopped before transfer")
        player.interact(horse, MAIN_HAND)
        val equipped = horse.getEquippedStack(HEAD)
        context.assertTrue(player.mainHandStack.isEmpty && equipped.isOf(NEURAL_INTERFACE),
          "Interface did not transfer to the horse")
        context.assertTrue(tryGetServer(equipped, horse) !== original,
          "Horse can access the player's running computer before its first tick")
      }.createAndAdd {
        val installed = tryGetServer(horse.getEquippedStack(HEAD), horse)
        context.assertTrue(installed?.entity?.get() === horse && installed.isOn, "Horse's computer did not boot")
      }.createAndAddReported {
        val installed = tryGetServer(horse.getEquippedStack(HEAD), horse)
        context.assertTrue(installed !== original, "Horse reused the player's running computer")
        context.assertTrue(installed.id == original.id, "Transfer changed the persistent computer ID")
        horse.discard()
      }.completeIfSuccessful()
    }
  }

  private fun TestContext.unequipRunningInterface(test: (PlayerEntity, NeuralComputer) -> Unit) {
    val player = createMockPlayer(GameMode.SURVIVAL)
    setBlockState(3, 0, 2, Blocks.STONE)
    player.setPosition(getAbsolutePos(BlockPos(3, 1, 2)).toBottomCenterPos())
    assertTrue(TrinketItem.equipItem(player, ItemStack(NEURAL_INTERFACE)), "Could not equip the interface")
    val equipped = NeuralHelpers.getSlot(player).orElseThrow()

    // Mock players aren't spawned. Tick their inventory and Trinkets before each test step.
    runAtEveryTick(player::tick)
    createTimedTaskRunner().createAndAdd {
      val original = tryGetServer(equipped.right, player)
      assertTrue(original?.entity?.get() === player && original.isOn, "Player's computer did not boot")
      val slot = equipped.left
      player.setStackInHand(MAIN_HAND, slot.inventory().removeStack(slot.index()))
      test(player, original)
    }
  }
}
