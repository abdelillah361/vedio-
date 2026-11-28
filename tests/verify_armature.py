"""Blender-side integration check for the generic armature example."""
import bpy
import sys

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if len(args) != 1:
    raise SystemExit("Usage: blender --background scene.blend --python verify_armature.py -- scene.blend")
rigs = [obj for obj in bpy.data.objects if obj.type == "ARMATURE" and obj.get("text_to_cinema_id") == "humanoid"]
assert len(rigs) == 1, "Expected exactly one humanoid armature"
rig = rigs[0]
assert {"root", "spine", "head", "left_upper_arm", "right_upper_arm", "left_thigh", "right_thigh"} <= set(rig.data.bones.keys())
assert rig.animation_data and rig.animation_data.action, "Expected bone animation action"
assert rig.pose.bones["left_upper_arm"].rotation_mode == "XYZ"
print("TEXT_TO_CINEMA_ARMATURE_OK: 7 bones and animated left_upper_arm")
