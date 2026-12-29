from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(os.environ.get("APA_BASE_DIR", r"C:\A.P.A"))
STATE_DIR = BASE_DIR / ".apa_state"
ARCHIVE_DIR = STATE_DIR / "archives"
HISTORY_FILE = STATE_DIR / "conversation_history.jsonl"
FACTS_FILE = STATE_DIR / "memory_facts.jsonl"
CHECKPOINT_FILE = STATE_DIR / "checkpoint.json"

EPHEMERAL_TEST_RE = re.compile(r"\b(ORION-77|KRONOS-12)\b", re.IGNORECASE)


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
            if isinstance(obj, dict):
                rows.append(obj)
        except Exception:
            continue
    return rows


def _write_json_atomic(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    tmp.replace(path)


def _write_jsonl_atomic(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    content = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
    if content:
        content += "\n"
    tmp.write_text(content, encoding="utf-8", newline="\n")
    tmp.replace(path)


def compact_history(keep_recent: int = 10) -> Dict[str, Any]:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

    rows = _read_jsonl(HISTORY_FILE)
    if not rows:
        return {"ok": True, "archived": False, "kept": 0, "facts_added": 0}

    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%d_%H%M%S")
    archive_path = ARCHIVE_DIR / f"conv_{stamp}.jsonl"
    shutil.copy2(HISTORY_FILE, archive_path)

    keep_n = max(2, min(int(keep_recent), 40))
    older = rows[:-keep_n] if len(rows) > keep_n else []
    recent = rows[-keep_n:]

    existing_facts = _read_jsonl(FACTS_FILE)
    seen_ids = {str(f.get("id") or "") for f in existing_facts}
    added = 0

    for item in older:
        role = str(item.get("role") or "unknown").strip()
        content = re.sub(r"\s+", " ", str(item.get("content") or "").strip())
        if not content or role == "tool":
            continue
        if EPHEMERAL_TEST_RE.search(content):
            continue
        snippet = content[:240]
        fid = hashlib.sha256(f"{role}:{snippet}".encode("utf-8")).hexdigest()[:12]
        if fid in seen_ids:
            continue
        seen_ids.add(fid)
        existing_facts.append(
            {
                "id": fid,
                "type": "episodic_summary",
                "role": role,
                "statement": snippet,
                "status": "active",
                "source_archive": archive_path.name,
                "updated_at": now.isoformat(),
            }
        )
        added += 1

    _write_jsonl_atomic(FACTS_FILE, existing_facts[-500:])
    _write_jsonl_atomic(HISTORY_FILE, recent)

    ckpt: Dict[str, Any] = {}
    if CHECKPOINT_FILE.exists():
        try:
            ckpt = json.loads(CHECKPOINT_FILE.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            ckpt = {}
    ckpt.update(
        {
            "updated_at": now.isoformat(),
            "note": "compact_3_layers",
            "last_archive": archive_path.name,
            "kept_recent": len(recent),
            "facts_total": len(existing_facts),
        }
    )
    _write_json_atomic(CHECKPOINT_FILE, ckpt)

    return {
        "ok": True,
        "archived": True,
        "archive_path": str(archive_path),
        "older_processed": len(older),
        "kept_recent": len(recent),
        "facts_added": added,
        "facts_total": len(existing_facts),
    }


def compile_workspace() -> Dict[str, Any]:
    cmd = [sys.executable, "-m", "compileall", "-q", str(BASE_DIR / "apa_core")]
    targets = [BASE_DIR / "apa_agent.py", BASE_DIR / "apa_agent_2.py"]
    existing_targets = [str(t) for t in targets if t.exists()]
    cmd.extend(existing_targets)

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    return {
        "ok": proc.returncode == 0,
        "returncode": proc.returncode,
        "stdout": (proc.stdout or "").strip(),
        "stderr": (proc.stderr or "").strip(),
    }