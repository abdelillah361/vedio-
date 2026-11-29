# Text-to-Cinema — Architecture (v0.1)

## Goal
Build an open-source pipeline that turns a structured scene description into a Blender scene and, later, an edited video. The current milestone is a working structured-scene pipeline: validation, Blender scene construction, object and camera animation, MP4 rendering, and multi-shot assembly with hard cuts. CI has rendered and verified MP4 artifacts. It is not yet a complete text-to-video generator.

## Cost constraint
The core project must not require a paid AI API. Users may create JSON manually or use any external AI they choose. The engine consumes JSON and validates it deterministically.

## Pipeline
1. Scene Language — a versioned JSON format for scenes, actors/objects, camera, actions, lighting, and duration.
2. Validator / Interpreter — checks schema, required fields, types, ranges, and references; reports actionable errors.
3. Scene Builder — converts validated descriptions into Blender objects and scene settings.
4. Blender Connector — runs scene-building scripts in Blender.
5. Timeline Engine — places shots, animation, audio, and transitions.
6. Optional Local AI Planner — sends a natural-language prompt to a local Ollama model and receives scene JSON only.\n7. Video Exporter — renders and exports the assembled sequence.

## Development order
- v0.1: JSON contract, validator, example, tests, command-line interface.
- v0.2: basic scene builder with primitive objects and camera.
- v0.3: Blender integration, primitive geometry, object/camera animation, and MP4 export.
- v0.4: imported GLB/GLTF assets, richer material controls, and environment building.
- v0.5: transitions, camera rigs, and a timeline editor/model.
- v0.6: skeletal rigs, reusable motion clips, source-to-target bone mapping, and manually calibrated local rotation offsets. Automatic anatomical retargeting across arbitrary skeletons remains future work.
- v0.7: audio, sound design, captions, and final video assembly.
- v0.8: optional Ollama scene generation, validation-repair loop, CLI integration, and manual GitHub Actions workflow that runs a local model and renders a Blender preview without a paid AI API.\n- Later: richer scene planning, imported asset workflows, and improved organic character generation; the core renderer remains usable without paid APIs.

## Current scene capabilities
- Primitive meshes: cube, sphere, cylinder, plane, cone, torus, and Blender monkey test mesh.
- Object transform animation: move, rotate, scale.
- Camera transform animation: move and rotate via the special `camera` target.
- Object-tracking camera constraint via `camera.target_id`.
- Parent-child object hierarchies for assembling simple articulated characters.
- Reusable bone-motion clips with speed/repeat controls, explicit bone mapping, and quaternion-composed local rotation corrections.
- Depth of field, emissive materials, and adjustable world illumination.
- Multi-shot projects with ordered scenes and hard-cut assembly through FFmpeg.
- Blender rendering to H.264 MP4, with low-resolution previews.
- Multi-shot project validation and hard-cut assembly with FFmpeg.
- Camera depth of field, emissive material settings, and world illumination strength.

## Local AI integration\n- Ollama is optional; scenes can still be written manually and rendered without any model.\n- The adapter requests JSON mode, then runs the existing deterministic scene validator.\n- A bounded repair attempt may be made when validation fails.\n- Generated JSON is data only: model-supplied Python or shell instructions are never executed.\n- GitHub Actions can install and run a local Ollama model on its hosted runner, then render a low-resolution Blender preview and publish the outputs as an artifact.\n\n## Principles
- Keep the scene format readable and editable.
- Validate input before executing or rendering anything.
- Do not execute arbitrary Python supplied inside scene JSON.
- Keep modules independent and testable.
- Do not claim cinematic quality until rendering and motion tests demonstrate it.
