# Scene Language v0.1

Text-to-Cinema scenes are UTF-8 JSON documents using a right-handed Y-up world (X is horizontal, Y is vertical, Z is depth). Blender's default Z-up primitive meshes are normalized internally. Version 0.1 currently supports: it describes a scene, a perspective camera, primitive objects, simple transform actions, and lights.

## Top-level fields

| Field | Meaning |
|---|---|
| `version` | Must be the string `"0.1"`. |
| `scene` | `title`, `duration_seconds`, and integer `fps` (1–120). |
| `environment` | `background`: RGB values from 0 to 1; optional `world_strength` from 0 to 10. |
| `camera` | Perspective camera position, look-at point, focal length, and optional depth of field. |
| `objects` | Array of uniquely identified primitive objects. |
| `armatures` | Optional generic skeletons with named bones, head/tail positions, and parent relationships. |
| `actions` | Time-bounded transforms targeting existing object IDs. |
| `lighting` | Area, point, or sun lights. |

## Object

Each object has `id`, `type: "primitive"`, `shape`, `name`, `position`, `rotation_degrees`, `scale`, and `material`. Optional `parent_id` attaches the object to another object while preserving its initial world transform. Parent links may form nested rigs, but cycles and missing parents are rejected. Supported shapes: `cube`, `sphere`, `cylinder`, `plane`, `cone`, `torus`, Blender’s `monkey` test mesh, and `glb` for importing a local glTF binary model. GLB objects require `asset_path`, a relative `.glb` file path inside the scene JSON directory; path traversal is rejected. The special action target `camera` can be used for camera movement or rotation; camera scaling is not supported. Optional `depth_of_field` accepts a positive `focus_distance` and optional `f_stop` (0.1–128). Scale components must be greater than zero. Material `color` is RGB in the 0–1 range; `metallic` and `roughness` are also in the 0–1 range. Optional `emission_color` (RGB) and `emission_strength` (0–100) add a self-lit surface.

## Armatures and bone actions

An optional `armatures` array defines generic skeletons. Each rig has a unique `id`, `name`, and non-empty `bones` array. A bone has an `id`, `head`, `tail`, and optional `parent_id`. Bone endpoints use scene coordinates; zero-length bones, missing parents, duplicate IDs, and parent cycles are rejected. An action can target a bone with `rig_id.bone_id`; these actions currently support `rotate` only, with angles in degrees. This creates and animates a real Blender Armature, but does not yet skin mesh vertices or bind character geometry to the bones.

## Actions

An action has `target`, `type` (`move`, `rotate`, or `scale`), `start_seconds`, `end_seconds`, `from`, `to`, and `interpolation`. End time must be greater than start time and cannot exceed scene duration. Supported interpolation names are `linear`, `ease_in`, `ease_out`, and `ease_in_out`.

## Lighting

A light has `type` (`area`, `point`, or `sun`), `position`, `color`, and positive `energy`. Optional fields are `target` (a 3D vector) and `size` (positive number).

## Safety and scope

The v0.1 validator treats the document strictly as data. It does not execute scripts or expressions embedded in JSON. Character assemblies can use generic Blender Armatures with parented bones and animated bone rotations. Vertex skinning/weight binding, reusable motion clips, audio, and richer character deformation remain future work.

## Multi-shot projects

A project document uses a separate schema at `scene_language/project.schema.json`. It contains a title and an ordered `shots` array. Each shot references a scene JSON file using a relative path and may specify `transition: "cut"` or `transition: "fade"` with optional `transition_duration` (0.1–3 seconds; default 0.5). Fade is a video cross-dissolve rendered by FFmpeg. The transition on a shot describes how it enters from the preceding shot; the first shot transition is ignored. The validator rejects path traversal, duplicate shot IDs, missing scene files, unsupported transitions, and shots with mismatched frame rates.

Use `text-to-cinema validate-project project.json` to check the project, then `text-to-cinema render-project project.json --output output/movie.mp4` to render each shot and join them with FFmpeg. Project v0.1 supports hard cuts and video cross-dissolves. Audio mixing is not implemented yet.


### Rigid object-to-bone attachment

A scene object may optionally define `attach_to` using the exact `armature_id.bone_id` form. The target rig and bone must exist. An attached object cannot also define `parent_id`. The object follows the bone rigidly while preserving its initial world transform. An armature may optionally define `parent_id` referencing a scene object so the complete rig follows that object. This feature does not deform vertices; weighted skinning is a later capability.
