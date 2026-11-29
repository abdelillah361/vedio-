"""Build a validated Text-to-Cinema JSON scene inside Blender.

Run through the CLI:
  blender --background --python blender_bridge/build_scene.py -- scene.json output.blend

This script intentionally interprets a small, explicit JSON vocabulary. It never
executes Python or shell commands from scene data.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector


def arguments_after_separator() -> list[str]:
    if "--" not in sys.argv:
        raise SystemExit("Expected arguments after Blender's -- separator")
    return sys.argv[sys.argv.index("--") + 1:]


def set_vector(obj, property_name: str, values: list[float]) -> None:
    setattr(obj, property_name, tuple(float(value) for value in values))


def y_up_look_at(direction: Vector):
    """Return a Blender rotation whose local -Z tracks forward and local Y is world-up."""
    forward = Vector(direction)
    if forward.length <= 1e-12:
        raise ValueError("Look-at direction must not be zero")
    forward.normalize()
    world_up = Vector((0.0, 1.0, 0.0))
    right = forward.cross(world_up)
    if right.length <= 1e-8:
        world_up = Vector((0.0, 0.0, 1.0))
        right = forward.cross(world_up)
    right.normalize()
    camera_up = right.cross(forward).normalized()
    # Matrix rows are transposed so the basis vectors become local X/Y/Z columns.
    rotation_matrix = Matrix((right, camera_up, -forward)).transposed()
    return rotation_matrix.to_quaternion()


def make_material(name: str, spec: dict):
    material = bpy.data.materials.new(name=name)
    material.diffuse_color = (*[float(v) for v in spec["color"]], 1.0)
    material.use_nodes = True
    principled = material.node_tree.nodes.get("Principled BSDF")
    if principled:
        principled.inputs["Base Color"].default_value = (*spec["color"], 1.0)
        principled.inputs["Metallic"].default_value = float(spec["metallic"])
        principled.inputs["Roughness"].default_value = float(spec["roughness"])
        emission_color = spec.get("emission_color", [0.0, 0.0, 0.0])
        emission_strength = float(spec.get("emission_strength", 0.0))
        emission_socket = principled.inputs.get("Emission Color") or principled.inputs.get("Emission")
        if emission_socket:
            emission_socket.default_value = (*[float(v) for v in emission_color], 1.0)
        strength_socket = principled.inputs.get("Emission Strength")
        if strength_socket:
            strength_socket.default_value = emission_strength
    return material


def create_primitive(spec: dict, asset_dir: Path):
    shape = spec["shape"]
    location = tuple(spec["position"])
    if shape == "glb":
        asset_file = (asset_dir / spec["asset_path"]).resolve()
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=location)
        root = bpy.context.object
        root.name = spec["name"]
        root["text_to_cinema_id"] = spec["id"]
        set_vector(root, "rotation_euler", [math.radians(v) for v in spec["rotation_degrees"]])
        set_vector(root, "scale", spec["scale"])
        bpy.ops.import_scene.gltf(filepath=str(asset_file))
        imported_objects = list(bpy.context.selected_objects)
        for imported in imported_objects:
            imported.parent = root
            imported.matrix_parent_inverse = root.matrix_world.inverted()
        return root
    if shape == "cube":
        bpy.ops.mesh.primitive_cube_add(size=2.0, location=location)
    elif shape == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.0, location=location)
    elif shape == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.0, depth=2.0, location=location)
    elif shape == "plane":
        bpy.ops.mesh.primitive_plane_add(size=2.0, location=location)
    elif shape == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=1.0, radius2=0.0, depth=2.0, location=location)
    elif shape == "torus":
        bpy.ops.mesh.primitive_torus_add(major_segments=48, minor_segments=16, location=location)
    elif shape == "monkey":
        bpy.ops.mesh.primitive_monkey_add(location=location)
    else:
        raise ValueError(f"Unsupported primitive shape: {shape}")

    obj = bpy.context.object
    # Text-to-Cinema uses a Y-up world. Blender primitives are Z-up by default,
    # so rotate their mesh data once (not the object transform) to preserve
    # intuitive animation and user-authored Euler rotations.
    mesh_rotation = {
        "plane": 90,
        "cylinder": 90,
        "cone": 90,
        "torus": 90,
        "monkey": -90,
    }.get(shape)
    if mesh_rotation is not None:
        obj.data.transform(Matrix.Rotation(math.radians(mesh_rotation), 4, "X"))
        obj.data.update()
    obj.name = spec["name"]
    obj["text_to_cinema_id"] = spec["id"]
    set_vector(obj, "rotation_euler", [math.radians(v) for v in spec["rotation_degrees"]])
    set_vector(obj, "scale", spec["scale"])
    obj.data.materials.append(make_material(f"{spec['name']} Material", spec["material"]))
    return obj


def create_camera(spec: dict):
    bpy.ops.object.camera_add(location=tuple(spec["position"]))
    camera = bpy.context.object
    camera.name = "TTC Camera"
    target = Vector(spec["look_at"])
    direction = target - camera.location
    camera.rotation_euler = y_up_look_at(direction).to_euler()
    camera.data.type = "PERSP"
    camera.data.lens = float(spec["focal_length_mm"])
    depth = spec.get("depth_of_field")
    if depth:
        camera.data.dof.use_dof = True
        camera.data.dof.focus_distance = float(depth["focus_distance"])
        camera.data.dof.aperture_fstop = float(depth.get("f_stop", 2.8))
    bpy.context.scene.camera = camera
    return camera


def create_light(index: int, spec: dict):
    light_type = spec["type"].upper()
    if light_type == "AREA":
        data = bpy.data.lights.new(name=f"TTC Light {index}", type="AREA")
    elif light_type == "POINT":
        data = bpy.data.lights.new(name=f"TTC Light {index}", type="POINT")
    elif light_type == "SUN":
        data = bpy.data.lights.new(name=f"TTC Light {index}", type="SUN")
    else:
        raise ValueError(f"Unsupported light type: {spec['type']}")
    data.energy = float(spec["energy"])
    data.color = tuple(float(v) for v in spec["color"])
    if light_type == "AREA" and "size" in spec:
        data.shape = "DISK"
        data.size = float(spec["size"])
    obj = bpy.data.objects.new(data.name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = tuple(spec["position"])
    if "target" in spec:
        direction = Vector(spec["target"]) - obj.location
        if direction.length > 0:
            obj.rotation_euler = y_up_look_at(direction).to_euler()
    return obj


def _set_keyframe_interpolation(animation_owner, data_path: str, mode: str) -> None:
    """Apply interpolation only to the requested property curve."""
    if not animation_owner.animation_data or not animation_owner.animation_data.action:
        return
    animation = animation_owner.animation_data.action
    curve_groups = []
    if hasattr(animation, "fcurves"):
        curve_groups.append(animation.fcurves)
    else:
        # Blender 5.x uses layered Actions and Channelbags.
        for layer in animation.layers:
            for strip in layer.strips:
                for slot in animation.slots:
                    channelbag = strip.channelbag(slot)
                    if channelbag:
                        curve_groups.append(channelbag.fcurves)
    for curves in curve_groups:
        for curve in curves:
            if curve.data_path != data_path:
                continue
            for key in curve.keyframe_points:
                if mode == "linear":
                    key.interpolation = "LINEAR"
                else:
                    key.interpolation = "SINE"
                    key.easing = {
                        "ease_in": "EASE_IN",
                        "ease_out": "EASE_OUT",
                        "ease_in_out": "EASE_IN_OUT",
                    }[mode]


def animate_object(obj, action: dict, fps: int):
    start_frame = round(float(action["start_seconds"]) * fps) + 1
    end_frame = round(float(action["end_seconds"]) * fps) + 1
    action_type = action["type"]
    property_name = {
        "move": "location",
        "rotate": "rotation_euler",
        "scale": "scale",
    }[action_type]
    start_values = action["from"]
    end_values = action["to"]
    if action_type == "rotate":
        if hasattr(obj, "rotation_mode"):
            obj.rotation_mode = "XYZ"
        start_values = [math.radians(v) for v in start_values]
        end_values = [math.radians(v) for v in end_values]
    set_vector(obj, property_name, start_values)
    obj.keyframe_insert(data_path=property_name, frame=start_frame)
    set_vector(obj, property_name, end_values)
    obj.keyframe_insert(data_path=property_name, frame=end_frame)

    animation_owner = obj if hasattr(obj, "animation_data") else obj.id_data
    data_path = obj.path_from_id(property_name) if hasattr(obj, "path_from_id") else property_name
    _set_keyframe_interpolation(animation_owner, data_path, action["interpolation"])


def apply_motion_instances(motion_clips: list[dict], motion_instances: list[dict],
                           armatures_by_id: dict, fps: int) -> None:
    """Bake reusable clip tracks onto Blender pose bones at their instance times."""
    clips_by_id = {clip["id"]: clip for clip in motion_clips}
    property_names = {
        "move": "location",
        "rotate": "rotation_euler",
        "scale": "scale",
    }
    for instance in motion_instances:
        clip = clips_by_id[instance["clip_id"]]
        rig = armatures_by_id[instance["rig_id"]]
        start_seconds = float(instance["start_seconds"])
        speed = float(instance.get("speed", 1.0))
        repeat_count = int(instance.get("repeat_count", 1))
        clip_duration = float(clip["duration_seconds"])
        interpolation = clip.get("interpolation", "linear")
        bone_map = instance.get("bone_map", {})
        rotation_offsets = instance.get("rotation_offsets_degrees", {})
        for track in clip["tracks"]:
            target_bone_id = bone_map.get(track["bone_id"], track["bone_id"])
            bone = rig.pose.bones[target_bone_id]
            action_type = track["type"]
            property_name = property_names[action_type]
            if action_type == "rotate":
                bone.rotation_mode = "XYZ"
            for repeat_index in range(repeat_count):
                cycle_offset = repeat_index * clip_duration
                for keyframe in track["keyframes"]:
                    elapsed = (cycle_offset + float(keyframe["time_seconds"])) / speed
                    frame = round((start_seconds + elapsed) * fps) + 1
                    values = keyframe["value"]
                    if action_type == "rotate":
                        source_rotation = Euler(
                            tuple(math.radians(float(value)) for value in values),
                            "XYZ",
                        )
                        offset_values = rotation_offsets.get(track["bone_id"], (0.0, 0.0, 0.0))
                        offset_rotation = Euler(
                            tuple(math.radians(float(value)) for value in offset_values),
                            "XYZ",
                        )
                        # Compose the calibration offset as a quaternion to avoid
                        # fragile component-wise Euler addition near gimbal angles.
                        target_rotation = (
                            offset_rotation.to_quaternion()
                            @ source_rotation.to_quaternion()
                        ).to_euler("XYZ")
                        values = [target_rotation.x, target_rotation.y, target_rotation.z]
                    set_vector(bone, property_name, values)
                    bone.keyframe_insert(data_path=property_name, frame=frame)
            _set_keyframe_interpolation(
                bone.id_data,
                bone.path_from_id(property_name),
                interpolation,
            )


def create_armature(spec: dict):
    bpy.ops.object.armature_add(enter_editmode=True, location=(0, 0, 0))
    rig = bpy.context.object
    rig.name = spec["name"]
    rig["text_to_cinema_id"] = spec["id"]
    rig.data.name = f"{spec['name']} Data"
    edit_bones = {}
    for bone_spec in spec["bones"]:
        bone = rig.data.edit_bones.new(bone_spec["id"])
        bone.head = tuple(float(v) for v in bone_spec["head"])
        bone.tail = tuple(float(v) for v in bone_spec["tail"])
        edit_bones[bone_spec["id"]] = bone
    for bone_spec in spec["bones"]:
        parent_id = bone_spec.get("parent_id")
        if parent_id:
            edit_bones[bone_spec["id"]].parent = edit_bones[parent_id]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig



def _segment_distance_squared(point: Vector, start: Vector, end: Vector) -> float:
    direction = end - start
    length_squared = direction.length_squared
    if length_squared <= 1e-12:
        return (point - start).length_squared
    factor = max(0.0, min(1.0, (point - start).dot(direction) / length_squared))
    closest = start + factor * direction
    return (point - closest).length_squared


def _mesh_objects(root):
    """Return every mesh object in an object hierarchy, including the root."""
    if root.type == "MESH":
        yield root
    for child in root.children_recursive:
        if child.type == "MESH":
            yield child


def apply_automatic_skin(root, rig, skin_spec: dict) -> int:
    """Create normalized distance-based vertex weights and an Armature modifier.

    Every mesh vertex is weighted to its nearest bones by distance to each bone
    segment. This is deterministic automatic weighting, not a substitute for
    artist-authored weights on demanding character topology.
    """
    bones = [bone for bone in rig.data.bones if bone.use_deform]
    if not bones:
        raise ValueError(f"Armature '{rig.name}' has no deform bones")
    max_influences = int(skin_spec.get("max_influences", 4))
    falloff = float(skin_spec.get("falloff", 2.0))
    bone_segments = [
        (bone.name, bone.head_local.copy(), bone.tail_local.copy())
        for bone in bones
    ]
    world_to_rig = rig.matrix_world.inverted()
    mesh_objects = list(_mesh_objects(root))
    if not mesh_objects:
        raise ValueError(f"Object '{root.name}' has no mesh geometry to skin")

    weighted_vertices = 0
    for mesh_obj in mesh_objects:
        if mesh_obj.type != "MESH" or not mesh_obj.data.vertices:
            continue
        assignments = {name: ([], []) for name, _, _ in bone_segments}
        for vertex in mesh_obj.data.vertices:
            world_position = mesh_obj.matrix_world @ vertex.co
            rig_position = world_to_rig @ world_position
            scored = []
            for bone_name, head, tail in bone_segments:
                distance_squared = _segment_distance_squared(rig_position, head, tail)
                score = 1.0 / ((distance_squared + 1e-8) ** (falloff / 2.0))
                scored.append((score, bone_name))
            scored.sort(reverse=True)
            selected = scored[:max_influences]
            total = sum(score for score, _ in selected)
            if total <= 0:
                raise RuntimeError(f"Could not calculate skin weights for '{mesh_obj.name}'")
            for score, bone_name in selected:
                indices, weights = assignments[bone_name]
                indices.append(vertex.index)
                weights.append(score / total)
            weighted_vertices += 1

        for bone_name, (indices, weights) in assignments.items():
            if not indices:
                continue
            existing = mesh_obj.vertex_groups.get(bone_name)
            if existing:
                mesh_obj.vertex_groups.remove(existing)
            group = mesh_obj.vertex_groups.new(name=bone_name)
            for vertex_index, weight in zip(indices, weights):
                group.add([vertex_index], float(weight), "REPLACE")

        modifier = mesh_obj.modifiers.new(name="TTC Armature Deform", type="ARMATURE")
        modifier.object = rig
        modifier.use_vertex_groups = True
        modifier.use_deform_preserve_volume = True
        mesh_obj["text_to_cinema_skin_rig"] = rig.name
        mesh_obj["text_to_cinema_skin_method"] = "nearest_bone_segments"
    return weighted_vertices


def build(document: dict, output_path: Path, *, preview: bool = False, asset_dir: Path | None = None):
    scene = bpy.context.scene
    # Start from a clean scene so repeated builds are deterministic.
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    fps = int(document["scene"]["fps"])
    duration = float(document["scene"]["duration_seconds"])
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = max(1, round(duration * fps) + 1)
    # Preview mode is intentionally small for CPU-only environments.
    scene.render.resolution_x = 320 if preview else 960
    scene.render.resolution_y = 180 if preview else 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    # Cycles CPU is reliable on headless CI runners without a physical GPU.
    # Preview renders use fewer samples; final renders use a cleaner default.
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32 if preview else 64
    scene.cycles.use_denoising = True
    scene.render.image_settings.color_mode = "RGB"
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    world = scene.world or bpy.data.worlds.new("TTC World")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (
            *[float(v) for v in document["environment"]["background"]], 1.0
        )
        background.inputs["Strength"].default_value = float(
            document["environment"].get("world_strength", 0.35)
        )

    camera = create_camera(document["camera"])
    objects_by_id = {"camera": camera}
    asset_dir = asset_dir or Path.cwd()
    for spec in document["objects"]:
        objects_by_id[spec["id"]] = create_primitive(spec, asset_dir)
    # Link assembled parts after creation so object order is unrestricted.
    # Preserve world transforms when assigning each parent.
    for spec in document["objects"]:
        parent_id = spec.get("parent_id")
        if parent_id:
            child = objects_by_id[spec["id"]]
            parent = objects_by_id[parent_id]
            child.parent = parent
            child.matrix_parent_inverse = parent.matrix_world.inverted()
    armatures_by_id = {}
    for rig_spec in document.get("armatures", []):
        armatures_by_id[rig_spec["id"]] = create_armature(rig_spec)
    # Parent rigs to scene objects when requested, preserving their world transform.
    for rig_spec in document.get("armatures", []):
        parent_id = rig_spec.get("parent_id")
        if parent_id:
            rig = armatures_by_id[rig_spec["id"]]
            world_matrix = rig.matrix_world.copy()
            rig.parent = objects_by_id[parent_id]
            rig.matrix_world = world_matrix
    # Automatic vertex weighting deforms mesh geometry with the armature.
    for object_spec in document["objects"]:
        skin_spec = object_spec.get("skin")
        if skin_spec:
            rig = armatures_by_id[skin_spec["armature_id"]]
            apply_automatic_skin(objects_by_id[object_spec["id"]], rig, skin_spec)
    # Rigid bone attachments preserve the object's initial world transform.
    for object_spec in document["objects"]:
        target = object_spec.get("attach_to")
        if target:
            rig_id, bone_id = target.split(".", 1)
            obj = objects_by_id[object_spec["id"]]
            rig = armatures_by_id[rig_id]
            world_matrix = obj.matrix_world.copy()
            obj.parent = rig
            obj.parent_type = "BONE"
            obj.parent_bone = bone_id
            obj.matrix_world = world_matrix
    camera_target_id = document["camera"].get("target_id")
    if camera_target_id:
        tracking = camera.constraints.new(type="TRACK_TO")
        tracking.target = objects_by_id[camera_target_id]
        tracking.track_axis = "TRACK_NEGATIVE_Z"
        tracking.up_axis = "UP_Y"
    for index, spec in enumerate(document["lighting"], start=1):
        create_light(index, spec)
    for action in document["actions"]:
        target = action["target"]
        if "." in target and target.split(".", 1)[0] in armatures_by_id:
            rig_id, bone_id = target.split(".", 1)
            animate_object(armatures_by_id[rig_id].pose.bones[bone_id], action, fps)
        else:
            animate_object(objects_by_id[target], action, fps)
    apply_motion_instances(
        document.get("motion_clips", []),
        document.get("motion_instances", []),
        armatures_by_id,
        fps,
    )

    scene.frame_set(1)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output_path))
    return scene


def main():
    args = arguments_after_separator()
    if len(args) not in (2, 3):
        raise SystemExit("Usage: blender_bridge.py -- scene.json output_path [build|render]")
    scene_file, output_file = map(Path, args[:2])
    mode = args[2] if len(args) == 3 else "build"
    if mode not in {"build", "render", "render-preview"}:
        raise SystemExit("Mode must be 'build', 'render', or 'render-preview'")
    with scene_file.open("r", encoding="utf-8") as handle:
        document = json.load(handle)
    preview = mode == "render-preview"
    scene = build(
        document,
        output_file if mode == "build" else output_file.with_suffix(".blend"),
        preview=preview,
        asset_dir=scene_file.resolve().parent,
    )
    if mode in {"render", "render-preview"}:
        output_file.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(output_file.with_suffix(""))
        scene.render.image_settings.media_type = "VIDEO"
        scene.render.image_settings.file_format = "FFMPEG"
        scene.render.ffmpeg.format = "MPEG4"
        scene.render.ffmpeg.codec = "H264"
        scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
        scene.render.ffmpeg.ffmpeg_preset = "GOOD"
        bpy.ops.render.render(animation=True)
        # Blender's animation renderer appends the frame range to the output
        # basename. Normalize it to the exact filename requested by the CLI.
        generated = Path(
            f"{scene.render.filepath}{scene.frame_start:04d}-{scene.frame_end:04d}.mp4"
        )
        if generated.is_file() and generated != output_file:
            generated.replace(output_file)
        if not output_file.is_file() or output_file.stat().st_size == 0:
            raise RuntimeError(f"Blender did not create a non-empty MP4: {output_file}")
        print(f"TEXT_TO_CINEMA_RENDER_OK: {output_file}")
    else:
        print(f"TEXT_TO_CINEMA_BUILD_OK: {output_file}")


if __name__ == "__main__":
    main()
