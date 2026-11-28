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
# A marker makes Blender-side assertion failures fail the surrounding shell step,
# because Blender may otherwise return exit code 0 after a Python exception.
marker = scene_path.with_name("armature_verified.ok")
marker.write_text("7 bones; left_upper_arm XYZ rotation keyframes verified\\n", encoding="utf-8")
print("TEXT_TO_CINEMA_ARMATURE_OK: 7 bones and animated left_upper_arm")
