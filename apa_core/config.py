from __future__ import annotations
import os
from datetime import datetime
from pathlib import Path

VERSION = "5.0"
BASE_DIR = Path(os.environ.get("APA_BASE_DIR", Path(__file__).resolve().parents[1])).resolve()
ACTIVE_USER_ID = os.environ.get("APA_USER_ID", "default").strip() or "default"
USER_HOME = Path.home()

USERS_DIR = BASE_DIR / "users"
USER_DIR = USERS_DIR / ACTIVE_USER_ID
NOTES_DIR = USER_DIR / "notes"
SESSIONS_DIR = USER_DIR / "sessions"
BACKUP_DIR = NOTES_DIR / ".backups"
TRASH_DIR = NOTES_DIR / ".trash"
AUDIT_LOG = NOTES_DIR / "audit.jsonl"
ARCHIVES_DIR = BASE_DIR / "archives"
SHARED_DIR = BASE_DIR / "shared"
PROPOSALS_DIR = BASE_DIR / "proposals"
CODE_BACKUP_DIR = BASE_DIR / ".code_backups"
CHECKPOINTS_DIR = USER_DIR / "checkpoints"
CONTINUOUS_NOTES_MD = NOTES_DIR / "journal-continu.md"

MODEL = os.environ.get("APA_MODEL", "apa-ctx:latest")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/chat")
NUM_CTX = int(os.environ.get("APA_NUM_CTX", "16384"))
KEEP_ALIVE = os.environ.get("APA_KEEP_ALIVE", "-1")
DEFAULT_NUM_PREDICT = int(os.environ.get("APA_NUM_PREDICT", "2048"))
MAX_TOOL_CALLS_PER_TURN = int(os.environ.get("APA_MAX_TOOL_CALLS_PER_TURN", "6"))
MAX_TOOL_OUTPUT_CHARS = int(os.environ.get("APA_TOOL_RESULT_MAX_CHARS", "6000"))
PAYLOAD_MAX_MESSAGES = int(os.environ.get("APA_PAYLOAD_MAX_MESSAGES", "28"))
HTTP_TIMEOUT_SEC = int(os.environ.get("APA_HTTP_TIMEOUT", "12"))
LLM_TIMEOUT_SEC = float(os.environ.get("APA_LLM_TIMEOUT", "180"))
BACKUP_ROTATION_KEEP = int(os.environ.get("APA_BACKUP_KEEP", "20"))

CURRENT_SAFE_MODE = False
RESPONSE_STYLE = "detaille"

def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def now_stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")
