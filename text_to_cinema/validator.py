"""Validation for Text-to-Cinema v0.1 scene documents.

This module uses only the Python standard library. It validates data; it never
executes code supplied by a scene document.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

VECTOR_LENGTH = 3
OBJECT_SHAPES = {"cube", "sphere", "cylinder", "plane", "cone", "torus", "monkey", "glb"}
ACTION_TYPES = {"move", "rotate", "scale"}
INTERPOLATIONS = {"linear", "ease_in", "ease_out", "ease_in_out"}
LIGHT_TYPES = {"area", "point", "sun"}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _vector(value: Any, path: str, errors: list[str], *, positive: bool = False,
            unit_interval: bool = False) -> None:
    if not isinstance(value, list) or len(value) != VECTOR_LENGTH:
        errors.append(f"{path}: must be an array of exactly 3 numbers")
        return
    for index, component in enumerate(value):
        if not _is_number(component):
            errors.append(f"{path}[{index}]: must be a finite number")
        elif positive and component <= 0:
            errors.append(f"{path}[{index}]: must be greater than 0")
        elif unit_interval and not 0 <= component <= 1:
            errors.append(f"{path}[{index}]: must be between 0 and 1")


def _required_mapping(value: Any, path: str, errors: list[str]) -> bool:
    if not isinstance(value, dict):
        errors.append(f"{path}: must be an object")
        return False
    return True


def validate_scene(data: Any) -> list[str]:
    """Return a list of human-readable validation errors; empty means valid."""
    errors: list[str] = []
    if not _required_mapping(data, "$", errors):
        return errors

    required_root = {"version", "scene", "environment", "camera", "objects", "actions", "lighting"}
    missing = required_root - data.keys()
    for key in sorted(missing):
        errors.append(f"{key}: required field is missing")
    if missing:
        return errors

    if data["version"] != "0.1":
        errors.append("version: only version '0.1' is supported")

    scene = data["scene"]
    if _required_mapping(scene, "scene", errors):
        title = scene.get("title")
        if not isinstance(title, str) or not title.strip():
            errors.append("scene.title: must be a non-empty string")
        duration = scene.get("duration_seconds")
        if not _is_number(duration) or duration <= 0:
            errors.append("scene.duration_seconds: must be a finite number greater than 0")
            duration = None
        fps = scene.get("fps")
        if not isinstance(fps, int) or isinstance(fps, bool) or not 1 <= fps <= 120:
            errors.append("scene.fps: must be an integer from 1 to 120")

    environment = data["environment"]
    if _required_mapping(environment, "environment", errors):
        _vector(environment.get("background"), "environment.background", errors, unit_interval=True)
        if "world_strength" in environment:
            strength = environment["world_strength"]
            if not _is_number(strength) or strength < 0 or strength > 10:
                errors.append("environment.world_strength: must be between 0 and 10")

    camera = data["camera"]
    if _required_mapping(camera, "camera", errors):
        if camera.get("type") != "perspective":
            errors.append("camera.type: only 'perspective' is supported in v0.1")
        _vector(camera.get("position"), "camera.position", errors)
        _vector(camera.get("look_at"), "camera.look_at", errors)
        focal = camera.get("focal_length_mm")
        if not _is_number(focal) or not 1 <= focal <= 300:
            errors.append("camera.focal_length_mm: must be between 1 and 300")
        depth = camera.get("depth_of_field")
        if depth is not None:
            if _required_mapping(depth, "camera.depth_of_field", errors):
                distance = depth.get("focus_distance")
                if not _is_number(distance) or distance <= 0:
                    errors.append("camera.depth_of_field.focus_distance: must be greater than 0")
                f_stop = depth.get("f_stop", 2.8)
                if not _is_number(f_stop) or not 0.1 <= f_stop <= 128:
                    errors.append("camera.depth_of_field.f_stop: must be between 0.1 and 128")

    objects = data["objects"]
    object_ids: set[str] = set()
    if not isinstance(objects, list):
        errors.append("objects: must be an array")
        objects = []
    for index, obj in enumerate(objects):
        path = f"objects[{index}]"
        if not _required_mapping(obj, path, errors):
            continue
        object_id = obj.get("id")
        if not isinstance(object_id, str) or not object_id.strip():
            errors.append(f"{path}.id: must be a non-empty string")
        elif object_id in object_ids:
            errors.append(f"{path}.id: duplicate object id '{object_id}'")
        else:
            object_ids.add(object_id)
        if obj.get("type") != "primitive":
            errors.append(f"{path}.type: only 'primitive' is supported in v0.1")
        shape = obj.get("shape")
        if shape not in OBJECT_SHAPES:
            errors.append(f"{path}.shape: must be one of {', '.join(sorted(OBJECT_SHAPES))}")
        if shape == "glb":
            asset_path = obj.get("asset_path")
            if not isinstance(asset_path, str) or not asset_path.strip():
                errors.append(f"{path}.asset_path: required for glb objects")
        elif "asset_path" in obj:
            errors.append(f"{path}.asset_path: only supported for glb objects")
        if not isinstance(obj.get("name"), str) or not obj.get("name", "").strip():
            errors.append(f"{path}.name: must be a non-empty string")
        _vector(obj.get("position"), f"{path}.position", errors)
        _vector(obj.get("rotation_degrees"), f"{path}.rotation_degrees", errors)
        _vector(obj.get("scale"), f"{path}.scale", errors, positive=True)
        material = obj.get("material")
        if _required_mapping(material, f"{path}.material", errors):
            _vector(material.get("color"), f"{path}.material.color", errors, unit_interval=True)
            for field in ("metallic", "roughness"):
                number = material.get(field)
                if not _is_number(number) or not 0 <= number <= 1:
                    errors.append(f"{path}.material.{field}: must be between 0 and 1")
            if "emission_color" in material:
                _vector(material["emission_color"], f"{path}.material.emission_color", errors, unit_interval=True)
            if "emission_strength" in material:
                strength = material["emission_strength"]
                if not _is_number(strength) or not 0 <= strength <= 100:
                    errors.append(f"{path}.material.emission_strength: must be between 0 and 100")

    if isinstance(camera, dict) and "target_id" in camera:
        target_id = camera["target_id"]
        if not isinstance(target_id, str) or target_id not in object_ids:
            errors.append("camera.target_id: must reference an existing object id")

    parent_map: dict[str, str] = {}
    for index, obj in enumerate(objects):
        if not isinstance(obj, dict):
            continue
        parent_id = obj.get("parent_id")
        object_id = obj.get("id")
        if parent_id is None:
            continue
        if not isinstance(parent_id, str) or not parent_id.strip():
            errors.append(f"objects[{index}].parent_id: must be a non-empty object id")
        elif parent_id not in object_ids:
            errors.append(f"objects[{index}].parent_id: must reference an existing object id")
        elif parent_id == object_id:
            errors.append(f"objects[{index}].parent_id: an object cannot parent itself")
        elif isinstance(object_id, str):
            parent_map[object_id] = parent_id

    for object_id in parent_map:
        visited: set[str] = set()
        current = object_id
        while current in parent_map:
            if current in visited:
                errors.append(f"objects: parent hierarchy contains a cycle involving '{current}'")
                break
            visited.add(current)
            current = parent_map[current]

    armatures = data.get("armatures", [])
    armature_bones: dict[str, set[str]] = {}
    armature_ids: set[str] = set()
    if not isinstance(armatures, list):
        errors.append("armatures: must be an array")
        armatures = []
    for ri, rig in enumerate(armatures):
        rp = f"armatures[{ri}]"
        if not _required_mapping(rig, rp, errors):
            continue
        rid = rig.get("id")
        if not isinstance(rid, str) or not rid.strip():
            errors.append(f"{rp}.id: must be a non-empty string")
            continue
        if rid in armature_ids or rid in object_ids or rid == "camera":
            errors.append(f"{rp}.id: duplicate scene id '{rid}'")
        armature_ids.add(rid)
        if not isinstance(rig.get("name"), str) or not rig.get("name", "").strip():
            errors.append(f"{rp}.name: must be a non-empty string")
        if "parent_id" in rig:
            parent_id = rig.get("parent_id")
            if not isinstance(parent_id, str) or parent_id not in object_ids:
                errors.append(f"{rp}.parent_id: must reference an existing scene object id")
        bones = rig.get("bones")
        if not isinstance(bones, list) or not bones:
            errors.append(f"{rp}.bones: must be a non-empty array")
            continue
        ids: set[str] = set()
        parents: dict[str, str] = {}
        armature_bones[rid] = ids
        for bi, bone in enumerate(bones):
            bp = f"{rp}.bones[{bi}]"
            if not _required_mapping(bone, bp, errors):
                continue
            bid = bone.get("id")
            if not isinstance(bid, str) or not bid.strip():
                errors.append(f"{bp}.id: must be a non-empty string")
            elif bid in ids:
                errors.append(f"{bp}.id: duplicate bone id '{bid}'")
            else:
                ids.add(bid)
            _vector(bone.get("head"), f"{bp}.head", errors)
            _vector(bone.get("tail"), f"{bp}.tail", errors)
            head, tail = bone.get("head"), bone.get("tail")
            if (isinstance(head, list) and isinstance(tail, list) and len(head) == 3 and len(tail) == 3
                    and all(_is_number(x) for x in head + tail)
                    and sum((head[i] - tail[i]) ** 2 for i in range(3)) <= 1e-12):
                errors.append(f"{bp}: head and tail must not be identical")
            parent = bone.get("parent_id")
            if parent is not None and isinstance(bid, str):
                if not isinstance(parent, str) or not parent.strip():
                    errors.append(f"{bp}.parent_id: must be a non-empty bone id")
                else:
                    parents[bid] = parent
        for bid, parent in parents.items():
            if parent not in ids:
                errors.append(f"{rp}.bones: parent '{parent}' does not exist")
            visited: set[str] = set()
            current = bid
            while current in parents:
                if current in visited:
                    errors.append(f"{rp}.bones: parent hierarchy contains a cycle involving '{current}'")
                    break
                visited.add(current)
                current = parents[current]

    # Validate optional automatic mesh skinning against an existing rig.
    for index, obj in enumerate(objects):
        if not isinstance(obj, dict) or "skin" not in obj:
            continue
        path = f"objects[{index}].skin"
        skin = obj.get("skin")
        if not _required_mapping(skin, path, errors):
            continue
        armature_id = skin.get("armature_id")
        if not isinstance(armature_id, str) or armature_id not in armature_bones:
            errors.append(f"{path}.armature_id: must reference an existing armature id")
        max_influences = skin.get("max_influences", 4)
        if not isinstance(max_influences, int) or isinstance(max_influences, bool) or not 1 <= max_influences <= 8:
            errors.append(f"{path}.max_influences: must be an integer from 1 to 8")
        falloff = skin.get("falloff", 2.0)
        if not _is_number(falloff) or not 0.1 <= falloff <= 8:
            errors.append(f"{path}.falloff: must be between 0.1 and 8")
        if obj.get("attach_to") is not None:
            errors.append(f"{path}: cannot be combined with attach_to")
        if obj.get("parent_id") is not None:
            errors.append(f"{path}: cannot be combined with parent_id")
        if isinstance(armature_id, str):
            rig_spec = next((rig for rig in armatures if isinstance(rig, dict) and rig.get("id") == armature_id), None)
            if rig_spec and rig_spec.get("parent_id") == obj.get("id"):
                errors.append(f"{path}: the armature cannot be parented to the mesh it deforms")

    # Validate optional rigid object-to-bone attachments.
    for index, obj in enumerate(objects):
        if not isinstance(obj, dict) or "attach_to" not in obj:
            continue
        target = obj.get("attach_to")
        parts = target.split(".", 1) if isinstance(target, str) else []
        if len(parts) != 2 or parts[0] not in armature_bones or parts[1] not in armature_bones.get(parts[0], set()):
            errors.append(f"objects[{index}].attach_to: must reference an existing armature bone as rig_id.bone_id")
        if obj.get("parent_id") is not None:
            errors.append(f"objects[{index}].attach_to: cannot be combined with parent_id")

    actions = data["actions"]
    if not isinstance(actions, list):
        errors.append("actions: must be an array")
        actions = []
    for index, action in enumerate(actions):
        path = f"actions[{index}]"
        if not _required_mapping(action, path, errors):
            continue
        target = action.get("target")
        bone_target = target.split(".", 1) if isinstance(target, str) and "." in target else None
        is_bone_target = bool(bone_target and bone_target[0] in armature_bones
                              and bone_target[1] in armature_bones[bone_target[0]])
        if not isinstance(target, str) or (target != "camera" and target not in object_ids and not is_bone_target):
            errors.append(f"{path}.target: must reference an object, camera, or armature bone as rig_id.bone_id")
        if target == "camera" and action.get("type") == "scale":
            errors.append(f"{path}.type: camera scale actions are not supported")
        if is_bone_target and action.get("type") not in ACTION_TYPES:
            errors.append(f"{path}.type: armature bone actions support move, rotate, and scale")
        if action.get("type") not in ACTION_TYPES:
            errors.append(f"{path}.type: must be one of {', '.join(sorted(ACTION_TYPES))}")
        start, end = action.get("start_seconds"), action.get("end_seconds")
        valid_start = _is_number(start) and start >= 0
        valid_end = _is_number(end) and end >= 0
        if not valid_start:
            errors.append(f"{path}.start_seconds: must be a finite number >= 0")
        if not valid_end:
            errors.append(f"{path}.end_seconds: must be a finite number >= 0")
        if valid_start and valid_end and end <= start:
            errors.append(f"{path}.end_seconds: must be greater than start_seconds")
        if valid_end and isinstance(scene, dict):
            duration = scene.get("duration_seconds")
            if _is_number(duration) and end > duration:
                errors.append(f"{path}.end_seconds: cannot exceed scene.duration_seconds")
        _vector(action.get("from"), f"{path}.from", errors)
        _vector(action.get("to"), f"{path}.to", errors)
        if action.get("interpolation") not in INTERPOLATIONS:
            errors.append(f"{path}.interpolation: must be one of {', '.join(sorted(INTERPOLATIONS))}")

    # Validate reusable, data-only motion clips and their armature instances.
    motion_clips = data.get("motion_clips", [])
    motion_clip_map: dict[str, dict[str, Any]] = {}
    if not isinstance(motion_clips, list):
        errors.append("motion_clips: must be an array")
        motion_clips = []
    for ci, clip in enumerate(motion_clips):
        cp = f"motion_clips[{ci}]"
        if not _required_mapping(clip, cp, errors):
            continue
        clip_id = clip.get("id")
        if not isinstance(clip_id, str) or not clip_id.strip():
            errors.append(f"{cp}.id: must be a non-empty string")
        elif clip_id in motion_clip_map:
            errors.append(f"{cp}.id: duplicate motion clip id '{clip_id}'")
        else:
            motion_clip_map[clip_id] = clip

        clip_duration = clip.get("duration_seconds")
        valid_duration = _is_number(clip_duration) and 0 < clip_duration <= 300
        if not valid_duration:
            errors.append(f"{cp}.duration_seconds: must be between 0 and 300 seconds")
        interpolation = clip.get("interpolation", "linear")
        if interpolation not in INTERPOLATIONS:
            errors.append(f"{cp}.interpolation: must be one of {', '.join(sorted(INTERPOLATIONS))}")

        tracks = clip.get("tracks")
        if not isinstance(tracks, list) or not tracks:
            errors.append(f"{cp}.tracks: must be a non-empty array")
            continue
        if len(tracks) > 128:
            errors.append(f"{cp}.tracks: cannot contain more than 128 tracks")
        for ti, track in enumerate(tracks):
            tp = f"{cp}.tracks[{ti}]"
            if not _required_mapping(track, tp, errors):
                continue
            bone_id = track.get("bone_id")
            if not isinstance(bone_id, str) or not bone_id.strip():
                errors.append(f"{tp}.bone_id: must be a non-empty bone id")
            if track.get("type") not in ACTION_TYPES:
                errors.append(f"{tp}.type: must be one of {', '.join(sorted(ACTION_TYPES))}")
            keyframes = track.get("keyframes")
            if not isinstance(keyframes, list) or len(keyframes) < 2:
                errors.append(f"{tp}.keyframes: must contain at least 2 keyframes")
                continue
            if len(keyframes) > 1000:
                errors.append(f"{tp}.keyframes: cannot contain more than 1000 keyframes")
            previous_time = None
            first_value = None
            last_value = None
            for ki, keyframe in enumerate(keyframes):
                kp = f"{tp}.keyframes[{ki}]"
                if not _required_mapping(keyframe, kp, errors):
                    continue
                key_time = keyframe.get("time_seconds")
                valid_time = _is_number(key_time) and key_time >= 0
                if not valid_time:
                    errors.append(f"{kp}.time_seconds: must be a finite number >= 0")
                elif valid_duration and key_time > clip_duration + 1e-8:
                    errors.append(f"{kp}.time_seconds: cannot exceed clip duration")
                elif previous_time is not None and key_time <= previous_time:
                    errors.append(f"{kp}.time_seconds: keyframes must be in strictly increasing order")
                if valid_time:
                    previous_time = key_time
                value = keyframe.get("value")
                _vector(value, f"{kp}.value", errors)
                if isinstance(value, list) and len(value) == VECTOR_LENGTH and all(_is_number(x) for x in value):
                    if ki == 0:
                        first_value = value
                    if ki == len(keyframes) - 1:
                        last_value = value
            first_time = keyframes[0].get("time_seconds") if isinstance(keyframes[0], dict) else None
            last_time = keyframes[-1].get("time_seconds") if isinstance(keyframes[-1], dict) else None
            if _is_number(first_time) and abs(first_time) > 1e-8:
                errors.append(f"{tp}.keyframes: first keyframe must start at 0 seconds")
            if valid_duration and _is_number(last_time) and abs(last_time - clip_duration) > 1e-8:
                errors.append(f"{tp}.keyframes: last keyframe must end at clip duration")

    motion_instances = data.get("motion_instances", [])
    if not isinstance(motion_instances, list):
        errors.append("motion_instances: must be an array")
        motion_instances = []
    instance_ids: set[str] = set()
    scene_duration = scene.get("duration_seconds") if isinstance(scene, dict) else None
    for ii, instance in enumerate(motion_instances):
        ip = f"motion_instances[{ii}]"
        if not _required_mapping(instance, ip, errors):
            continue
        instance_id = instance.get("id")
        if not isinstance(instance_id, str) or not instance_id.strip():
            errors.append(f"{ip}.id: must be a non-empty string")
        elif instance_id in instance_ids:
            errors.append(f"{ip}.id: duplicate motion instance id '{instance_id}'")
        else:
            instance_ids.add(instance_id)

        clip_id = instance.get("clip_id")
        clip = motion_clip_map.get(clip_id) if isinstance(clip_id, str) else None
        if clip is None:
            errors.append(f"{ip}.clip_id: must reference an existing motion clip")
        rig_id = instance.get("rig_id")
        if not isinstance(rig_id, str) or rig_id not in armature_bones:
            errors.append(f"{ip}.rig_id: must reference an existing armature id")
        start = instance.get("start_seconds")
        speed = instance.get("speed", 1.0)
        repeat_count = instance.get("repeat_count", 1)
        valid_start = _is_number(start) and start >= 0
        valid_speed = _is_number(speed) and 0.1 <= speed <= 4
        valid_repeat = isinstance(repeat_count, int) and not isinstance(repeat_count, bool) and 1 <= repeat_count <= 100
        if not valid_start:
            errors.append(f"{ip}.start_seconds: must be a finite number >= 0")
        if not valid_speed:
            errors.append(f"{ip}.speed: must be between 0.1 and 4")
        if not valid_repeat:
            errors.append(f"{ip}.repeat_count: must be an integer from 1 to 100")
        if clip is not None and valid_start and valid_speed and valid_repeat:
            clip_duration = clip.get("duration_seconds")
            if _is_number(clip_duration) and isinstance(scene_duration, (int, float)) and start + clip_duration * repeat_count / speed > scene_duration + 1e-8:
                errors.append(f"{ip}: repeated motion exceeds scene.duration_seconds")
            tracks = clip.get("tracks", [])
            raw_bone_map = instance.get("bone_map", {})
            if not isinstance(raw_bone_map, dict):
                errors.append(f"{ip}.bone_map: must be an object mapping clip bone ids to target bone ids")
                bone_map = {}
            else:
                bone_map = raw_bone_map
                clip_bone_ids = {
                    track.get("bone_id") for track in tracks
                    if isinstance(track, dict) and isinstance(track.get("bone_id"), str)
                } if isinstance(tracks, list) else set()
                for source_bone_id, target_bone_id in bone_map.items():
                    if source_bone_id not in clip_bone_ids:
                        errors.append(f"{ip}.bone_map.{source_bone_id}: source bone is not used by the referenced clip")
                    if not isinstance(target_bone_id, str) or not target_bone_id.strip():
                        errors.append(f"{ip}.bone_map.{source_bone_id}: target bone id must be a non-empty string")

            raw_rotation_offsets = instance.get("rotation_offsets_degrees", {})
            if not isinstance(raw_rotation_offsets, dict):
                errors.append(f"{ip}.rotation_offsets_degrees: must be an object mapping clip bone ids to 3D degree offsets")
                rotation_offsets = {}
            else:
                rotation_offsets = raw_rotation_offsets
                clip_bone_ids_for_offsets = {
                    track.get("bone_id") for track in tracks
                    if isinstance(track, dict) and isinstance(track.get("bone_id"), str)
                } if isinstance(tracks, list) else set()
                for source_bone_id, offset in rotation_offsets.items():
                    if source_bone_id not in clip_bone_ids_for_offsets:
                        errors.append(f"{ip}.rotation_offsets_degrees.{source_bone_id}: source bone is not used by the referenced clip")
                    _vector(offset, f"{ip}.rotation_offsets_degrees.{source_bone_id}", errors)

            if isinstance(rig_id, str) and rig_id in armature_bones and isinstance(tracks, list):
                mapped_channels: set[tuple[str, str]] = set()
                for ti, track in enumerate(tracks):
                    if not isinstance(track, dict):
                        continue
                    source_bone_id = track.get("bone_id")
                    target_bone_id = bone_map.get(source_bone_id, source_bone_id) if isinstance(source_bone_id, str) else source_bone_id
                    if not isinstance(target_bone_id, str) or target_bone_id not in armature_bones[rig_id]:
                        errors.append(f"{ip}.clip_id: track {ti} targets bone '{target_bone_id}' which does not exist in rig '{rig_id}' (source clip bone '{source_bone_id}')")
                        continue
                    transform_type = track.get("type")
                    if isinstance(transform_type, str):
                        channel = (target_bone_id, transform_type)
                        if channel in mapped_channels:
                            errors.append(f"{ip}.bone_map: multiple clip tracks target '{target_bone_id}' with transform '{transform_type}'")
                        mapped_channels.add(channel)
            if repeat_count > 1 and isinstance(tracks, list):
                for ti, track in enumerate(tracks):
                    if not isinstance(track, dict):
                        continue
                    keyframes = track.get("keyframes")
                    if not isinstance(keyframes, list) or len(keyframes) < 2:
                        continue
                    first = keyframes[0].get("value") if isinstance(keyframes[0], dict) else None
                    last = keyframes[-1].get("value") if isinstance(keyframes[-1], dict) else None
                    if (isinstance(first, list) and isinstance(last, list) and len(first) == VECTOR_LENGTH and len(last) == VECTOR_LENGTH
                            and all(_is_number(x) for x in first + last)
                            and any(abs(first[k] - last[k]) > 1e-6 for k in range(VECTOR_LENGTH))):
                        errors.append(f"{ip}.clip_id: track {ti} must end at its starting value for seamless repetition")

    lighting = data["lighting"]
    if not isinstance(lighting, list):
        errors.append("lighting: must be an array")
        lighting = []
    for index, light in enumerate(lighting):
        path = f"lighting[{index}]"
        if not _required_mapping(light, path, errors):
            continue
        if light.get("type") not in LIGHT_TYPES:
            errors.append(f"{path}.type: must be one of {', '.join(sorted(LIGHT_TYPES))}")
        _vector(light.get("position"), f"{path}.position", errors)
        _vector(light.get("color"), f"{path}.color", errors, unit_interval=True)
        energy = light.get("energy")
        if not _is_number(energy) or energy <= 0:
            errors.append(f"{path}.energy: must be a finite number greater than 0")
        if "target" in light:
            _vector(light["target"], f"{path}.target", errors)
        if "size" in light and (not _is_number(light["size"]) or light["size"] <= 0):
            errors.append(f"{path}.size: must be a finite number greater than 0")

    return errors


def load_and_validate(path: str | Path) -> tuple[Any | None, list[str]]:
    """Read JSON from disk and validate it, returning (document, errors)."""
    try:
        with Path(path).open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as exc:
        return None, [f"Could not read file: {exc}"]
    except json.JSONDecodeError as exc:
        return None, [f"Invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"]
    errors = validate_scene(data)
    if isinstance(data, dict) and isinstance(data.get("objects"), list):
        scene_dir = Path(path).resolve().parent
        for index, obj in enumerate(data["objects"]):
            if not isinstance(obj, dict) or obj.get("shape") != "glb":
                continue
            asset = obj.get("asset_path")
            if not isinstance(asset, str) or not asset.strip():
                continue
            relative = Path(asset)
            if relative.is_absolute() or ".." in relative.parts or "\\" in asset:
                errors.append(f"objects[{index}].asset_path: must be a safe relative path inside the scene directory")
                continue
            resolved = (scene_dir / relative).resolve()
            try:
                resolved.relative_to(scene_dir)
            except ValueError:
                errors.append(f"objects[{index}].asset_path: must stay inside the scene directory")
                continue
            if resolved.suffix.lower() != ".glb":
                errors.append(f"objects[{index}].asset_path: only .glb files are supported")
            elif not resolved.is_file():
                errors.append(f"objects[{index}].asset_path: file does not exist: {asset}")
    return data, errors
