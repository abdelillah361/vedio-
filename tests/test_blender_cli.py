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

    def test_render_project_renders_shots_and_assembles_output(self):
        import tempfile
        from pathlib import Path

        rendered = []

        def fake_render(args, mode):
            Path(args.output).write_bytes(b"fake-mp4")
            rendered.append((args.file, mode))
            return 0

        def fake_ffmpeg(command, cwd=None, check=False, capture_output=False, text=False):
            if command[0] == "ffprobe":
                return type("Result", (), {"returncode": 0, "stdout": "1.0\\n"})()
            Path(command[-1]).write_bytes(b"assembled-mp4")
            return type("Result", (), {"returncode": 0, "stdout": ""})()

        with tempfile.TemporaryDirectory() as temp_dir:
            output = str(Path(temp_dir) / "project.mp4")
            with patch("text_to_cinema.cli._run_blender", side_effect=fake_render) as render:
                with patch("text_to_cinema.cli.subprocess.run", side_effect=fake_ffmpeg):
                    result = main(["render-project", "examples/first_project.json", "--output", output])
            self.assertEqual(result, 0)
            self.assertEqual(render.call_count, 2)
            self.assertTrue(Path(output).is_file())
            self.assertEqual(len(rendered), 2)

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
