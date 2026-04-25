"""Anthropic Messages API streaming completions client."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncGenerator
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

_LOGGER = logging.getLogger(__name__)

_ANTHROPIC_VERSION = "2023-06-01"
_DEFAULT_MAX_TOKENS = 4096


class AnthropicCompletionClient:
    """HTTP client for the Anthropic /v1/messages streaming endpoint."""

    def __init__(
        self, hass: HomeAssistant, url: str, model: str, api_key: str | None = None
    ) -> None:
        self._hass = hass
        self._base_url = url.rstrip("/")
        self._model = model
        self._api_key = api_key or None

    async def stream(
        self,
        messages: list[dict[str, Any]],
    ) -> AsyncGenerator[dict[str, Any], None]:
        """POST to /v1/messages with stream=True and yield content delta dicts."""
        system_parts = [m["content"] for m in messages if m["role"] == "system"]
        conversation_messages = [m for m in messages if m["role"] != "system"]

        headers: dict[str, str] = {
            "anthropic-version": _ANTHROPIC_VERSION,
            "content-type": "application/json",
        }
        if self._api_key:
            headers["x-api-key"] = self._api_key

        payload: dict[str, Any] = {
            "model": self._model,
            "messages": conversation_messages,
            "max_tokens": _DEFAULT_MAX_TOKENS,
            "stream": True,
        }
        if system_parts:
            payload["system"] = "\n\n".join(system_parts)

        session = async_get_clientsession(self._hass)
        endpoint = f"{self._base_url}/v1/messages"

        async with session.post(endpoint, headers=headers, json=payload) as response:
            response.raise_for_status()

            # Buffer partial lines — aiohttp yields arbitrary-size chunks.
            # Anthropic SSE uses paired event:/data: lines; track current event type.
            buffer = b""
            current_event: str | None = None

            async for chunk in response.content.iter_any():
                buffer += chunk
                lines = buffer.split(b"\n")
                buffer = lines[-1]

                for raw_line in lines[:-1]:
                    line = raw_line.decode("utf-8").strip()
                    if not line:
                        current_event = None
                        continue

                    if line.startswith("event: "):
                        current_event = line[7:]
                        continue

                    if not line.startswith("data: "):
                        continue

                    if current_event == "message_stop":
                        return

                    if current_event != "content_block_delta":
                        continue

                    try:
                        parsed = json.loads(line[6:])
                    except json.JSONDecodeError:
                        _LOGGER.debug("Unparseable SSE chunk: %s", line)
                        continue

                    delta = parsed.get("delta", {})
                    if delta.get("type") == "text_delta":
                        yield {"content": delta["text"]}
