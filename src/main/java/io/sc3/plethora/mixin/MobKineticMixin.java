package io.sc3.plethora.mixin;

import io.sc3.plethora.gameplay.registry.Registration;
import io.sc3.plethora.integration.vanilla.method.MobKineticControl;
import net.minecraft.entity.EquipmentSlot;
import net.minecraft.entity.ai.control.JumpControl;
import net.minecraft.entity.ai.control.MoveControl;
import net.minecraft.entity.ai.pathing.EntityNavigation;
import net.minecraft.entity.mob.MobEntity;
import net.minecraft.entity.mob.SlimeEntity;
import net.minecraft.entity.passive.RabbitEntity;
import net.minecraft.item.ItemStack;
import org.jetbrains.annotations.Nullable;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(MobEntity.class)
public abstract class MobKineticMixin implements MobKineticControl {
  @Shadow protected EntityNavigation navigation;
  @Shadow protected MoveControl moveControl;
  @Shadow protected JumpControl jumpControl;

  @Unique @Nullable private ItemStack plethora$controller;

  @Override
  public void setNeuralController(@Nullable ItemStack stack) {
    if (plethora$controller == stack) return;
    plethora$controller = stack;
    navigation.stop();
  }

  @Inject(method = "tickNewAi", at = @At("HEAD"), cancellable = true)
  private void plethora$tickControlledMob(CallbackInfo ci) {
    if (plethora$controller == null) return;

    var mob = (MobEntity) (Object) this;
    if (mob.getEquippedStack(EquipmentSlot.HEAD) != plethora$controller
        || !plethora$controller.isOf(Registration.ModItems.NEURAL_INTERFACE)) {
      setNeuralController(null);
      return;
    }

    // Vanilla NoAI would also disable path following. Skip the goal selectors,
    // brain and look control while still processing the computer's walk orders.
    navigation.tick();
    // Rabbits schedule hops in mobTick. Slimes normally get their heading from a goal.
    if (mob instanceof RabbitEntity rabbit && rabbit.getTarget() == null) rabbit.mobTick();
    if (moveControl instanceof SlimeEntity.SlimeMoveControl slime) {
      float yaw = mob.getYaw();
      if (moveControl.isMoving()) {
        double dx = moveControl.getTargetX() - mob.getX();
        double dz = moveControl.getTargetZ() - mob.getZ();
        yaw = (float) Math.toDegrees(Math.atan2(dz, dx)) - 90;
      }
      slime.look(yaw, false);
    }
    moveControl.tick();
    jumpControl.tick();
    ci.cancel();
  }
}
