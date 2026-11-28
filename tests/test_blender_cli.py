"""Tests for the Blender CLI integration."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from text_to_cinema.cli import main


class CliTests(unittest.TestCase):
    def test_validate_project_accepts_example(self):
        self.assertEqual(main(["validate-project", "examples/first_project.json"]), 0)

    def test_render_project_rejects_invalid_project_before_launch(self):
        with patch("text_to_cinema.cli.subprocess.run") as run:
            result = main(["render-project", "missing-project.json"])
        self.assertEqual(result, 1)
        run.assert_not_called()

    def test_validate_accepts_example(self):
        self.assertEqual(main(["validate", "examples/first_scene.json"]), 0)

    def test_build_launches_blender_with_build_mode(self):
        with patch("text_to_cinema.cli.subprocess.run") as run:
            run.return_value.returncode = 0
            result = main(["build", "examples/first_scene.json"])
        self.assertEqual(result, 0)
        command = run.call_args.args[0]
        self.assertIn("--background", command)
        self.assertIn("build", command)

    def test_render_launches_blender_with_render_mode(self):
        with patch("text_to_cinema.cli.subprocess.run") as run:
            run.return_value.returncode = 0
            result = main(["render", "examples/first_scene.json"])
        self.assertEqual(result, 0)
        command = run.call_args.args[0]
        self.assertIn("render", command)

    def test_preview_launches_blender_with_preview_mode(self):
        with patch("text_to_cinema.cli.subprocess.run") as run:
            run.return_value.returncode = 0
            result = main(["render", "examples/preview_scene.json", "--preview"])
        self.assertEqual(result, 0)
        command = run.call_args.args[0]
        self.assertIn("render-preview", command)

    def test_build_rejects_invalid_scene_before_launch(self):
        with patch("text_to_cinema.cli.subprocess.run") as run:
            result = main(["build", "does-not-exist.json"])
        self.assertEqual(result, 1)
        run.assert_not_called()

    def test_render_rejects_invalid_scene_before_launch(self):
        with patch("text_to_cinema.cli.subprocess.run") as run:
            result = main(["render", "does-not-exist.json"])
        self.assertEqual(result, 1)
        run.assert_not_called()

    def test_preview_rejects_invalid_scene_before_launch(self):
        with patch("text_to_cinema.cli.subprocess.run") as run:
            result = main(["render", "does-not-exist.json", "--preview"])
        self.assertEqual(result, 1)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
