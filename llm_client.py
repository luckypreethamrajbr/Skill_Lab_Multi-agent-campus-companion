"""Gemini API client wrapper using the official google-genai SDK."""

from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Any, TypeVar

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel

import mock_llm

T = TypeVar("T", bound=BaseModel)

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"

DEFAULT_PRIMARY_MODEL = "gemini-4-neon"
DEFAULT_FALLBACK_MODELS = [
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
    "gemini-3.5-flash-lite",
    "gemini-4-argon",
    "gemini-3.7-flash",
]

# Cache the most recently proven-working model and permanently tier-blocked models
# in memory so multi-step runs do not repeatedly pay probe penalties.
_cached_working_model: str | None = None
_tier_blocked_models: set[str] = set()


class LLMClientError(RuntimeError):
    """Raised when all configured Gemini models fail to respond."""


_ui_mock_mode = False


def set_mock_mode(enabled: bool) -> None:
    """Switch mock mode on or off from the UI."""
    global _ui_mock_mode
    _ui_mock_mode = bool(enabled)


def mock_mode_forced() -> bool:
    """True when the sidebar toggle is on or MOCK_MODE=true is set in .env."""
    if _ui_mock_mode:
        return True
    load_dotenv(dotenv_path=ENV_PATH, override=True)
    return (os.getenv("MOCK_MODE") or "").strip().lower() in {"1", "true", "yes", "on"}


def _mock_allowed_as_fallback() -> bool:
    """Fall back to mock mode when every Gemini model fails (set MOCK_FALLBACK=false to disable)."""
    return (os.getenv("MOCK_FALLBACK") or "true").strip().lower() not in {"0", "false", "no", "off"}


def _mock_result(system_instruction: str, prompt: str, schema_model: type[T], reason: str):
    data = mock_llm.mock_structured(system_instruction, prompt, schema_model.__name__)
    parsed = schema_model.model_validate(data)
    return parsed, mock_llm.MOCK_MODEL_NAME, [f"MOCK MODE: {reason}"]


def _load_settings() -> tuple[str, str]:
    """Load GEMINI_API_KEY and GEMINI_MODEL from .env without hardcoding secrets."""
    # override=True so a key updated in .env takes effect without restarting Streamlit.
    load_dotenv(dotenv_path=ENV_PATH, override=True)
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    primary_model = (os.getenv("GEMINI_MODEL") or DEFAULT_PRIMARY_MODEL).strip()
    if not api_key:
        raise LLMClientError(
            "GEMINI_API_KEY is missing. Please set it in .env before running agents."
        )
    return api_key, primary_model


def get_model_candidates() -> list[str]:
    """Return the ordered deduplicated list of models to attempt."""
    _, primary_model = _load_settings()
    ordered: list[str] = []
    if _cached_working_model and _cached_working_model not in _tier_blocked_models:
        ordered.append(_cached_working_model)
    for model in [primary_model, *DEFAULT_FALLBACK_MODELS]:
        if model and model not in ordered and model not in _tier_blocked_models:
            ordered.append(model)
    if not ordered:
        ordered = [primary_model, *DEFAULT_FALLBACK_MODELS]
    return ordered


def reset_cached_model() -> None:
    """Clear the cached working and tier-blocked models so the primary model is retried."""
    global _cached_working_model
    _cached_working_model = None
    _tier_blocked_models.clear()


def _build_client(api_key: str, timeout_ms: int) -> genai.Client:
    """Create a google-genai client with bounded timeout and single-attempt failover."""
    return genai.Client(
        api_key=api_key,
        http_options={
            "timeout": timeout_ms,
            "retry_options": {"attempts": 1},
        },
    )


def _extract_json_text(raw_text: str) -> str:
    """Strip optional markdown code fences from JSON text if present."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


def _extract_interaction_text(interaction: Any) -> str:
    """Safely extract text output from a google-genai Interaction object."""
    text = getattr(interaction, "output_text", None)
    if isinstance(text, str) and text.strip():
        return text.strip()

    steps = getattr(interaction, "steps", None) or []
    parts: list[str] = []
    for step in steps:
        if getattr(step, "type", None) == "model_output":
            for item in getattr(step, "content", None) or []:
                item_text = getattr(item, "text", None)
                if isinstance(item_text, str) and item_text:
                    parts.append(item_text)
    return "\n".join(parts).strip()


def _generation_config_for_model(model_name: str) -> dict[str, Any] | None:
    """Return compatible generation_config parameters for the target Gemini model."""
    if model_name.startswith("gemini-4-"):
        return {"thinking_level": "low"}
    return None


def _timeout_for_model(model_name: str, primary_model: str) -> int:
    """Use a short probe timeout for unverified initial models and a generous one for active models."""
    if model_name in {primary_model, "gemini-3.8-flash"} and _cached_working_model != model_name:
        return 12_000
    return 75_000


def _call_with_transient_retry(client: genai.Client, kwargs: dict[str, Any], model_name: str) -> Any:
    """Execute interactions.create with one brief retry on transient 503/timeout errors."""
    try:
        return client.interactions.create(**kwargs)
    except Exception as first_exc:
        msg = str(first_exc)
        if "limit: 0" in msg and ("429" in msg or "RateLimitError" in type(first_exc).__name__):
            _tier_blocked_models.add(model_name)
            raise
        is_transient = (
            "503" in msg
            or "high demand" in msg.lower()
            or "Timeout" in type(first_exc).__name__
        )
        if is_transient and model_name == _cached_working_model:
            time.sleep(1.5)
            return client.interactions.create(**kwargs)
        raise


def generate_structured(
    *,
    system_instruction: str,
    prompt: str,
    schema_model: type[T],
) -> tuple[T, str, list[str]]:
    """
    Call Gemini via the Interactions API and validate the JSON response into `schema_model`.

    Returns:
        (parsed_model, model_used, attempt_notes)
    """
    global _cached_working_model
    if mock_mode_forced():
        return _mock_result(system_instruction, prompt, schema_model, "mock mode is switched on.")
    try:
        api_key, primary_model = _load_settings()
    except LLMClientError:
        return _mock_result(system_instruction, prompt, schema_model, "no GEMINI_API_KEY configured.")
    candidates = get_model_candidates()
    attempt_notes: list[str] = []
    errors: list[str] = []

    schema_dict = schema_model.model_json_schema()

    for model_name in candidates:
        timeout_ms = _timeout_for_model(model_name, primary_model)
        client = _build_client(api_key, timeout_ms=timeout_ms)
        gen_cfg = _generation_config_for_model(model_name)

        kwargs: dict[str, Any] = {
            "model": model_name,
            "system_instruction": system_instruction,
            "input": prompt,
            "response_format": {
                "type": "text",
                "mime_type": "application/json",
                "schema": schema_dict,
            },
        }
        if gen_cfg is not None:
            kwargs["generation_config"] = gen_cfg

        try:
            interaction = _call_with_transient_retry(client, kwargs, model_name)
            raw_text = _extract_interaction_text(interaction)
            if not raw_text:
                raise ValueError(f"Empty output returned by model {model_name}")
            cleaned = _extract_json_text(raw_text)
            parsed = schema_model.model_validate_json(cleaned)
            _cached_working_model = model_name
            if model_name != primary_model:
                attempt_notes.append(
                    f"Fallback active: `{primary_model}` unavailable on current tier/timeout -> used `{model_name}`."
                )
            return parsed, model_name, attempt_notes
        except Exception as exc:
            err_msg = f"{model_name}: {type(exc).__name__}: {str(exc)[:180]}"
            errors.append(err_msg)
            attempt_notes.append(err_msg)
            if _cached_working_model == model_name:
                _cached_working_model = None

    if _mock_allowed_as_fallback():
        parsed, name, notes = _mock_result(
            system_instruction, prompt, schema_model,
            "all Gemini models failed, so a rule-based response was used.",
        )
        return parsed, name, attempt_notes + notes
    raise LLMClientError(
        "All configured Gemini models failed:\n- " + "\n- ".join(errors)
    )


def generate_text(
    *,
    system_instruction: str,
    prompt: str,
) -> tuple[str, str, list[str]]:
    """Call Gemini via the Interactions API for plain-text or Markdown responses."""
    global _cached_working_model
    api_key, primary_model = _load_settings()
    candidates = get_model_candidates()
    attempt_notes: list[str] = []
    errors: list[str] = []

    for model_name in candidates:
        timeout_ms = _timeout_for_model(model_name, primary_model)
        client = _build_client(api_key, timeout_ms=timeout_ms)
        gen_cfg = _generation_config_for_model(model_name)

        kwargs: dict[str, Any] = {
            "model": model_name,
            "system_instruction": system_instruction,
            "input": prompt,
        }
        if gen_cfg is not None:
            kwargs["generation_config"] = gen_cfg

        try:
            interaction = _call_with_transient_retry(client, kwargs, model_name)
            raw_text = _extract_interaction_text(interaction)
            if not raw_text:
                raise ValueError(f"Empty output returned by model {model_name}")
            _cached_working_model = model_name
            if model_name != primary_model:
                attempt_notes.append(
                    f"Fallback active: `{primary_model}` unavailable -> used `{model_name}`."
                )
            return raw_text, model_name, attempt_notes
        except Exception as exc:
            err_msg = f"{model_name}: {type(exc).__name__}: {str(exc)[:180]}"
            errors.append(err_msg)
            attempt_notes.append(err_msg)
            if _cached_working_model == model_name:
                _cached_working_model = None

    raise LLMClientError(
        "All configured Gemini models failed:\n- " + "\n- ".join(errors)
    )


def get_configured_model_info() -> dict[str, Any]:
    """Return safe runtime configuration metadata (never exposing raw API key)."""
    try:
        api_key, primary_model = _load_settings()
    except LLMClientError:
        api_key, primary_model = "", (os.getenv("GEMINI_MODEL") or DEFAULT_PRIMARY_MODEL)
    return {
        "mock_mode": mock_mode_forced(),
        "api_key_configured": bool(api_key),
        "primary_model": primary_model,
        "fallback_chain": [primary_model, *[m for m in DEFAULT_FALLBACK_MODELS if m != primary_model]],
        "cached_working_model": _cached_working_model,
    }
