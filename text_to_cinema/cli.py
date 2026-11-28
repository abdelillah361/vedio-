"""Command-line interface for Text-to-Cinema."""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from .validator import load_and_validate


def _validate_file(path: str) -> bool:
    _, errors = load_and_validate(path)
    if errors:
        print("Scene validation failed:")
        for error in errors:
            print(f"  - {error}")
        return False
    print(f"Valid scene: {path}")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="text-to-cinema",
        description="Validate and build structured 3D scenes with Blender.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser("validate", help="validate a scene document")
    validate_parser.add_argument("file", help="path to the scene JSON file")

    build_parser = subparsers.add_parser("build", help="build a .blend scene with Blender")
    build_parser.add_argument("file", help="path to the scene JSON file")
    build_parser.add_argument("--blender", default="blender", help="Blender executable path")
    build_parser.add_argument("--output", default="output/scene.blend", help="output .blend path")

    args = parser.parse_args(argv)

    if args.command == "validate":
        return 0 if _validate_file(args.file) else 1

    if args.command == "build":
        if not _validate_file(args.file):
            return 1
        project_root = Path(__file__).resolve().parent.parent
        blender_script = Path(__file__).resolve().with_name("blender_bridge.py")
        if not blender_script.is_file():
            print(f"Blender bridge script not found: {blender_script}", file=sys.stderr)
            return 2
        scene_path = Path(args.file).resolve()
        output_path = Path(args.output).resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        command = [
            args.blender, "--background", "--python", str(blender_script),
            "--", str(scene_path), str(output_path),
        ]
        print("Launching Blender scene builder...")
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
        print(f"Blender scene saved: {output_path}")
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
