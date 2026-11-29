"""Tests for the DeepSeek and Kimi cloud scene-generation adapters."""
import json
import unittest

from text_to_cinema.ai_agent import generate_scene_cloud


VALID_SCENE = {
    "version": "0.1",
    "scene": {"title": "Cloud test scene", "duration_seconds": 4, "fps": 24},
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


class CloudProviderTests(unittest.TestCase):
    def _fake_opener_for_scene(self, captured):
        response = {
            "choices": [
                {"message": {"content": json.dumps(VALID_SCENE)}}
            ]
        }

        def fake_open(request, timeout):
            captured["url"] = request.full_url
            captured["headers"] = dict(request.header_items())
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            captured["timeout"] = timeout
            return FakeResponse(response)

        return fake_open

    def test_deepseek_flash_request_uses_compatible_json_api(self):
        captured = {}
        result = generate_scene_cloud(
            "A studio with a red sphere",
            provider="deepseek",
            api_key="test-deepseek-key",
            opener=self._fake_opener_for_scene(captured),
        )
        self.assertEqual(result, VALID_SCENE)
        self.assertEqual(captured["url"], "https://api.deepseek.com/chat/completions")
        self.assertEqual(captured["headers"]["Authorization"], "Bearer test-deepseek-key")
        self.assertEqual(captured["payload"]["model"], "deepseek-flash")
        self.assertEqual(captured["payload"]["response_format"], {"type": "json_object"})

    def test_kimi_k31_pro_request_uses_current_model_and_reasoning(self):
        captured = {}
        result = generate_scene_cloud(
            "A mechanical arm with articulated joints",
            provider="kimi",
            api_key="test-moonshot-key",
            opener=self._fake_opener_for_scene(captured),
        )
        self.assertEqual(result, VALID_SCENE)
        self.assertEqual(captured["url"], "https://api.moonshot.ai/v1/chat/completions")
        self.assertEqual(captured["headers"]["Authorization"], "Bearer test-moonshot-key")
        self.assertEqual(captured["payload"]["model"], "kimi-k3.1-pro")
        self.assertEqual(captured["payload"]["reasoning_effort"], "high")
        self.assertEqual(captured["payload"]["response_format"], {"type": "json_object"})

    def test_custom_model_can_be_selected(self):
        captured = {}
        generate_scene_cloud(
            "A simple scene",
            provider="deepseek",
            model="deepseek-flash",
            api_key="test-key",
            opener=self._fake_opener_for_scene(captured),
        )
        self.assertEqual(captured["payload"]["model"], "deepseek-flash")

    def test_missing_api_key_is_rejected_before_network_call(self):
        with self.assertRaisesRegex(RuntimeError, "API key is required"):
            generate_scene_cloud("A simple scene", provider="deepseek", api_key="")

    def test_invalid_provider_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "deepseek or kimi"):
            generate_scene_cloud(
                "A simple scene",
                provider="ollama",
                api_key="test-key",
                opener=self._fake_opener_for_scene({}),
            )

    def test_cloud_response_is_repaired_after_validation_failure(self):
        invalid = dict(VALID_SCENE)
        invalid["version"] = "9.0"
        replies = [
            FakeResponse({"choices": [{"message": {"content": json.dumps(invalid)}}]}),
            FakeResponse({"choices": [{"message": {"content": json.dumps(VALID_SCENE)}}]}),
        ]

        def fake_open(_request, timeout):
            self.assertGreater(timeout, 0)
            return replies.pop(0)

        result = generate_scene_cloud(
            "A simple scene",
            provider="deepseek",
            api_key="test-key",
            opener=fake_open,
            repair_attempts=1,
        )
        self.assertEqual(result, VALID_SCENE)
        self.assertEqual(replies, [])


if __name__ == "__main__":
    unittest.main()
