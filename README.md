# Local Conversation Agent

A HomeAssistant custom integration that wires any local (or self-hosted) LLM into the HA [Conversation](https://www.home-assistant.io/integrations/conversation/) system, with full streaming support.

## Features

- Streams assistant responses token-by-token via HA's `async_add_delta_content_stream`
- Supports multiple LLM backends through a common config-flow UI
- Optional API key for backends that require authentication

## Supported backends

| API Type | Endpoint | Protocol | Auth |
|---|---|---|---|
| Generic Completion API | `{url}/v1/chat/completions` | SSE | — |
| OpenAI Responses API | `{url}/v1/responses` | SSE | Bearer token |
| Anthropic Messages API | `{url}/v1/messages` | SSE | `x-api-key` header |
| Ollama API | `{url}/api/generate` | NDJSON | — |
| LMStudio API | `{url}/api/v1/chat` | SSE | Bearer token (optional) |

## Installation

1. Copy `custom_components/local_conversation_agent/` into your HA `config/custom_components/` directory.
2. Restart HomeAssistant.
3. Go to **Settings → Devices & Services → Add Integration** and search for **Local Conversation Agent**.
4. Go to **Settings → Voice Assistants"**, create/edit an "**Assist**", you'll find the new integration in the list of **Converation agent**s

## Configuration

The config flow asks for:

| Field | Description |
|---|---|
| **URL** | Base URL of the LLM server, e.g. `http://localhost:1234` |
| **API Key** | Optional — leave blank if not required |
| **API Type** | Select the backend from the list above |
| **Model** | Model name/ID to pass in each request |

## Architecture

```
conversation.py          — ConversationEntity; builds client, drives streaming
config_flow.py           — UI config flow
const.py                 — Domain constants, API type registry
completions/
  generic.py             — OpenAI-compatible /v1/chat/completions client
  openai_responses.py    — OpenAI Responses API client
  anthropic.py           — Anthropic Messages API client
  ollama.py              — Ollama /api/generate client
  lmstudio.py            — LMStudio /api/v1/chat client
```

Each client in `completions/` is a self-contained class with a single `stream(messages)` async generator that yields OpenAI-style delta dicts (`{"content": "..."}"`). `conversation.py` is backend-agnostic beyond the factory function `_build_client()`.
