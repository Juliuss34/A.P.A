from __future__ import annotations

import json
import tempfile
from pathlib import Path

from apa_core import config as cfg
from apa_core.guard import ToolGuard
from apa_core.tools import TOOL_DISPATCH, TOOL_NAMES, TOOLS, build_dispatch, exec_tool

def main() -> None:
    declared = {t["function"]["name"] for t in TOOLS}
    assert declared == TOOL_NAMES, "Mismatch TOOLS vs TOOL_NAMES"
    assert TOOL_NAMES.issubset(set(TOOL_DISPATCH.keys())), "Outil declare absent de TOOL_DISPATCH"
    for v45_name in ("v45_user_profile", "v45_finance_quote", "v45_weather_forecast", "v45_news_digest"):
        assert v45_name in TOOL_NAMES, f"Outil V4.5 manquant : {v45_name}"

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        cfg.NOTES_DIR = tmp_path / "notes"
        cfg.BACKUP_DIR = cfg.NOTES_DIR / ".backups"
        cfg.TRASH_DIR = cfg.NOTES_DIR / ".trash"
        cfg.AUDIT_LOG = cfg.NOTES_DIR / "audit.jsonl"
        cfg.NOTES_DIR.mkdir(parents=True, exist_ok=True)
        note = cfg.NOTES_DIR / "test.md"
        note.write_text("bonjour v5", encoding="utf-8")

        guard = ToolGuard()
        dispatch = build_dispatch(guard)
        guard.reset_turn(1)

        r1 = exec_tool("read_note", {"filename": "test.md"}, turn_id=1, guard=guard, dispatch=dispatch)
        assert "bonjour v5" in r1
        # Deuxieme appel : garde anti-doublon ou cache
        r2 = exec_tool("read_note", {"filename": "test.md"}, turn_id=1, guard=guard, dispatch=dispatch)
        assert "[GARDE]" in r2 or "[CACHE]" in r2

        cfg.CURRENT_SAFE_MODE = True
        r3 = json.loads(exec_tool("create_note", {"filename": "blocked.md", "content": "x"}, turn_id=2, guard=guard, dispatch=dispatch))
        assert r3.get("status") == "cancelled"

    print("SMOKE_V5_OK")

if __name__ == "__main__":
    main()