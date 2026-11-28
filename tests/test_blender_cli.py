"""Tests for the Blender CLI integration."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from text_to_cinema.cli import main


class CliTests(unittest.TestCase):
    def test_validate_accepts_example(self):
        self.assertEqual(main(["validate", "examples/first_scene.json"]), 0)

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
