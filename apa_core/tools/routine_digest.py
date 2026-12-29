from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

BASE_DIR = Path(os.environ.get("APA_BASE_DIR", r"C:\A.P.A"))
STATE_DIR = BASE_DIR / ".apa_state"
REPORTS_DIR = BASE_DIR / "reports"


def run_routine_digest() -> Dict[str, Any]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    date_str = now.strftime("%Y-%m-%d")

    ckpt_path = STATE_DIR / "checkpoint.json"
    checkpoint: Dict[str, Any] = {}
    if ckpt_path.exists():
        try:
            checkpoint = json.loads(ckpt_path.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            checkpoint = {"error": "checkpoint illisible"}

    idx_path = REPORTS_DIR / "reports_index.json"
    reports_count = 0
    if idx_path.exists():
        try:
            data = json.loads(idx_path.read_text(encoding="utf-8", errors="replace"))
            if isinstance(data, list):
                reports_count = len(data)
        except Exception:
            reports_count = 0

    usage = shutil.disk_usage(str(BASE_DIR if BASE_DIR.exists() else Path("C:\\")))
    free_gb = round(usage.free / (1024**3), 2)

    audit_script = BASE_DIR / "custom_audit_sante.py"
    digest: Dict[str, Any] = {
        "ok": True,
        "generated_at": now.isoformat(),
        "base_dir": str(BASE_DIR),
        "free_disk_gb": free_gb,
        "reports_indexed": reports_count,
        "audit_script_present": audit_script.exists(),
        "checkpoint": checkpoint,
    }

    out_file = REPORTS_DIR / f"routine_{date_str}.json"
    tmp = out_file.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(digest, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    tmp.replace(out_file)
    digest["snapshot_path"] = str(out_file)
    return digest