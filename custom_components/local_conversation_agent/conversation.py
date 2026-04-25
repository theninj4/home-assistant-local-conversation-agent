"""Local Conversation Agent entity."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from typing import Any, Literal

from homeassistant.components import conversation
from homeassistant.components.conversation import (
    ChatLog,
    ConversationEntity,
    ConversationInput,
    ConversationResult,
    async_get_chat_log,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import MATCH_ALL
from homeassistant.core import HomeAssistant
from homeassistant.helpers import intent
from homeassistant.helpers.chat_session import async_get_chat_session
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .completions.anthropic import AnthropicCompletionClient
from .completions.generic import GenericCompletionClient
from .completions.lmstudio import LMStudioCompletionClient
from .completions.ollama import OllamaCompletionClient
from .completions.openai_responses import OpenAIResponsesClient
from .const import API_TYPE_ANTHROPIC, API_TYPE_LMSTUDIO, API_TYPE_OLLAMA, API_TYPE_OPENAI, CONF_API_KEY, CONF_API_TYPE, CONF_MODEL, CONF_URL

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Local Conversation Agent entity."""
    async_add_entities([LocalConversationAgent(config_entry)])


class LocalConversationAgent(
    ConversationEntity,
    conversation.AbstractConversationAgent,
):
    """Local LLM conversation agent."""

    _attr_supports_streaming = True

    def __init__(self, entry: ConfigEntry) -> None:
        self._entry = entry
        self._attr_unique_id = entry.entry_id
        self._attr_name = entry.title

    @property
    def supported_languages(self) -> list[str] | Literal["*"]:
        return MATCH_ALL

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        conversation.async_set_agent(self.hass, self._entry, self)

    async def async_will_remove_from_hass(self) -> None:
        conversation.async_unset_agent(self.hass, self._entry)
        await super().async_will_remove_from_hass()

    async def async_process(self, user_input: ConversationInput) -> ConversationResult:
        with (
            async_get_chat_session(self.hass, user_input.conversation_id) as session,
            async_get_chat_log(self.hass, session, user_input) as chat_log,
        ):
            return await self._async_handle_message(user_input, chat_log)

    async def _async_handle_message(
        self,
        user_input: ConversationInput,
        chat_log: ChatLog,
    ) -> ConversationResult:
        client = _build_client(self.hass, self._entry)
        messages = _messages_from_chat_log(chat_log)

        try:
            async for _ in chat_log.async_add_delta_content_stream(
                self.entity_id,
                _delta_stream(client.stream(messages)),
            ):
                pass  # tool calls would be handled here; not needed for now
        except Exception as err:
            _LOGGER.error("Error communicating with LLM endpoint: %s", err)
            intent_response = intent.IntentResponse(language=user_input.language)
            intent_response.async_set_error(
                intent.IntentResponseErrorCode.UNKNOWN,
                f"Sorry, I couldn't reach the LLM: {err}",
            )
            return ConversationResult(response=intent_response)

        intent_response = intent.IntentResponse(language=user_input.language)
        last = chat_log.content[-1]
        if isinstance(last, conversation.AssistantContent):
            intent_response.async_set_speech(last.content or "")
        else:
            intent_response.async_set_speech("")

        return ConversationResult(
            response=intent_response,
            conversation_id=chat_log.conversation_id,
            continue_conversation=chat_log.continue_conversation,
        )


def _build_client(
    hass: HomeAssistant, entry: ConfigEntry
) -> GenericCompletionClient | AnthropicCompletionClient | OllamaCompletionClient | OpenAIResponsesClient | LMStudioCompletionClient:
    url = entry.data[CONF_URL]
    model = entry.data[CONF_MODEL]
    if entry.data.get(CONF_API_TYPE) == API_TYPE_ANTHROPIC:
        return AnthropicCompletionClient(hass, url, model, entry.data.get(CONF_API_KEY))
    if entry.data.get(CONF_API_TYPE) == API_TYPE_OLLAMA:
        return OllamaCompletionClient(hass, url, model)
    if entry.data.get(CONF_API_TYPE) == API_TYPE_OPENAI:
        return OpenAIResponsesClient(hass, url, model, entry.data.get(CONF_API_KEY))
    if entry.data.get(CONF_API_TYPE) == API_TYPE_LMSTUDIO:
        return LMStudioCompletionClient(hass, url, model, entry.data.get(CONF_API_KEY))
    return GenericCompletionClient(hass, url, model)


async def _delta_stream(
    raw: AsyncGenerator[dict[str, Any], None],
) -> AsyncGenerator[dict[str, Any], None]:
    """Convert raw OpenAI delta dicts to the format HA's ChatLog expects."""
    first = True
    async for delta in raw:
        if first:
            yield {"role": "assistant"}
            first = False
        if delta.get("content"):
            yield {"content": delta["content"]}


def _messages_from_chat_log(chat_log: ChatLog) -> list[dict[str, Any]]:
    """Flatten a ChatLog into OpenAI-style message dicts."""
    messages: list[dict[str, Any]] = []
    for content in chat_log.content:
        if content.role == "system":
            messages.append({"role": "system", "content": content.content or ""})
        elif content.role == "user":
            messages.append({"role": "user", "content": content.content or ""})
        elif content.role == "assistant" and content.content:
            messages.append({"role": "assistant", "content": content.content})
    return messages
