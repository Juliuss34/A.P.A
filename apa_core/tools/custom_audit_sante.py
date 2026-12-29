from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(r"C:\A.P.A")

def audit_sante(base_dir: str = r"C:\A.P.A", log_file: str = "audit.jsonl") -> dict:
    root = Path(base_dir)
    log_path = Path(log_file)
    if not log_path.is_absolute():
        log_path = root / log_path

    valid_lines = 0
    invalid_lines = 0
    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if not s:
                continue
            try:
                json.loads(s)
                valid_lines += 1
            except Exception:
                invalid_lines += 1

    custom_files = sorted(p.name for p in (root / "apa_core" / "tools").glob("custom_*.py")) if (root / "apa_core" / "tools").exists() else []
    state_dir = root / ".apa_state"

    return {
        "timestamp": datetime.now().isoformat(),
        "base_exists": root.exists(),
        "audit_exists": log_path.exists(),
        "audit_valid_lines": valid_lines,
        "audit_invalid_lines": invalid_lines,
        "custom_tools_files": custom_files,
        "checkpoint_exists": (state_dir / "checkpoint.json").exists(),
        "history_exists": (state_dir / "conversation_history.jsonl").exists(),
    }

TOOLS = {
    "custom_audit_sante": audit_sante,
}
