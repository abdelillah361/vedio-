"""Validation for multi-shot Text-to-Cinema projects.

Project files reference scene JSON documents by relative path. Paths are kept
inside the project directory and every referenced scene is validated before
any Blender process is launched.
"""
from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
from typing import Any

from .validator import load_and_validate


def validate_project(data: Any, project_dir: Path) -> tuple[list[tuple[str, Path, str, float]], list[str]]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return [], ["$: project must be a JSON object"]
    if data.get("version") != "0.1":
        errors.append("version: only project version '0.1' is supported")
    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append("title: must be a non-empty string")
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        errors.append("shots: must be a non-empty array")
        return [], errors

    resolved: list[tuple[str, Path, str, float]] = []
    seen_ids: set[str] = set()
    expected_fps: int | None = None
    for index, shot in enumerate(shots):
        prefix = f"shots[{index}]"
        if not isinstance(shot, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        shot_id = shot.get("id")
        if not isinstance(shot_id, str) or not shot_id.strip():
            errors.append(f"{prefix}.id: must be a non-empty string")
        elif shot_id in seen_ids:
            errors.append(f"{prefix}.id: duplicate shot id '{shot_id}'")
        else:
            seen_ids.add(shot_id)
        scene_ref = shot.get("scene")
        if not isinstance(scene_ref, str) or not scene_ref.strip():
            errors.append(f"{prefix}.scene: must be a non-empty relative path")
            continue
        if chr(92) in scene_ref or ":" in scene_ref:
            errors.append(f"{prefix}.scene: use a POSIX relative path")
            continue
        relative = PurePosixPath(scene_ref)
        if relative.is_absolute() or ".." in relative.parts:
            errors.append(f"{prefix}.scene: path must stay inside the project directory")
            continue
        scene_path = (project_dir / Path(*relative.parts)).resolve()
        try:
            scene_path.relative_to(project_dir.resolve())
        except ValueError:
            errors.append(f"{prefix}.scene: path must stay inside the project directory")
            continue
        if not scene_path.is_file():
            errors.append(f"{prefix}.scene: file does not exist: {scene_ref}")
            continue
        transition = shot.get("transition", "cut")
        if transition not in {"cut", "fade"}:
            errors.append(f"{prefix}.transition: must be 'cut' or 'fade'")
        transition_duration = shot.get("transition_duration", 0.5 if transition == "fade" else 0.0)
        if transition == "fade":
            if not isinstance(transition_duration, (int, float)) or isinstance(transition_duration, bool) or not 0.1 <= transition_duration <= 3.0:
                errors.append(f"{prefix}.transition_duration: fade duration must be between 0.1 and 3 seconds")
                transition_duration = 0.5
        elif "transition_duration" in shot:
            errors.append(f"{prefix}.transition_duration: only valid when transition is 'fade'")
        scene_data, scene_errors = load_and_validate(scene_path)
        if scene_errors:
            errors.extend(f"{prefix}.scene: {error}" for error in scene_errors)
        elif isinstance(scene_data, dict):
            fps = scene_data.get("scene", {}).get("fps")
            if expected_fps is None:
                expected_fps = fps
            elif fps != expected_fps:
                errors.append(f"{prefix}.scene: all shots must use the same fps")
        resolved.append((shot_id if isinstance(shot_id, str) else f"shot_{index}", scene_path, transition, float(transition_duration)))
    return resolved, errors


def load_and_validate_project(path: str | Path) -> tuple[Any | None, list[tuple[str, Path, str, float]], list[str]]:
    project_path = Path(path).resolve()
    try:
        with project_path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as exc:
        return None, [], [f"Could not read project: {exc}"]
    except json.JSONDecodeError as exc:
        return None, [], [f"Invalid project JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}"]
    shots, errors = validate_project(data, project_path.parent)
    return data, shots, errors
