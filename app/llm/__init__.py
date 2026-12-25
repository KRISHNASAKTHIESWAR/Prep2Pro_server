"""Bring-your-own-key access to any OpenAI-compatible AI provider.

The caller's key arrives in request headers, is used for that request only, and
is never stored, logged or echoed back.
"""
import os
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import openai
from flask import request  # type: ignore

PROVIDERS = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "mistral": "https://api.mistral.ai/v1",
    "deepseek": "https://api.deepseek.com/v1",
    "xai": "https://api.x.ai/v1",
}

TIMEOUT_SECONDS = 60
_KEY = re.compile(r"[\x21-\x7e]{1,512}")
_MODEL = re.compile(r"[\w.:/@+-]{1,200}")


class LLMError(Exception):
    """A failure with a message that is safe to show to the user."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


@dataclass
class LLMConfig:
    base_url: str
    model: str
    api_key: str = field(repr=False)  # keep the key out of logs and tracebacks


def custom_url_allowed():
    """Custom URLs make the server call an address the user picks, which could
    reach private services. Enable only when you run the server for yourself."""
    return os.getenv("ALLOW_CUSTOM_LLM_URL", "0") == "1"


def config_from_request(require_model=True):
    provider = request.headers.get("X-LLM-Provider", "").strip().lower()
    api_key = request.headers.get("X-LLM-Key", "").strip()
    model = request.headers.get("X-LLM-Model", "").strip()

    if not provider:
        raise LLMError("Add your AI provider and API key in AI Settings first.")

    if provider == "custom":
        if not custom_url_allowed():
            raise LLMError("Custom AI URLs are turned off on this server.", 403)
        base_url = request.headers.get("X-LLM-Base-URL", "").strip()
        parts = urlsplit(base_url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise LLMError("Enter a valid http(s) URL for the custom provider.")
        api_key = api_key or "not-needed"  # local servers usually need no key
    elif provider in PROVIDERS:
        base_url = PROVIDERS[provider]
    else:
        raise LLMError("Unknown AI provider.")

    if not _KEY.fullmatch(api_key):
        raise LLMError("Add a valid API key in AI Settings.")
    if require_model and not _MODEL.fullmatch(model):
        raise LLMError("Choose an AI model in AI Settings.")

    return LLMConfig(base_url=base_url, model=model, api_key=api_key)


def _client(config):
    headers = {}
    if config.base_url == PROVIDERS["anthropic"]:
        # Anthropic's model list uses its native headers.
        headers = {"x-api-key": config.api_key, "anthropic-version": "2023-06-01"}
    return openai.OpenAI(
        api_key=config.api_key,
        base_url=config.base_url,
        default_headers=headers,
        timeout=TIMEOUT_SECONDS,
        max_retries=1,
    )


def _friendly(error):
    """Turn a provider error into a safe message. Raw text can echo the key."""
    if isinstance(error, LLMError):
        return error
    if isinstance(error, openai.APITimeoutError):
        return LLMError("The AI provider took too long to respond. Try again.", 504)
    if isinstance(error, openai.APIConnectionError):
        return LLMError("Could not reach the AI provider.", 502)
    if isinstance(error, openai.APIStatusError):
        status = error.status_code
        # Gemini and xAI report a bad key as 400 rather than 401.
        bad_key = status == 400 and "api key" in f"{error} {error.body}".lower()
        if status == 401 or bad_key:
            return LLMError("The AI provider rejected your API key.", 401)
        if status == 403:
            return LLMError("Your API key does not have access to this model.", 403)
        if status == 404:
            return LLMError("The AI provider does not recognise this model.", 400)
        if status in (402, 429):
            return LLMError("Your AI provider quota or rate limit was reached.", 429)
        if status < 500:
            return LLMError("The AI provider rejected the request. Try another model.", 400)
    return LLMError("The AI provider returned an error. Try again.", 502)


def stream(config, prompt):
    """Yield the reply text piece by piece."""
    try:
        with _client(config) as client:
            chunks = client.chat.completions.create(
                model=config.model,
                messages=[{"role": "user", "content": prompt}],
                stream=True,
            )
            for chunk in chunks:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
    except Exception as error:
        raise _friendly(error) from None


def generate(config, prompt):
    text = "".join(stream(config, prompt)).strip()
    if not text:
        raise LLMError("The AI provider returned an empty reply. Try another model.", 502)
    return text


def list_models(config):
    try:
        with _client(config) as client:
            return sorted(m.id.removeprefix("models/") for m in client.models.list())
    except Exception as error:
        raise _friendly(error) from None
