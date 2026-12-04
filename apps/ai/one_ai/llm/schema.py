from enum import Enum

from pydantic import BaseModel, ConfigDict

class IntentName(str, Enum):
    APP_OPEN = "app_open"
    FILE_SEARCH = "file_search"
    SYSTEM_COMMAND = "system_command"
    CHAT = "chat"
    DOCUMENT_CREATE= "document_create"
    UNKNOWN = "unknown"

DOCUMENT_FORMAT: tuple[str, ...]= ("", "docx", "txt", "pdf")
DOCUMENT_FOLDERS: tuple[str, ...]= ("", "desktop", "downloads", "documents")

SYSTEM_COMMAND_KEYS: tuple[str, ...] = (
    "lock",
    "sleep",
    "shutdown",
    "restart",
    "volume_up",
    "volume_down",
    "volume_mute",
)

class IntentParams(BaseModel):
    model_config = ConfigDict(extra = "ignore")

    name: str = ""
    query: str = ""
    cmd: str = ""
    response: str = ""
    topic: str = ""
    format: str = ""
    folder: str = ""

class IntentResult(BaseModel):
    model_config = ConfigDict(extra = "ignore")

    intent: IntentName
    params: IntentParams = IntentParams()

INTENT_JSON_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "intent": {
            "type": "string",
            "enum": [intent.value for intent in IntentName],
        },
        "params": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "query": {"type": "string"},
                "cmd": {"type": "string"},
                "response": {"type": "string"},
                "topic": {"type": "string"},
                "format": {"type": "string", "enum": list(DOCUMENT_FORMAT)},
                "folder": {"type": "string", "enum": list(DOCUMENT_FOLDERS)},
            },
            "required": ["name", "query", "cmd", "response", "topic", "format", "folder"],
            "additionalProperties": False,
        },
    },
    "required": ["intent", "params"],
    "additionalProperties": False,
}

def unknown_result() -> IntentResult:
    return IntentResult(intent = IntentName.UNKNOWN, params = IntentParams())