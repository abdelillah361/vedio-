"""Tests for multi-shot project validation."""
import copy
import json
import unittest
from pathlib import Path

from text_to_cinema.project import load_and_validate_project, validate_project


ROOT = Path(__file__).parents[1]
PROJECT_FILE = ROOT / "examples" / "first_project.json"


class ProjectValidatorTests(unittest.TestCase):
    def test_example_project_is_valid(self):
        _, shots, errors = load_and_validate_project(PROJECT_FILE)
        self.assertEqual(errors, [])
        self.assertEqual(len(shots), 2)

    def test_rejects_path_traversal(self):
        data = json.loads(PROJECT_FILE.read_text(encoding="utf-8"))
        data["shots"][0]["scene"] = "../README.md"
        _, errors = validate_project(data, PROJECT_FILE.parent)
        self.assertTrue(any("stay inside" in error for error in errors))

    def test_rejects_duplicate_shot_ids(self):
        data = json.loads(PROJECT_FILE.read_text(encoding="utf-8"))
        data["shots"][1]["id"] = data["shots"][0]["id"]
        _, errors = validate_project(data, PROJECT_FILE.parent)
        self.assertTrue(any("duplicate shot id" in error for error in errors))

    def test_accepts_fade_transition(self):
        data = json.loads(PROJECT_FILE.read_text(encoding="utf-8"))
        data["shots"][1]["transition"] = "fade"
        data["shots"][1]["transition_duration"] = 0.75
        shots, errors = validate_project(data, PROJECT_FILE.parent)
        self.assertEqual(errors, [])
        self.assertEqual(shots[1][2:], ("fade", 0.75))

    def test_rejects_invalid_fade_duration(self):
        data = json.loads(PROJECT_FILE.read_text(encoding="utf-8"))
        data["shots"][1]["transition"] = "fade"
        data["shots"][1]["transition_duration"] = 9
        _, errors = validate_project(data, PROJECT_FILE.parent)
        self.assertTrue(any("transition_duration" in error for error in errors))
    def test_rejects_unsupported_transition(self):
        data = json.loads(PROJECT_FILE.read_text(encoding="utf-8"))
        data["shots"][0]["transition"] = "wipe"
        _, errors = validate_project(data, PROJECT_FILE.parent)
        self.assertTrue(any("must be 'cut' or 'fade'" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
