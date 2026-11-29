"""Tests for the optional local Ollama scene agent."""
import json
import unittest
from unittest.mock import patch

from text_to_cinema.ai_agent import generate_scene


VALID_SCENE = {
    "version": "0.1",
    "scene": {"title": "Generated test scene", "duration_seconds": 4, "fps": 24},
    "environment": {"background": [0.02, 0.03, 0.05]},
    "camera": {
        "type": "perspective",
        "position": [0, 2, 8],
        "look_at": [0, 1, 0],
        "focal_length_mm": 50,
    },
    "objects": [],
    "actions": [],
    "lighting": [],
}


class FakeResponse:
    def __init__(self, data):
        self.data = json.dumps(data).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.data


class OllamaAgentTests(unittest.TestCase):
    def test_generates_scene_using_json_mode_and_validates_it(self):
        response = {"message": {"content": json.dumps(VALID_SCENE)}}
        with patch("text_to_cinema.ai_agent.urlopen", return_value=FakeResponse(response)) as open_url:
            result = generate_scene("A quiet studio with a red sphere", repair_attempts=0)

        self.assertEqual(result, VALID_SCENE)
        request = open_url.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(request.full_url, "http://127.0.0.1:11434/api/chat")
        self.assertEqual(payload["format"], "json")
        self.assertFalse(payload["stream"])
        self.assertEqual(payload["model"], "qwen2.5:1.5b")

    def test_repairs_a_scene_rejected_by_the_validator(self):
        invalid = dict(VALID_SCENE)
        invalid["version"] = "9.0"
        replies = [
            FakeResponse({"message": {"content": json.dumps(invalid)}}),
            FakeResponse({"message": {"content": json.dumps(VALID_SCENE)}}),
        ]

        def fake_open(_request, timeout):
            self.assertGreater(timeout, 0)
            return replies.pop(0)

        result = generate_scene("A simple test scene", opener=fake_open, repair_attempts=1)
        self.assertEqual(result, VALID_SCENE)
        self.assertEqual(replies, [])

    def test_repairs_malformed_field_types_without_crashing(self):
        invalid = dict(VALID_SCENE)
        invalid["objects"] = [{"shape": []}]
        replies = [
            FakeResponse({"message": {"content": json.dumps(invalid)}}),
            FakeResponse({"message": {"content": json.dumps(VALID_SCENE)}}),
        ]

        result = generate_scene(
            "A simple test scene",
            opener=lambda *_args, **_kwargs: replies.pop(0),
            repair_attempts=1,
        )
        self.assertEqual(result, VALID_SCENE)
        self.assertEqual(replies, [])

    def test_rejects_scene_when_repair_attempts_are_exhausted(self):
        invalid = dict(VALID_SCENE)
        invalid["version"] = "9.0"
        response = FakeResponse({"message": {"content": json.dumps(invalid)}})
        with self.assertRaisesRegex(ValueError, "did not pass validation"):
            generate_scene("A simple scene", opener=lambda *_args, **_kwargs: response, repair_attempts=0)

    def test_rejects_empty_prompt_without_calling_ollama(self):
        with self.assertRaisesRegex(ValueError, "non-empty"):
            generate_scene("   ")

    def test_rejects_unsupported_repair_count(self):
        with self.assertRaisesRegex(ValueError, "repair_attempts"):
            generate_scene("A scene", repair_attempts=3)


if __name__ == "__main__":
    unittest.main()
