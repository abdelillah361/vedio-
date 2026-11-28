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
from mathutils import Vector


def arguments_after_separator() -> list[str]:
    if "--" not in sys.argv:
        raise SystemExit("Expected arguments after Blender's -- separator")
    return sys.argv[sys.argv.index("--") + 1:]


def set_vector(obj, property_name: str, values: list[float]) -> None:
    setattr(obj, property_name, tuple(float(value) for value in values))


def make_material(name: str, spec: dict):
    material = bpy.data.materials.new(name=name)
    material.diffuse_color = (*[float(v) for v in spec["color"]], 1.0)
    material.use_nodes = True
    principled = material.node_tree.nodes.get("Principled BSDF")
    if principled:
        principled.inputs["Base Color"].default_value = (*spec["color"], 1.0)
        principled.inputs["Metallic"].default_value = float(spec["metallic"])
        principled.inputs["Roughness"].default_value = float(spec["roughness"])
    return material


def create_primitive(spec: dict):
    shape = spec["shape"]
    location = tuple(spec["position"])
    if shape == "cube":
        bpy.ops.mesh.primitive_cube_add(size=2.0, location=location)
    elif shape == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.0, location=location)
    elif shape == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.0, depth=2.0, location=location)
    elif shape == "plane":
        bpy.ops.mesh.primitive_plane_add(size=2.0, location=location)
    else:
        raise ValueError(f"Unsupported primitive shape: {shape}")

    obj = bpy.context.object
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
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "PERSP"
    camera.data.lens = float(spec["focal_length_mm"])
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
            obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return obj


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
        start_values = [math.radians(v) for v in start_values]
        end_values = [math.radians(v) for v in end_values]
    set_vector(obj, property_name, start_values)
    obj.keyframe_insert(data_path=property_name, frame=start_frame)
    set_vector(obj, property_name, end_values)
    obj.keyframe_insert(data_path=property_name, frame=end_frame)

    mode = action["interpolation"]
    if obj.animation_data and obj.animation_data.action:
        for curve in obj.animation_data.action.fcurves:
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


def build(document: dict, output_path: Path):
    scene = bpy.context.scene
    # Start from a clean scene so repeated builds are deterministic.
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    fps = int(document["scene"]["fps"])
    duration = float(document["scene"]["duration_seconds"])
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = max(1, round(duration * fps))
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.world.color = tuple(float(v) for v in document["environment"]["background"])

    create_camera(document["camera"])
    objects_by_id = {}
    for spec in document["objects"]:
        objects_by_id[spec["id"]] = create_primitive(spec)
    for index, spec in enumerate(document["lighting"], start=1):
        create_light(index, spec)
    for action in document["actions"]:
        animate_object(objects_by_id[action["target"]], action, fps)

    scene.frame_set(1)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output_path))


def main():
    args = arguments_after_separator()
    if len(args) != 2:
        raise SystemExit("Usage: build_scene.py -- scene.json output.blend")
    scene_file, output_file = map(Path, args)
    with scene_file.open("r", encoding="utf-8") as handle:
        document = json.load(handle)
    build(document, output_file)
    print(f"TEXT_TO_CINEMA_BUILD_OK: {output_file}")


if __name__ == "__main__":
    main()
