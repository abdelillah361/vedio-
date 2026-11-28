"""Command-line interface for Text-to-Cinema."""
from __future__ import annotations

import argparse
import sys

from .validator import load_and_validate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="text-to-cinema", description="Validate a Text-to-Cinema scene JSON file.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    validate_parser = subparsers.add_parser("validate", help="validate a scene document")
    validate_parser.add_argument("file", help="path to the scene JSON file")
    args = parser.parse_args(argv)

    if args.command == "validate":
        _, errors = load_and_validate(args.file)
        if errors:
            print("Scene validation failed:")
            for error in errors:
                print(f"  - {error}")
            return 1
        print(f"Valid scene: {args.file}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
