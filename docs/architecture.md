# Text-to-Cinema — Architecture (v0.1)

## Goal
Build an open-source pipeline that turns a structured scene description into a Blender scene and, later, an edited video. The first milestone is a reliable, testable scene-language validator—not a complete text-to-video generator.

## Cost constraint
The core project must not require a paid AI API. Users may create JSON manually or use any external AI they choose. The engine consumes JSON and validates it deterministically.

## Pipeline
1. Scene Language — a versioned JSON format for scenes, actors/objects, camera, actions, lighting, and duration.
2. Validator / Interpreter — checks schema, required fields, types, ranges, and references; reports actionable errors.
3. Scene Builder — converts validated descriptions into Blender objects and scene settings.
4. Blender Connector — runs scene-building scripts in Blender.
5. Timeline Engine — places shots, animation, audio, and transitions.
6. Video Exporter — renders and exports the assembled sequence.

## Development order
- v0.1: JSON contract, validator, example, tests, command-line interface.
- v0.2: basic scene builder with primitive objects and camera.
- v0.3: Blender integration and a first rendered shot.
- Later: reusable assets/motions, timeline, audio, and final export.

## Principles
- Keep the scene format readable and editable.
- Validate input before executing or rendering anything.
- Do not execute arbitrary Python supplied inside scene JSON.
- Keep modules independent and testable.
- Do not claim cinematic quality until rendering and motion tests demonstrate it.
