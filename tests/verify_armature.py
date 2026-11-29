"""Blender-side integration check for the generic armature example."""
import bpy
import sys
from pathlib import Path
from mathutils import Vector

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
# Confirm actual vertex deformation from automatic skin weights.
scene = bpy.context.scene
left_arm = next(obj for obj in bpy.data.objects if obj.get("text_to_cinema_id") == "left_arm")
# The scene language is Y-up; the rendered camera must point its screen-up axis toward world +Y.
bpy.context.view_layer.update()
camera_up_world = scene.camera.matrix_world.to_3x3() @ Vector((0.0, 1.0, 0.0))
assert camera_up_world.dot(Vector((0.0, 1.0, 0.0))) > 0.9, f"Camera is not aligned to Y-up: {camera_up_world}"
assert left_arm.type == "MESH", "Left arm must be a mesh"
modifiers = [m for m in left_arm.modifiers if m.type == "ARMATURE" and m.object == rig]
assert len(modifiers) == 1, "Left arm must have an Armature modifier targeting the rig"
bone_groups = {group.name for group in left_arm.vertex_groups}
assert {"left_upper_arm", "spine"} & bone_groups, f"Missing expected skin groups: {bone_groups}"
assert len(left_arm.vertex_groups) >= 2, "Expected multiple weighted bone groups"

def evaluated_world_vertices(obj):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    try:
        return [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
    finally:
        evaluated.to_mesh_clear()

scene.frame_set(scene.frame_start)
bpy.context.view_layer.update()
start_vertices = evaluated_world_vertices(left_arm)
scene.frame_set(scene.frame_end)
bpy.context.view_layer.update()
end_vertices = evaluated_world_vertices(left_arm)
assert len(start_vertices) == len(end_vertices) and len(start_vertices) > 0, "Deformed mesh vertex count changed"
deltas = [(end - start).length for start, end in zip(start_vertices, end_vertices)]
assert max(deltas) > 0.05, f"Skin modifier did not deform vertices enough: max delta={max(deltas)}"
assert max(deltas) - min(deltas) > 0.01, "Mesh only moved rigidly; expected non-uniform vertex deformation"

# Check the other body parts are also skinned, not just the animated arm.
for object_id in ("torso", "head", "right_arm", "left_leg", "right_leg"):
    mesh_obj = next(obj for obj in bpy.data.objects if obj.get("text_to_cinema_id") == object_id)
    assert any(m.type == "ARMATURE" and m.object == rig for m in mesh_obj.modifiers), f"{object_id} has no armature modifier"
    assert len(mesh_obj.vertex_groups) >= 1, f"{object_id} has no bone weights"

# A marker makes Blender-side assertion failures fail the surrounding shell step,
# because Blender may otherwise return exit code 0 after a Python exception.
marker = scene_path.with_name("armature_verified.ok")
marker.write_text("7 bones; automatic skin weights and non-rigid vertex deformation verified\\n", encoding="utf-8")
print("TEXT_TO_CINEMA_ARMATURE_OK: 7 bones, skinned body parts, non-rigid vertex deformation")
