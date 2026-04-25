"""Constants for the Local Conversation Agent integration."""

DOMAIN = "local_conversation_agent"

CONF_URL = "url"
CONF_API_KEY = "api_key"
CONF_API_TYPE = "api_type"
CONF_MODEL = "model"

API_TYPE_GENERIC = "generic_completion"
API_TYPE_ANTHROPIC = "anthropic_messages"
API_TYPE_OPENAI = "openai_responses"
API_TYPE_OLLAMA = "ollama"
API_TYPE_LMSTUDIO = "lmstudio"

API_TYPES = [
    {"value": API_TYPE_GENERIC, "label": "Generic Completion API"},
    {"value": API_TYPE_ANTHROPIC, "label": "Anthropic Messages API"},
    {"value": API_TYPE_OPENAI, "label": "OpenAI Responses API"},
    {"value": API_TYPE_OLLAMA, "label": "Ollama API"},
    {"value": API_TYPE_LMSTUDIO, "label": "LMStudio API"},
]

DEFAULT_URL = "http://localhost:11434"
DEFAULT_API_TYPE = API_TYPE_OLLAMA
DEFAULT_MODEL = ""
