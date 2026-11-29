"""Command-line interface for Text-to-Cinema."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from .validator import load_and_validate
from .project import load_and_validate_project
from .ai_agent import DEFAULT_MODEL, DEFAULT_OLLAMA_HOST, generate_scene, generate_scene_cloud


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
    project_data, shots, errors = load_and_validate_project(path)
    if errors:
        print("Project validation failed:")
        for error in errors:
            print(f"  - {error}")
        return None
    print(f"Valid project: {path} ({len(shots)} shots)")
    return project_data, shots


def _run_project(args) -> int:
    validated = _validate_project_file(args.file)
    if validated is None:
        return 1
    project_data, shots = validated
    output_path = Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="text_to_cinema_") as temp_name:
        temp_dir = Path(temp_name)
        rendered_files = []
        for index, (shot_id, scene_path, transition, transition_duration) in enumerate(shots, start=1):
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
            rendered_files.append((shot_output, transition, transition_duration))

        has_fade = any(item[1] == "fade" for item in rendered_files[1:])
        if has_fade:
            durations = []
            for clip, _, _ in rendered_files:
                probe = subprocess.run(
                    [args.ffprobe, "-v", "error", "-show_entries", "format=duration",
                     "-of", "default=noprint_wrappers=1:nokey=1", str(clip)],
                    capture_output=True, text=True, check=False,
                )
                if probe.returncode != 0:
                    print(f"FFprobe failed for {clip}", file=sys.stderr)
                    return probe.returncode or 2
                try:
                    durations.append(float(probe.stdout.strip()))
                except ValueError:
                    print(f"FFprobe returned an invalid duration for {clip}", file=sys.stderr)
                    return 2
            inputs = []
            for clip, _, _ in rendered_files:
                inputs.extend(["-i", str(clip)])
            filters = []
            current_label = "[0:v]"
            timeline_duration = durations[0]
            for index in range(1, len(rendered_files)):
                _, transition, transition_duration = rendered_files[index]
                if transition == "fade":
                    transition_duration = min(transition_duration, durations[index] - 0.05, timeline_duration - 0.05)
                    if transition_duration < 0.1:
                        print("Fade transition is longer than the adjacent shots", file=sys.stderr)
                        return 1
                    offset = timeline_duration - transition_duration
                    output_label = f"[v{index}]"
                    filters.append(
                        f"{current_label}[{index}:v]xfade=transition=fade:duration={transition_duration:.3f}:offset={offset:.3f}{output_label}"
                    )
                    timeline_duration = timeline_duration + durations[index] - transition_duration
                    current_label = output_label
                else:
                    output_label = f"[v{index}]"
                    filters.append(f"{current_label}[{index}:v]concat=n=2:v=1:a=0{output_label}")
                    timeline_duration += durations[index]
                    current_label = output_label
            command = [args.ffmpeg, "-y", *inputs, "-filter_complex", ";".join(filters),
                       "-map", current_label, "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                       "-movflags", "+faststart", str(output_path)]
        else:
            concat_file = temp_dir / "concat.txt"
            concat_file.write_text(
                "".join(f"file '{path.name}'\\n" for path, _, _ in rendered_files),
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

def _generate_scene(args) -> int:
    try:
        if args.provider in ("deepseek", "kimi"):
            key_name = "DEEPSEEK_API_KEY" if args.provider == "deepseek" else "MOONSHOT_API_KEY"
            scene_data = generate_scene_cloud(
                args.prompt,
                provider=args.provider,
                model=args.model,
                api_key=os.environ.get(key_name, ""),
                timeout=args.timeout,
                repair_attempts=args.repair_attempts,
            )
        else:
            scene_data = generate_scene(
                args.prompt,
                model=args.model or DEFAULT_MODEL,
                host=args.host,
                timeout=args.timeout,
                repair_attempts=args.repair_attempts,
            )
    except (RuntimeError, ValueError) as exc:
        print(f"Scene generation failed: {exc}", file=sys.stderr)
        return 1

    scene_path = Path(args.output).resolve()
    try:
        scene_path.parent.mkdir(parents=True, exist_ok=True)
        scene_path.write_text(
            json.dumps(scene_data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        print(f"Could not save generated scene: {exc}", file=sys.stderr)
        return 2

    print(f"Generated and validated scene: {scene_path}")
    if not args.render:
        print("Next step: text-to-cinema render " + str(scene_path) + " --preview --output output/generated_scene.mp4")
        return 0

    video_path = Path(args.video_output).resolve()
    render_args = argparse.Namespace(
        file=str(scene_path),
        blender=args.blender,
        output=str(video_path),
        preview=args.preview,
    )
    return _run_blender(render_args, "render")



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
    project_render_parser.add_argument("--ffprobe", default="ffprobe", help="FFprobe executable path")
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

    generate_parser = subparsers.add_parser(
        "generate", help="generate a validated scene using Ollama, DeepSeek Flash, or Kimi K3.1 Pro"
    )
    generate_parser.add_argument("prompt", help="natural-language scene description")
    generate_parser.add_argument("--provider", choices=("ollama", "deepseek", "kimi"), default="ollama", help="AI provider")
    generate_parser.add_argument("--model", default=None, help="optional provider model override")
    generate_parser.add_argument("--host", default=DEFAULT_OLLAMA_HOST, help="Ollama server URL")
    generate_parser.add_argument("--timeout", type=float, default=240, help="request timeout in seconds")
    generate_parser.add_argument(
        "--repair-attempts", type=int, choices=range(0, 3), default=1,
        help="number of validation-repair attempts (0-2)",
    )
    generate_parser.add_argument(
        "--output", default="output/generated_scene.json", help="generated scene JSON path",
    )
    generate_parser.add_argument("--render", action="store_true", help="render the generated scene immediately")
    generate_parser.add_argument(
        "--preview", action="store_true", help="use low-resolution rendering (requires --render)",
    )
    generate_parser.add_argument("--blender", default="blender", help="Blender executable path")
    generate_parser.add_argument(
        "--video-output", default="output/generated_scene.mp4", help="rendered MP4 output path",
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
    if args.command == "generate":
        if args.preview and not args.render:
            parser.error("--preview requires --render")
        return _generate_scene(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
