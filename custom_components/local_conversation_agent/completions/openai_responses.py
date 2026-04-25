"""OpenAI Responses API streaming client."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncGenerator
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

_LOGGER = logging.getLogger(__name__)


class OpenAIResponsesClient:
    """HTTP client for the OpenAI /v1/responses streaming endpoint."""

    def __init__(
        self, hass: HomeAssistant, url: str, model: str, api_key: str | None = None
    ) -> None:
        self._hass = hass
        self._base_url = url.rstrip("/")
        self._model = model
        self._api_key = api_key

    async def stream(
        self,
        messages: list[dict[str, Any]],
    ) -> AsyncGenerator[dict[str, Any], None]:
        """POST to /v1/responses with stream=True and yield content delta dicts."""
        session = async_get_clientsession(self._hass)
        endpoint = f"{self._base_url}/v1/responses"
        headers: dict[str, str] = {}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        payload = {"model": self._model, "input": messages, "stream": True}

        async with session.post(endpoint, json=payload, headers=headers) as response:
            response.raise_for_status()

            buffer = b""
            current_event: str | None = None
            async for chunk in response.content.iter_any():
                buffer += chunk
                lines = buffer.split(b"\n")
                buffer = lines[-1]
                for raw_line in lines[:-1]:
                    line = raw_line.decode("utf-8").strip()
                    if line.startswith("event: "):
                        current_event = line[7:]
                    elif line.startswith("data: "):
                        data = line[6:]
                        if current_event == "response.done":
                            return
                        if current_event == "response.output_text.delta":
                            try:
                                parsed = json.loads(data)
                            except json.JSONDecodeError:
                                _LOGGER.debug("Unparseable SSE chunk: %s", data)
                                current_event = None
                                continue
                            delta = parsed.get("delta", "")
                            if delta:
                                yield {"content": delta}
                        current_event = None
