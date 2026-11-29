"""Unit tests for the v0.1 scene validator."""
import copy
import json
import unittest
from pathlib import Path

from text_to_cinema.validator import load_and_validate, validate_scene


EXAMPLE_PATH = Path(__file__).parents[1] / "examples" / "first_scene.json"


class SceneValidatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.example = json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))

    def motion_scene(self):
        scene = copy.deepcopy(self.example)
        scene["actions"] = []
        scene["armatures"] = [{
            "id": "rig", "name": "Motion Test Rig",
            "bones": [
                {"id": "root", "head": [0, 0, 0], "tail": [0, 1, 0]},
                {"id": "left_arm", "head": [-0.2, 1, 0], "tail": [-0.8, 0.8, 0], "parent_id": "root"}
            ]
        }]
        scene["motion_clips"] = [{
            "id": "wave",
            "duration_seconds": 1.0,
            "interpolation": "linear",
            "tracks": [{
                "bone_id": "left_arm",
                "type": "rotate",
                "keyframes": [
                    {"time_seconds": 0.0, "value": [0, 0, 0]},
                    {"time_seconds": 0.25, "value": [0, 0, -25]},
                    {"time_seconds": 0.5, "value": [0, 0, 20]},
                    {"time_seconds": 0.75, "value": [0, 0, -25]},
                    {"time_seconds": 1.0, "value": [0, 0, 0]}
                ]
            }]
        }]
        scene["motion_instances"] = [{
            "id": "wave_twice",
            "clip_id": "wave",
            "rig_id": "rig",
            "start_seconds": 0.0,
            "speed": 1.0,
            "repeat_count": 2
        }]
        return scene

    def test_example_is_valid(self):
        self.assertEqual(validate_scene(self.example), [])

    def test_accepts_extended_geometry_shapes(self):
        scene = copy.deepcopy(self.example)
        for shape in ("cone", "torus", "monkey"):
            obj = copy.deepcopy(scene["objects"][0])
            obj["id"] = shape
            obj["name"] = shape.title()
            obj["shape"] = shape
            scene["objects"].append(obj)
        self.assertEqual(validate_scene(scene), [])

    def test_accepts_generic_armature_and_bone_rotation(self):
        scene = copy.deepcopy(self.example)
        scene["armatures"] = [{
            "id": "creature_rig", "name": "Creature Rig",
            "bones": [
                {"id": "root", "head": [0, 0, 0], "tail": [0, 1, 0]},
                {"id": "front_leg", "head": [0, 1, 0], "tail": [0.5, 0.5, 0], "parent_id": "root"}
            ]
        }]
        scene["actions"].append({
            "target": "creature_rig.front_leg", "type": "rotate",
            "start_seconds": 0, "end_seconds": 2, "from": [0, 0, 0],
            "to": [0, 0, 35], "interpolation": "ease_in_out"
        })
        self.assertEqual(validate_scene(scene), [])

    def test_rejects_invalid_armature_bone_parent_and_zero_length(self):
        scene = copy.deepcopy(self.example)
        scene["armatures"] = [{
            "id": "rig", "name": "Rig",
            "bones": [{"id": "root", "head": [0, 0, 0], "tail": [0, 0, 0], "parent_id": "missing"}]
        }]
        errors = validate_scene(scene)
        self.assertTrue(any("must not be identical" in error for error in errors))
        self.assertTrue(any("does not exist" in error for error in errors))

    def test_accepts_rigid_bone_attachment_and_rig_parent(self):
        scene = copy.deepcopy(self.example)
        scene["armatures"] = [{
            "id": "rig", "name": "Rig", "parent_id": scene["objects"][0]["id"],
            "bones": [{"id": "root", "head": [0, 0, 0], "tail": [0, 1, 0]}]
        }]
        scene["objects"][1]["attach_to"] = "rig.root"
        self.assertEqual(validate_scene(scene), [])

    def test_rejects_unknown_bone_attachment(self):
        scene = copy.deepcopy(self.example)
        scene["objects"][1]["attach_to"] = "missing.bone"
        self.assertTrue(any("attach_to" in error for error in validate_scene(scene)))

    def test_rejects_parent_and_bone_attachment_conflict(self):
        scene = copy.deepcopy(self.example)
        scene["armatures"] = [{
            "id": "rig", "name": "Rig",
            "bones": [{"id": "root", "head": [0, 0, 0], "tail": [0, 1, 0]}]
        }]
        scene["objects"][1]["parent_id"] = scene["objects"][0]["id"]
        scene["objects"][1]["attach_to"] = "rig.root"
        self.assertTrue(any("cannot be combined" in error for error in validate_scene(scene)))

    def test_accepts_automatic_skinning(self):
        scene = copy.deepcopy(self.example)
        scene["armatures"] = [{
            "id": "rig", "name": "Rig",
            "bones": [
                {"id": "root", "head": [0, 0, 0], "tail": [0, 1, 0]},
                {"id": "tip", "head": [0, 1, 0], "tail": [0, 2, 0], "parent_id": "root"}
            ]
        }]
        scene["objects"][0]["skin"] = {
            "armature_id": "rig", "max_influences": 3, "falloff": 2.5
        }
        self.assertEqual(validate_scene(scene), [])

    def test_rejects_skinning_with_unknown_armature(self):
        scene = copy.deepcopy(self.example)
        scene["objects"][0]["skin"] = {"armature_id": "missing"}
        self.assertTrue(any("armature_id" in error for error in validate_scene(scene)))

    def test_rejects_invalid_skinning_options(self):
        scene = copy.deepcopy(self.example)
        scene["armatures"] = [{
            "id": "rig", "name": "Rig",
            "bones": [{"id": "root", "head": [0, 0, 0], "tail": [0, 1, 0]}]
        }]
        scene["objects"][0]["skin"] = {
            "armature_id": "rig", "max_influences": 9, "falloff": 0
        }
        errors = validate_scene(scene)
        self.assertTrue(any("max_influences" in error for error in errors))
        self.assertTrue(any("falloff" in error for error in errors))

    def test_rejects_skinning_with_rigid_or_parent_attachments(self):
        scene = copy.deepcopy(self.example)
        scene["armatures"] = [{
            "id": "rig", "name": "Rig",
            "bones": [{"id": "root", "head": [0, 0, 0], "tail": [0, 1, 0]}]
        }]
        obj = scene["objects"][0]
        obj["skin"] = {"armature_id": "rig"}
        obj["attach_to"] = "rig.root"
        errors = validate_scene(scene)
        self.assertTrue(any("cannot be combined with attach_to" in error for error in errors))

    def test_accepts_all_bone_transform_actions(self):
        scene = copy.deepcopy(self.example)
        scene["armatures"] = [{
            "id": "rig", "name": "Rig",
            "bones": [{"id": "root", "head": [0, 0, 0], "tail": [0, 1, 0]}]
        }]
        for action_type in ("move", "rotate", "scale"):
            scene["actions"].append({
                "target": "rig.root", "type": action_type,
                "start_seconds": 0, "end_seconds": 1,
                "from": [0, 0, 0] if action_type != "scale" else [1, 1, 1],
                "to": [1, 0, 0] if action_type != "scale" else [1.2, 1.2, 1.2],
                "interpolation": "linear"
            })
        self.assertEqual(validate_scene(scene), [])

    def test_accepts_reusable_motion_clip_instance(self):
        scene = self.motion_scene()
        scene["scene"]["duration_seconds"] = 2.0
        self.assertEqual(validate_scene(scene), [])

    def test_accepts_motion_bone_map_to_differently_named_target_bone(self):
        scene = self.motion_scene()
        scene["scene"]["duration_seconds"] = 2.0
        scene["armatures"][0]["bones"][1]["id"] = "forearm.L"
        scene["motion_instances"][0]["bone_map"] = {"left_arm": "forearm.L"}
        self.assertEqual(validate_scene(scene), [])

    def test_accepts_rotation_offset_for_mapped_motion_bone(self):
        scene = self.motion_scene()
        scene["scene"]["duration_seconds"] = 2.0
        scene["armatures"][0]["bones"][1]["id"] = "forearm.L"
        scene["motion_instances"][0]["bone_map"] = {"left_arm": "forearm.L"}
        scene["motion_instances"][0]["rotation_offsets_degrees"] = {"left_arm": [0, 0, 15]}
        self.assertEqual(validate_scene(scene), [])

    def test_rejects_rotation_offset_for_unused_clip_bone(self):
        scene = self.motion_scene()
        scene["motion_instances"][0]["rotation_offsets_degrees"] = {"unused_bone": [0, 0, 15]}
        self.assertTrue(any("source bone is not used" in error for error in validate_scene(scene)))

    def test_rejects_malformed_rotation_offset_vector(self):
        scene = self.motion_scene()
        scene["motion_instances"][0]["rotation_offsets_degrees"] = {"left_arm": [0, "bad", 15]}
        self.assertTrue(any("rotation_offsets_degrees.left_arm" in error for error in validate_scene(scene)))

    def test_rejects_malformed_rotation_offset_mapping(self):
        scene = self.motion_scene()
        scene["motion_instances"][0]["rotation_offsets_degrees"] = ["left_arm", 0, 0]
        self.assertTrue(any(".rotation_offsets_degrees: must be an object" in error for error in validate_scene(scene)))

    def test_rejects_motion_bone_map_to_missing_target_bone(self):
        scene = self.motion_scene()
        scene["motion_instances"][0]["bone_map"] = {"left_arm": "missing_bone"}
        self.assertTrue(any("does not exist in rig" in error for error in validate_scene(scene)))

    def test_rejects_motion_bone_map_with_unused_source_bone(self):
        scene = self.motion_scene()
        scene["motion_instances"][0]["bone_map"] = {"unused_bone": "left_arm"}
        self.assertTrue(any("source bone is not used" in error for error in validate_scene(scene)))

    def test_rejects_malformed_motion_bone_map(self):
        scene = self.motion_scene()
        scene["motion_instances"][0]["bone_map"] = ["left_arm", "right_arm"]
        self.assertTrue(any(".bone_map: must be an object" in error for error in validate_scene(scene)))

    def test_rejects_duplicate_mapped_motion_channels(self):
        scene = self.motion_scene()
        scene["scene"]["duration_seconds"] = 2.0
        scene["motion_clips"][0]["tracks"].append({
            "bone_id": "root",
            "type": "rotate",
            "keyframes": [
                {"time_seconds": 0.0, "value": [0, 0, 0]},
                {"time_seconds": 1.0, "value": [0, 0, 0]}
            ]
        })
        scene["motion_instances"][0]["bone_map"] = {"root": "left_arm"}
        self.assertTrue(any("multiple clip tracks target" in error for error in validate_scene(scene)))

    def test_rejects_duplicate_motion_clip_ids(self):
        scene = self.motion_scene()
        scene["motion_clips"].append(copy.deepcopy(scene["motion_clips"][0]))
        self.assertTrue(any("duplicate motion clip id" in error for error in validate_scene(scene)))

    def test_rejects_motion_keyframes_out_of_order(self):
        scene = self.motion_scene()
        frames = scene["motion_clips"][0]["tracks"][0]["keyframes"]
        frames[2]["time_seconds"] = 0.1
        self.assertTrue(any("strictly increasing" in error for error in validate_scene(scene)))

    def test_rejects_motion_clip_without_full_duration_coverage(self):
        scene = self.motion_scene()
        scene["motion_clips"][0]["tracks"][0]["keyframes"][-1]["time_seconds"] = 0.9
        self.assertTrue(any("last keyframe must end at clip duration" in error for error in validate_scene(scene)))

    def test_rejects_motion_instance_with_missing_rig_or_bone(self):
        scene = self.motion_scene()
        scene["motion_instances"][0]["rig_id"] = "missing_rig"
        errors = validate_scene(scene)
        self.assertTrue(any("rig_id" in error for error in errors))
        scene = self.motion_scene()
        scene["motion_clips"][0]["tracks"][0]["bone_id"] = "missing_bone"
        self.assertTrue(any("does not exist in rig" in error for error in validate_scene(scene)))

    def test_rejects_motion_that_exceeds_scene_duration(self):
        scene = self.motion_scene()
        scene["scene"]["duration_seconds"] = 1.5
        self.assertTrue(any("repeated motion exceeds" in error for error in validate_scene(scene)))

    def test_rejects_non_seamless_motion_repetition(self):
        scene = self.motion_scene()
        scene["motion_clips"][0]["tracks"][0]["keyframes"][-1]["value"] = [0, 0, 15]
        self.assertTrue(any("seamless repetition" in error for error in validate_scene(scene)))

    def test_rejects_invalid_motion_repeat_count_and_speed(self):
        scene = self.motion_scene()
        scene["scene"]["duration_seconds"] = 3
        scene["motion_instances"][0]["repeat_count"] = 0
        scene["motion_instances"][0]["speed"] = 0
        errors = validate_scene(scene)
        self.assertTrue(any("repeat_count" in error for error in errors))
        self.assertTrue(any(".speed" in error for error in errors))

    def test_rejects_wrong_version(self):
        scene = copy.deepcopy(self.example)
        scene["version"] = "9.0"
        self.assertTrue(any("version" in error for error in validate_scene(scene)))

    def test_rejects_duplicate_object_ids(self):
        scene = copy.deepcopy(self.example)
        scene["objects"][1]["id"] = scene["objects"][0]["id"]
        self.assertTrue(any("duplicate object id" in error for error in validate_scene(scene)))

    def test_rejects_unknown_action_target(self):
        scene = copy.deepcopy(self.example)
        scene["actions"][0]["target"] = "missing"
        self.assertTrue(any("actions[0].target" in error for error in validate_scene(scene)))

    def test_rejects_invalid_color(self):
        scene = copy.deepcopy(self.example)
        scene["objects"][0]["material"]["color"] = [1.2, 0, 0]
        self.assertTrue(any("material.color[0]" in error for error in validate_scene(scene)))

    def test_accepts_depth_of_field_and_emission(self):
        scene = copy.deepcopy(self.example)
        scene["environment"]["world_strength"] = 0.6
        scene["camera"]["depth_of_field"] = {
            "focus_distance": 8.0,
            "f_stop": 2.0,
        }
        scene["objects"][0]["material"]["emission_color"] = [0.1, 0.4, 1.0]
        scene["objects"][0]["material"]["emission_strength"] = 1.5
        self.assertEqual(validate_scene(scene), [])

    def test_rejects_invalid_depth_of_field(self):
        scene = copy.deepcopy(self.example)
        scene["camera"]["depth_of_field"] = {
            "focus_distance": 0,
            "f_stop": 0,
        }
        errors = validate_scene(scene)
        self.assertTrue(any("focus_distance" in error for error in errors))
        self.assertTrue(any("f_stop" in error for error in errors))

    def test_accepts_camera_tracking_target(self):
        scene = copy.deepcopy(self.example)
        scene["camera"]["target_id"] = scene["objects"][0]["id"]
        self.assertEqual(validate_scene(scene), [])

    def test_rejects_missing_camera_tracking_target(self):
        scene = copy.deepcopy(self.example)
        scene["camera"]["target_id"] = "missing"
        self.assertTrue(any("camera.target_id" in error for error in validate_scene(scene)))

    def test_load_accepts_existing_local_glb_asset(self):
        import json
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "model.glb").write_bytes(b"test asset placeholder")
            scene = copy.deepcopy(self.example)
            model = copy.deepcopy(scene["objects"][0])
            model["id"] = "imported_model"
            model["name"] = "Imported Model"
            model["shape"] = "glb"
            model["asset_path"] = "model.glb"
            scene["objects"] = [model]
            scene["actions"] = []
            scene_path = root / "scene.json"
            scene_path.write_text(json.dumps(scene), encoding="utf-8")
            _, errors = load_and_validate(scene_path)
        self.assertEqual(errors, [])

    def test_load_rejects_glb_path_traversal(self):
        import json
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temp_dir:
            scene = copy.deepcopy(self.example)
            model = copy.deepcopy(scene["objects"][0])
            model["id"] = "imported_model"
            model["name"] = "Imported Model"
            model["shape"] = "glb"
            model["asset_path"] = "../outside.glb"
            scene["objects"] = [model]
            scene["actions"] = []
            scene_path = Path(temp_dir) / "scene.json"
            scene_path.write_text(json.dumps(scene), encoding="utf-8")
            _, errors = load_and_validate(scene_path)
        self.assertTrue(any("safe relative path" in error for error in errors))

    def test_accepts_parented_character_parts(self):
        scene = copy.deepcopy(self.example)
        child = copy.deepcopy(scene["objects"][0])
        child["id"] = "head"
        child["name"] = "Head"
        child["parent_id"] = scene["objects"][0]["id"]
        scene["objects"].append(child)
        self.assertEqual(validate_scene(scene), [])

    def test_rejects_missing_parent(self):
        scene = copy.deepcopy(self.example)
        scene["objects"][0]["parent_id"] = "missing"
        self.assertTrue(any("parent_id" in error for error in validate_scene(scene)))

    def test_rejects_parent_cycle(self):
        scene = copy.deepcopy(self.example)
        first = scene["objects"][0]
        second = copy.deepcopy(first)
        second["id"] = "second"
        second["name"] = "Second"
        first["parent_id"] = "second"
        second["parent_id"] = first["id"]
        scene["objects"].append(second)
        self.assertTrue(any("cycle" in error for error in validate_scene(scene)))

    def test_accepts_camera_movement_action(self):
        scene = copy.deepcopy(self.example)
        scene["actions"].append({
            "target": "camera", "type": "move", "start_seconds": 0,
            "end_seconds": 4, "from": [0, 2.2, 8], "to": [1, 2.2, 7],
            "interpolation": "ease_in_out",
        })
        self.assertEqual(validate_scene(scene), [])

    def test_rejects_camera_scale_action(self):
        scene = copy.deepcopy(self.example)
        scene["actions"].append({
            "target": "camera", "type": "scale", "start_seconds": 0,
            "end_seconds": 4, "from": [1, 1, 1], "to": [2, 2, 2],
            "interpolation": "linear",
        })
        self.assertTrue(any("camera scale" in error for error in validate_scene(scene)))

    def test_rejects_action_past_scene_end(self):
        scene = copy.deepcopy(self.example)
        scene["actions"][0]["end_seconds"] = 9
        self.assertTrue(any("cannot exceed" in error for error in validate_scene(scene)))


if __name__ == "__main__":
    unittest.main()
