"""Blender-side integration check for the generic armature example."""
import bpy
import sys
from pathlib import Path

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if len(args) != 1:
    raise SystemExit("Usage: blender --background scene.blend --python verify_armature.py -- scene.blend")
scene_path = Path(args[0]).resolve()
rigs = [obj for obj in bpy.data.objects if obj.type == "ARMATURE" and obj.get("text_to_cinema_id") == "humanoid"]
assert len(rigs) == 1, "Expected exactly one humanoid armature"
rig = rigs[0]
expected = {"root", "spine", "head", "left_upper_arm", "right_upper_arm", "left_thigh", "right_thigh"}
assert expected <= set(rig.data.bones.keys()), "Humanoid rig is missing expected bones"
assert rig.animation_data and rig.animation_data.action, "Expected bone animation action"
bone = rig.pose.bones["left_upper_arm"]
assert bone.rotation_mode == "XYZ", f"Expected XYZ rotation mode, got {bone.rotation_mode}"
# Confirm keyframes target the intended pose bone rather than merely an object action.
action = rig.animation_data.action
paths = []
if hasattr(action, "fcurves"):
    paths = [curve.data_path for curve in action.fcurves]
else:
    for layer in action.layers:
        for strip in layer.strips:
            for slot in action.slots:
                bag = strip.channelbag(slot)
                if bag:
                    paths.extend(curve.data_path for curve in bag.fcurves)
expected_path = 'pose.bones["left_upper_arm"].rotation_euler'
assert expected_path in paths, f"Missing bone rotation curves: {paths}"
# Confirm the character geometry is rigidly attached to the intended moving bones.
left_arm = next(obj for obj in bpy.data.objects if obj.get("text_to_cinema_id") == "left_arm")
assert left_arm.parent == rig, "Left arm mesh must be parented to the humanoid rig"
assert left_arm.parent_type == "BONE" and left_arm.parent_bone == "left_upper_arm", "Left arm must follow left_upper_arm"
scene = bpy.context.scene
scene.frame_set(scene.frame_start)
bpy.context.view_layer.update()
start_matrix = left_arm.matrix_world.copy()
scene.frame_set(scene.frame_end)
bpy.context.view_layer.update()
end_matrix = left_arm.matrix_world.copy()
assert (end_matrix.translation - start_matrix.translation).length > 0.05, "Attached arm did not move with the animated bone"
# A marker makes Blender-side assertion failures fail the surrounding shell step,
# because Blender may otherwise return exit code 0 after a Python exception.
marker = scene_path.with_name("armature_verified.ok")
marker.write_text("7 bones; left_upper_arm rotation and rigid mesh attachment verified\\n", encoding="utf-8")
print("TEXT_TO_CINEMA_ARMATURE_OK: 7 bones, animated left_upper_arm, attached mesh follows bone")
