"""Local Ollama and cloud AI scene-generation adapters.

The model returns scene data only. The result is validated before it is written
or passed to Blender; scene JSON never executes Python code.
"""
from __future__ import annotations

import json
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .validator import validate_scene

DEFAULT_OLLAMA_HOST = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen2.5:1.5b"
MAX_PROMPT_CHARS = 12000

_SYSTEM_PROMPT = """You are the scene planner for Text-to-Cinema, a Blender scene generator.
Return exactly one JSON object and no Markdown or commentary. The object must follow
Text-to-Cinema Scene Language version 0.1.

Required root fields:
- version: "0.1"
- scene: {title, duration_seconds, fps}
- environment: {background:[r,g,b]} with optional world_strength
- camera: {type:"perspective", position:[x,y,z], look_at:[x,y,z], focal_length_mm}
- objects: array of objects
- actions: array of time-bounded transforms
- lighting: array of lights

Each object uses type:"primitive", shape one of cube/sphere/cylinder/plane/cone/torus/monkey,
and has id, name, position:[x,y,z], rotation_degrees:[x,y,z], scale:[x,y,z],
material:{color:[r,g,b], metallic:0..1, roughness:0..1}.
Optional object fields: parent_id, skin, attach_to. Do not invent GLB asset paths.
An action has target (an existing object id, "camera", or "rig_id.bone_id"),
type (move/rotate/scale), start_seconds, end_seconds, from:[x,y,z], to:[x,y,z],
and interpolation (linear/ease_in/ease_out/ease_in_out).
Lights use type area/point/sun, position, color, energy; optional target and size.
Optional armatures are arrays of {id,name,bones:[{id,head:[x,y,z],tail:[x,y,z],parent_id?}]};
bone endpoints use the same Y-up scene coordinates and each child bone should connect logically
to its parent. Scene objects can follow one bone using attach_to:"rig_id.bone_id".
Optional motion_clips use {id,duration_seconds,interpolation,tracks:[{bone_id,type,keyframes}]};
each keyframe is {time_seconds,value:[x,y,z]}, the first time is 0 and the last equals the clip duration.
Optional motion_instances use {id,clip_id,rig_id,start_seconds,speed?,repeat_count?}.
Only create a rig and motion clip when the request actually needs articulated character motion.
Coordinates use Y-up: X horizontal, Y vertical, Z depth. Colors are three numbers 0..1.
Keep geometry achievable with the supported primitives. Prefer a coherent, well-lit composition,
a useful camera angle, realistic object proportions, and a simple short animation when requested.
Keep the scene concise (normally 3-12 objects). All action times must fit inside scene duration.
Use unique IDs and valid references. Do not include Python, scripts, shell commands, or explanations.
If a requested asset or feature is not supported, approximate it with supported primitives.
"""

def _clean_json_text(content: str) -> str:
    text = content.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    return text


def _request_scene(
    prompt: str,
    *,
    model: str,
    host: str,
    timeout: float,
    previous_errors: list[str] | None,
    opener: Callable[..., Any],
) -> dict[str, Any]:
    user_content = (
        "Create a Blender scene for this request. Return a valid Text-to-Cinema JSON scene only.\n\n"
        f"USER REQUEST:\n{prompt}"
    )
    if previous_errors:
        user_content += (
            "\n\nYour previous JSON did not pass the deterministic scene validator. "
            "Correct every issue and return the complete corrected JSON object. "
            "Validation errors:\n- " + "\n- ".join(previous_errors)
        )

    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        "format": "json",
        "stream": False,
        "options": {"temperature": 0.2},
    }
    request = Request(
        host.rstrip("/") + "/api/chat",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with opener(request, timeout=timeout) as response:
            api_data = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")[:1000]
        raise RuntimeError(f"Ollama HTTP error {exc.code}: {details}") from exc
    except URLError as exc:
        raise RuntimeError(
            f"Cannot connect to Ollama at {host}. Start Ollama and check the host. Details: {exc}"
        ) from exc
    except TimeoutError as exc:
        raise RuntimeError(f"Ollama request timed out after {timeout:g} seconds") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Ollama returned an invalid API response: {exc}") from exc

    if not isinstance(api_data, dict):
        raise RuntimeError("Ollama returned an unexpected API response.")
    if api_data.get("error"):
        raise RuntimeError(f"Ollama error: {api_data['error']}")
    message = api_data.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("Ollama returned an empty scene. Try a clearer prompt or a different model.")

    try:
        scene = json.loads(_clean_json_text(content))
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"The model did not return valid JSON (line {exc.lineno}, column {exc.colno})."
        ) from exc
    if not isinstance(scene, dict):
        raise RuntimeError("The model response must be one JSON scene object.")
    return scene


def generate_scene(
    prompt: str,
    *,
    model: str = DEFAULT_MODEL,
    host: str = DEFAULT_OLLAMA_HOST,
    timeout: float = 240,
    repair_attempts: int = 1,
    opener: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Generate and validate one scene through a local Ollama server.

    No API key or paid cloud provider is used. repair_attempts controls how
    many additional model calls are made after deterministic validation errors.
    """
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Prompt must be a non-empty string.")
    if len(prompt) > MAX_PROMPT_CHARS:
        raise ValueError(f"Prompt is too long (maximum {MAX_PROMPT_CHARS} characters).")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("Model name must be a non-empty string.")
    if not isinstance(host, str) or not host.startswith(("http://", "https://")):
        raise ValueError("Ollama host must start with http:// or https://.")
    if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or timeout <= 0:
        raise ValueError("Timeout must be greater than zero.")
    if not isinstance(repair_attempts, int) or isinstance(repair_attempts, bool) or not 0 <= repair_attempts <= 2:
        raise ValueError("repair_attempts must be an integer from 0 to 2.")

    request_opener = opener or urlopen
    errors: list[str] | None = None
    for attempt in range(repair_attempts + 1):
        scene = _request_scene(
            prompt,
            model=model,
            host=host,
            timeout=float(timeout),
            previous_errors=errors,
            opener=request_opener,
        )
        try:
            errors = validate_scene(scene)
        except (TypeError, AttributeError, KeyError) as exc:
            errors = [
                "validator could not inspect a malformed model field safely: "
                f"{type(exc).__name__}: {exc}"
            ]
        if not errors:
            return scene
        if attempt < repair_attempts:
            continue

    details = "\n".join(f"- {error}" for error in (errors or []))
    raise ValueError(f"The generated scene did not pass validation after {repair_attempts + 1} attempt(s):\n{details}")


CLOUD_PROVIDERS = {
    "deepseek": {
        "url": "https://api.deepseek.com/chat/completions",
        "model": "deepseek-flash",
        "key_name": "DEEPSEEK_API_KEY",
    },
    "kimi": {
        "url": "https://api.moonshot.ai/v1/chat/completions",
        "model": "kimi-k3.1-pro",
        "key_name": "MOONSHOT_API_KEY",
    },
}


def generate_scene_cloud(
    prompt: str,
    *,
    provider: str,
    api_key: str,
    model: str | None = None,
    timeout: float = 600,
    repair_attempts: int = 1,
    opener: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Generate and validate a scene with a cloud provider API.

    Supported providers are DeepSeek Flash and Kimi K3.1 Pro. The API key
    must be supplied by the caller and must never be committed to the repo.
    """
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Prompt must be a non-empty string.")
    if len(prompt) > MAX_PROMPT_CHARS:
        raise ValueError(f"Prompt is too long (maximum {MAX_PROMPT_CHARS} characters).")
    if provider not in CLOUD_PROVIDERS:
        raise ValueError("provider must be deepseek or kimi.")
    if not isinstance(api_key, str) or not api_key.strip():
        raise RuntimeError("An API key is required for the selected cloud provider.")
    if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or timeout <= 0:
        raise ValueError("Timeout must be greater than zero.")
    if not isinstance(repair_attempts, int) or isinstance(repair_attempts, bool) or not 0 <= repair_attempts <= 2:
        raise ValueError("repair_attempts must be an integer from 0 to 2.")

    config = CLOUD_PROVIDERS[provider]
    selected_model = model or config["model"]
    request_opener = opener or urlopen
    errors: list[str] | None = None

    for attempt in range(repair_attempts + 1):
        user_content = (
            "Create a Blender scene. Return exactly one valid Text-to-Cinema JSON object.\n\n"
            f"USER REQUEST:\n{prompt}"
        )
        if errors:
            user_content += (
                "\n\nFix all validator errors in your previous JSON and return the full scene:\n- "
                + "\n- ".join(errors)
            )
        body = {
            "model": selected_model,
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            "response_format": {"type": "json_object"},
            "stream": False,
            "max_tokens": 12000,
        }
        if provider == "kimi":
            body["reasoning_effort"] = "high"

        request = Request(
            config["url"],
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + api_key,
            },
            method="POST",
        )
        try:
            with request_opener(request, timeout=float(timeout)) as response:
                api_data = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            details = exc.read().decode("utf-8", errors="replace")[:1000]
            raise RuntimeError(
                f"{provider} API returned HTTP {exc.code}: {details}. "
                "Check the API key, available balance, and rate limits."
            ) from exc
        except URLError as exc:
            raise RuntimeError(f"Could not connect to {provider} API: {exc}") from exc
        except TimeoutError as exc:
            raise RuntimeError(f"{provider} API timed out after {timeout:g} seconds") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"{provider} API returned an invalid response: {exc}") from exc

        if not isinstance(api_data, dict) or api_data.get("error"):
            raise RuntimeError(f"{provider} API returned an error: {api_data.get('error') if isinstance(api_data, dict) else 'invalid response'}")
        choices = api_data.get("choices")
        message = choices[0].get("message") if isinstance(choices, list) and choices else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError(f"{provider} returned an empty scene.")
        try:
            scene = json.loads(_clean_json_text(content))
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"{provider} did not return valid JSON (line {exc.lineno}, column {exc.colno})."
            ) from exc
        if not isinstance(scene, dict):
            raise RuntimeError(f"{provider} response must be one JSON scene object.")

        try:
            errors = validate_scene(scene)
        except (TypeError, AttributeError, KeyError) as exc:
            errors = [f"Validator could not inspect a malformed field: {type(exc).__name__}: {exc}"]
        if not errors:
            return scene

    details = "\n".join("- " + error for error in (errors or []))
    raise ValueError(
        f"The generated scene did not pass validation after {repair_attempts + 1} attempt(s):\n{details}"
    )
