"""Blender-side integration check for the generic armature example."""
import bpy
import sys
import math
from pathlib import Path
from mathutils import Vector

# Blender runs its own Python interpreter and may not inherit the editable
# installation's site-packages path. Add the repository root so the same
# source package can be imported reliably in local and CI Blender sessions.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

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
rotation_curves = []
if hasattr(action, "fcurves"):
    all_curves = list(action.fcurves)
else:
    all_curves = []
    for layer in action.layers:
        for strip in layer.strips:
            for slot in action.slots:
                bag = strip.channelbag(slot)
                if bag:
                    all_curves.extend(bag.fcurves)
paths = [curve.data_path for curve in all_curves]
expected_path = 'pose.bones["left_upper_arm"].rotation_euler'
rotation_curves = [curve for curve in all_curves if curve.data_path == expected_path]
assert rotation_curves, f"Missing bone rotation curves: {paths}"

# A second rig uses a different name for the same conceptual arm bone. The
# instance-level bone_map must retarget the clip's left_upper_arm track to arm_L.
mapped_rigs = [obj for obj in bpy.data.objects if obj.type == "ARMATURE" and obj.get("text_to_cinema_id") == "alternate_named_rig"]
assert len(mapped_rigs) == 1, "Expected exactly one alternate-naming armature"
mapped_rig = mapped_rigs[0]
assert "arm_L" in mapped_rig.data.bones, "Alternate rig is missing arm_L"
assert mapped_rig.animation_data and mapped_rig.animation_data.action, "Expected mapped motion action on alternate rig"
mapped_action = mapped_rig.animation_data.action
if hasattr(mapped_action, "fcurves"):
    mapped_curves = list(mapped_action.fcurves)
else:
    mapped_curves = []
    for layer in mapped_action.layers:
        for strip in layer.strips:
            for slot in mapped_action.slots:
                bag = strip.channelbag(slot)
                if bag:
                    mapped_curves.extend(bag.fcurves)
mapped_path = 'pose.bones["arm_L"].rotation_euler'
assert any(curve.data_path == mapped_path for curve in mapped_curves), "Motion clip was not remapped onto arm_L"
assert min(len(curve.keyframe_points) for curve in rotation_curves) >= 8, "Expected repeated motion keyframes on the arm"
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
start_rotation = tuple(bone.rotation_euler)
start_vertices = evaluated_world_vertices(left_arm)
# Inspect a non-loop-boundary pose where the arm is deliberately rotated.
middle_frame = scene.frame_start + round(0.375 * scene.render.fps)
scene.frame_set(middle_frame)
bpy.context.view_layer.update()
middle_vertices = evaluated_world_vertices(left_arm)
scene.frame_set(scene.frame_end)
bpy.context.view_layer.update()
end_rotation = tuple(bone.rotation_euler)
assert max(abs(start_rotation[i] - end_rotation[i]) for i in range(3)) < 1e-4, "Two repeated motion cycles must return the arm to the starting pose"
assert len(start_vertices) == len(middle_vertices) and len(start_vertices) > 0, "Deformed mesh vertex count changed"
deltas = [(middle - start).length for start, middle in zip(start_vertices, middle_vertices)]
assert max(deltas) > 0.05, f"Skin modifier did not deform vertices enough: max delta={max(deltas)}"
# The example's arm is a separate limb segment and is expected to move nearly rigidly.
# Exercise non-uniform blending with a temporary mesh that crosses the shoulder joint.
from text_to_cinema.blender_bridge import apply_automatic_skin, apply_motion_instances
probe_vertices = []
for y in (1.35, 1.55, 1.75, 1.95):
    for x in (-0.95, -0.75, -0.55, -0.35, -0.15):
        probe_vertices.append((x, y, 0.0))
probe_faces = []
columns = 5
for row in range(3):
    for col in range(columns - 1):
        a = row * columns + col
        b = a + 1
        c = a + columns + 1
        d = a + columns
        probe_faces.append((a, b, c, d))
probe_mesh = bpy.data.meshes.new("Skin Deformation Probe Mesh")
probe_mesh.from_pydata(probe_vertices, [], probe_faces)
probe_mesh.update()
probe_obj = bpy.data.objects.new("Skin Deformation Probe", probe_mesh)
scene.collection.objects.link(probe_obj)
apply_automatic_skin(probe_obj, rig, {"max_influences": 4, "falloff": 2.0})
probe_obj.hide_render = True
scene.frame_set(scene.frame_start)
bpy.context.view_layer.update()
probe_start = evaluated_world_vertices(probe_obj)
scene.frame_set(middle_frame)
bpy.context.view_layer.update()
probe_middle = evaluated_world_vertices(probe_obj)
probe_deltas = [(middle - start).length for start, middle in zip(probe_start, probe_middle)]
assert max(probe_deltas) > 0.05, f"Joint-spanning skinned mesh did not deform: max delta={max(probe_deltas)}"
assert max(probe_deltas) - min(probe_deltas) > 0.01, f"Expected non-uniform deformation across shoulder joint, got range {min(probe_deltas)}..{max(probe_deltas)}"

# Verify calibrated motion retargeting: a differently named source channel
# maps to the target bone and composes a 15-degree local-space correction.
retarget_clip = [{
    "id": "retarget_probe",
    "duration_seconds": 0.5,
    "interpolation": "linear",
    "tracks": [{
        "bone_id": "source_upper_arm",
        "type": "rotate",
        "keyframes": [
            {"time_seconds": 0.0, "value": [0.0, 0.0, 0.0]},
            {"time_seconds": 0.5, "value": [0.0, 0.0, 10.0]},
        ],
    }],
}]
retarget_instance = [{
    "id": "retarget_probe_instance",
    "clip_id": "retarget_probe",
    "rig_id": "humanoid",
    "start_seconds": 2.0,
    "bone_map": {"source_upper_arm": "right_upper_arm"},
    "rotation_offsets_degrees": {"source_upper_arm": [0.0, 0.0, 15.0]},
}]
apply_motion_instances(retarget_clip, retarget_instance, {"humanoid": rig}, scene.render.fps)
retarget_end_frame = round((2.0 + 0.5) * scene.render.fps) + 1
scene.frame_set(retarget_end_frame)
bpy.context.view_layer.update()
retargeted_degrees = math.degrees(rig.pose.bones["right_upper_arm"].rotation_euler.z)
assert abs(retargeted_degrees - 25.0) < 1e-3, (
    f"Expected mapped 10-degree source rotation plus 15-degree correction, got {retargeted_degrees}"
)

# Check the other body parts are also skinned, not just the animated arm.
for object_id in ("torso", "head", "right_arm", "left_leg", "right_leg"):
    mesh_obj = next(obj for obj in bpy.data.objects if obj.get("text_to_cinema_id") == object_id)
    assert any(m.type == "ARMATURE" and m.object == rig for m in mesh_obj.modifiers), f"{object_id} has no armature modifier"
    assert len(mesh_obj.vertex_groups) >= 1, f"{object_id} has no bone weights"

# A marker makes Blender-side assertion failures fail the surrounding shell step,
# because Blender may otherwise return exit code 0 after a Python exception.
marker = scene_path.with_name("armature_verified.ok")
marker.write_text("7 bones; automatic skin weights, non-rigid deformation, 2 seamless cycles, and calibrated bone retargeting verified\\n", encoding="utf-8")
print("TEXT_TO_CINEMA_ARMATURE_OK: skinned rig, deforming joint, seamless motion, calibrated bone retargeting")
