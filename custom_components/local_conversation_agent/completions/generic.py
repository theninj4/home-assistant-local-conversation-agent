"""Generic OpenAI-compatible streaming completions client."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncGenerator
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

_LOGGER = logging.getLogger(__name__)


class GenericCompletionClient:
    """HTTP client for any OpenAI-compatible /v1/chat/completions endpoint."""

    def __init__(self, hass: HomeAssistant, url: str, model: str) -> None:
        self._hass = hass
        self._base_url = url.rstrip("/")
        self._model = model

    async def stream(
        self,
        messages: list[dict[str, Any]],
    ) -> AsyncGenerator[dict[str, Any], None]:
        """POST to /v1/chat/completions with stream=True and yield raw delta dicts."""
        session = async_get_clientsession(self._hass)
        endpoint = f"{self._base_url}/v1/chat/completions"
        payload = {
            "model": self._model,
            "messages": messages,
            "stream": True,
        }

        async with session.post(endpoint, json=payload) as response:
            response.raise_for_status()

            # Buffer partial lines — aiohttp yields arbitrary-size chunks.
            buffer = b""
            async for chunk in response.content.iter_any():
                buffer += chunk
                lines = buffer.split(b"\n")
                # The last element is either empty or an incomplete line; keep it.
                buffer = lines[-1]
                for raw_line in lines[:-1]:
                    line = raw_line.decode("utf-8").strip()
                    if not line.startswith("data: "):
                        continue
                    data = line[6:]
                    if data == "[DONE]":
                        return
                    try:
                        parsed = json.loads(data)
                    except json.JSONDecodeError:
                        _LOGGER.debug("Unparseable SSE chunk: %s", data)
                        continue
                    choices = parsed.get("choices")
                    if not choices:
                        continue
                    delta = choices[0].get("delta", {})
                    finish_reason = choices[0].get("finish_reason")
                    yield delta
                    if finish_reason == "stop":
                        return
