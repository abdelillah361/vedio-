"""Command-line interface for Text-to-Cinema."""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

from .validator import load_and_validate
from .project import load_and_validate_project


def _validate_file(path: str) -> bool:
    _, errors = load_and_validate(path)
    if errors:
        print("Scene validation failed:")
        for error in errors:
            print(f"  - {error}")
        return False
    print(f"Valid scene: {path}")
    return True


def _run_blender(args, mode: str) -> int:
    if not _validate_file(args.file):
        return 1
    bridge = Path(__file__).resolve().with_name("blender_bridge.py")
    if not bridge.is_file():
        print(f"Blender bridge script not found: {bridge}", file=sys.stderr)
        return 2
    scene_path = Path(args.file).resolve()
    output_path = Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    selected_mode = "render-preview" if getattr(args, "preview", False) else mode
    command = [
        args.blender, "--background", "--python", str(bridge),
        "--", str(scene_path), str(output_path), selected_mode,
    ]
    print(f"Launching Blender ({selected_mode})...")
    try:
        completed = subprocess.run(command, check=False)
    except FileNotFoundError:
        print(
            f"Blender executable not found: {args.blender}. "
            "Install Blender or pass --blender /path/to/blender.",
            file=sys.stderr,
        )
        return 2
    if completed.returncode != 0:
        print(f"Blender failed with exit code {completed.returncode}", file=sys.stderr)
        return completed.returncode or 2
    print(f"Output created: {output_path}")
    return 0


def _validate_project_file(path: str):
    _, shots, errors = load_and_validate_project(path)
    if errors:
        print("Project validation failed:")
        for error in errors:
            print(f"  - {error}")
        return None
    print(f"Valid project: {path} ({len(shots)} shots)")
    return shots


def _run_project(args) -> int:
    shots = _validate_project_file(args.file)
    if shots is None:
        return 1
    output_path = Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="text_to_cinema_") as temp_name:
        temp_dir = Path(temp_name)
        rendered_files = []
        for index, (shot_id, scene_path) in enumerate(shots, start=1):
            shot_output = temp_dir / f"shot_{index:03d}.mp4"
            shot_args = argparse.Namespace(
                file=str(scene_path),
                blender=args.blender,
                output=str(shot_output),
                preview=args.preview,
            )
            print(f"Rendering shot {index}/{len(shots)}: {shot_id}")
            result = _run_blender(shot_args, "render")
            if result != 0:
                return result
            rendered_files.append(shot_output)

        concat_file = temp_dir / "concat.txt"
        concat_file.write_text(
            "".join(f"file '{path.name}'\\n" for path in rendered_files),
            encoding="utf-8",
        )
        command = [
            args.ffmpeg, "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_file), "-c", "copy", "-movflags", "+faststart",
            str(output_path),
        ]
        print("Assembling rendered shots with FFmpeg...")
        try:
            completed = subprocess.run(command, cwd=temp_dir, check=False)
        except FileNotFoundError:
            print(
                f"FFmpeg executable not found: {args.ffmpeg}. "
                "Install FFmpeg or pass --ffmpeg /path/to/ffmpeg.",
                file=sys.stderr,
            )
            return 2
        if completed.returncode != 0:
            print(f"FFmpeg failed with exit code {completed.returncode}", file=sys.stderr)
            return completed.returncode or 2
    if not output_path.is_file() or output_path.stat().st_size == 0:
        print(f"Project video was not created: {output_path}", file=sys.stderr)
        return 2
    print(f"Project video created: {output_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="text-to-cinema",
        description="Validate and build/render structured 3D scenes with Blender.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser("validate", help="validate a scene document")
    validate_parser.add_argument("file", help="path to the scene JSON file")

    build_parser = subparsers.add_parser("build", help="build a .blend scene")
    build_parser.add_argument("file", help="path to the scene JSON file")
    build_parser.add_argument("--blender", default="blender", help="Blender executable path")
    build_parser.add_argument("--output", default="output/scene.blend", help="output .blend path")

    project_validate_parser = subparsers.add_parser(
        "validate-project", help="validate a multi-shot project document"
    )
    project_validate_parser.add_argument("file", help="path to the project JSON file")

    project_render_parser = subparsers.add_parser(
        "render-project", help="render and assemble a multi-shot project"
    )
    project_render_parser.add_argument("file", help="path to the project JSON file")
    project_render_parser.add_argument("--blender", default="blender", help="Blender executable path")
    project_render_parser.add_argument("--ffmpeg", default="ffmpeg", help="FFmpeg executable path")
    project_render_parser.add_argument("--output", default="output/project.mp4", help="output MP4 path")
    project_render_parser.add_argument(
        "--preview", action="store_true",
        help="render each shot at low resolution (320x180)",
    )

    render_parser = subparsers.add_parser("render", help="render a scene to an MP4 video")
    render_parser.add_argument("file", help="path to the scene JSON file")
    render_parser.add_argument("--blender", default="blender", help="Blender executable path")
    render_parser.add_argument("--output", default="output/scene.mp4", help="output MP4 path")
    render_parser.add_argument(
        "--preview", action="store_true",
        help="render a low-resolution preview (320x180)",
    )

    args = parser.parse_args(argv)
    if args.command == "validate":
        return 0 if _validate_file(args.file) else 1
    if args.command == "build":
        return _run_blender(args, "build")
    if args.command == "validate-project":
        return 0 if _validate_project_file(args.file) is not None else 1
    if args.command == "render-project":
        return _run_project(args)
    if args.command == "render":
        return _run_blender(args, "render")
    return 2


if __name__ == "__main__":
    sys.exit(main())
