"""Ollama streaming completions client (/api/generate)."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncGenerator
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

_LOGGER = logging.getLogger(__name__)


class OllamaCompletionClient:
    """HTTP client for the Ollama /api/generate streaming endpoint."""

    def __init__(self, hass: HomeAssistant, url: str, model: str) -> None:
        self._hass = hass
        self._base_url = url.rstrip("/")
        self._model = model

    async def stream(
        self,
        messages: list[dict[str, Any]],
    ) -> AsyncGenerator[dict[str, Any], None]:
        """POST to /api/generate with stream=True and yield raw delta dicts."""
        system, prompt = _messages_to_prompt(messages)
        session = async_get_clientsession(self._hass)
        endpoint = f"{self._base_url}/api/generate"
        payload: dict[str, Any] = {
            "model": self._model,
            "prompt": prompt,
            "stream": True,
        }
        if system:
            payload["system"] = system

        async with session.post(endpoint, json=payload) as response:
            response.raise_for_status()

            buffer = b""
            async for chunk in response.content.iter_any():
                buffer += chunk
                lines = buffer.split(b"\n")
                buffer = lines[-1]
                for raw_line in lines[:-1]:
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        parsed = json.loads(line)
                    except json.JSONDecodeError:
                        _LOGGER.debug("Unparseable NDJSON line: %s", line)
                        continue
                    yield {"content": parsed.get("response", "")}
                    if parsed.get("done"):
                        return


def _messages_to_prompt(messages: list[dict[str, Any]]) -> tuple[str, str]:
    """Split OpenAI-style messages into an Ollama system string and prompt string."""
    system_parts: list[str] = []
    turn_parts: list[str] = []
    for msg in messages:
        role = msg.get("role")
        content = msg.get("content") or ""
        if role == "system":
            system_parts.append(content)
        elif role == "user":
            turn_parts.append(f"User: {content}")
        elif role == "assistant":
            turn_parts.append(f"Assistant: {content}")
    return "\n".join(system_parts), "\n\n".join(turn_parts)
