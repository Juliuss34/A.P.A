from __future__ import annotations
import json, py_compile, shutil, sys
from datetime import datetime
from pathlib import Path

BASE = Path(r"C:\A.P.A")
CORE = BASE / "apa_core"
TOOLS = CORE / "tools"
BACKUP = BASE / ".code_backups" / f"v5_clean_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
BACKUP.mkdir(parents=True, exist_ok=True)
TOOLS.mkdir(parents=True, exist_ok=True)

for name in ("apa_agent.py",):
    p = BASE / name
    if p.exists():
        shutil.copy2(p, BACKUP / name)

def w(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.replace("\r\n", "\n").lstrip("\n"), encoding="utf-8", newline="\n")

w(CORE / "__init__.py", '__version__ = "5.0"\n')

w(CORE / "config.py", """
from __future__ import annotations
import os
from datetime import datetime
from pathlib import Path

VERSION = "5.0"
BASE_DIR = Path(os.environ.get("APA_BASE_DIR", r"C:\\A.P.A")).resolve()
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
""")

w(TOOLS / "fs_ops.py", """
from __future__ import annotations
import json, os, shutil, subprocess, sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from apa_core import config as cfg

BLOCKED_PREFIXES = [
    Path(r"C:\\Windows").resolve(),
    Path(r"C:\\Program Files").resolve(),
    Path(r"C:\\Program Files (x86)").resolve(),
    Path(r"C:\\ProgramData").resolve(),
    Path(r"C:\\$RECYCLE.BIN").resolve(),
    Path(r"C:\\System Volume Information").resolve(),
]

def _resolve_any(raw: str) -> Optional[Path]:
    s = str(raw or "").strip().strip('"').strip("'")
    if not s:
        return None
    p = Path(os.path.expandvars(os.path.expanduser(s)))
    if not p.is_absolute():
        p = cfg.BASE_DIR / p
    return p.resolve()

def _is_blocked(p: Path) -> bool:
    for root in BLOCKED_PREFIXES:
        try:
            if p == root or root in p.parents:
                return True
        except Exception:
            continue
    return False

def _confirm(msg: str) -> bool:
    if cfg.CURRENT_SAFE_MODE:
        return False
    try:
        ans = input(f"\\n[PERMISSION o/N] {msg} : ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    return ans in ("o", "oui", "y", "yes")

def _audit(action: str, detail: Dict[str, Any]) -> None:
    try:
        cfg.NOTES_DIR.mkdir(parents=True, exist_ok=True)
        with cfg.AUDIT_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": cfg.now_iso(), "action": action, "detail": detail}, ensure_ascii=False) + "\\n")
    except OSError:
        pass

def _backup_file(p: Path) -> Optional[str]:
    if not p.exists() or not p.is_file():
        return None
    cfg.CODE_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    dst = cfg.CODE_BACKUP_DIR / f"{p.name}.{cfg.now_stamp()}.bak"
    shutil.copy2(p, dst)
    return str(dst)

def _pc_edit_file(args: Dict[str, Any]) -> str:
    p = _resolve_any(args.get("path", ""))
    if not p:
        return json.dumps({"status": "error", "reason": "chemin invalide"}, ensure_ascii=False)
    if _is_blocked(p):
        return json.dumps({"status": "blocked", "reason": "dossier systeme protege"}, ensure_ascii=False)
    mode = str(args.get("mode", "overwrite")).lower()
    content = str(args.get("content", ""))
    if not _confirm(f"Modifier/ecrire '{p}' (mode={mode}) ?"):
        return json.dumps({"status": "cancelled", "reason": "safe_mode_on" if cfg.CURRENT_SAFE_MODE else "user_declined"}, ensure_ascii=False)
    bak = _backup_file(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    if mode == "append" and p.exists():
        with p.open("a", encoding="utf-8") as f:
            f.write(content)
    else:
        p.write_text(content, encoding="utf-8")
    _audit("pc_edit_file", {"path": str(p), "mode": mode, "backup": bak})
    return json.dumps({"status": "ok", "path": str(p), "backup": bak}, ensure_ascii=False)

def _pc_move_file(args: Dict[str, Any]) -> str:
    src = _resolve_any(args.get("src", ""))
    dst = _resolve_any(args.get("dst", ""))
    if not src or not dst or not src.exists():
        return json.dumps({"status": "error", "reason": "source introuvable"}, ensure_ascii=False)
    if _is_blocked(src) or _is_blocked(dst):
        return json.dumps({"status": "blocked", "reason": "dossier systeme protege"}, ensure_ascii=False)
    if not _confirm(f"Deplacer '{src}' vers '{dst}' ?"):
        return json.dumps({"status": "cancelled", "reason": "safe_mode_on" if cfg.CURRENT_SAFE_MODE else "user_declined"}, ensure_ascii=False)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))
    _audit("pc_move_file", {"src": str(src), "dst": str(dst)})
    return json.dumps({"status": "ok", "src": str(src), "dst": str(dst)}, ensure_ascii=False)

def _pc_delete_file(args: Dict[str, Any]) -> str:
    p = _resolve_any(args.get("path", ""))
    if not p or not p.exists():
        return json.dumps({"status": "error", "reason": "cible introuvable"}, ensure_ascii=False)
    if _is_blocked(p):
        return json.dumps({"status": "blocked", "reason": "dossier systeme protege"}, ensure_ascii=False)
    recursive = bool(args.get("recursive", False))
    if not _confirm(f"SUPPRIMER '{p}' (recursive={recursive}) ?"):
        return json.dumps({"status": "cancelled", "reason": "safe_mode_on" if cfg.CURRENT_SAFE_MODE else "user_declined"}, ensure_ascii=False)
    bak = _backup_file(p) if p.is_file() else None
    if p.is_dir():
        shutil.rmtree(p) if recursive else p.rmdir()
    else:
        p.unlink()
    _audit("pc_delete_file", {"path": str(p), "backup": bak})
    return json.dumps({"status": "ok", "deleted": str(p), "backup": bak}, ensure_ascii=False)

def _pc_install_package(args: Dict[str, Any]) -> str:
    pkg = str(args.get("package", "")).strip()
    if not pkg:
        return json.dumps({"status": "error", "reason": "package manquant"}, ensure_ascii=False)
    if not _confirm(f"Installer le paquet Python '{pkg}' via pip ?"):
        return json.dumps({"status": "cancelled", "reason": "safe_mode_on" if cfg.CURRENT_SAFE_MODE else "user_declined"}, ensure_ascii=False)
    proc = subprocess.run([sys.executable, "-m", "pip", "install", pkg], capture_output=True, text=True, timeout=180)
    _audit("pc_install_package", {"package": pkg, "rc": proc.returncode})
    return json.dumps({"status": "ok" if proc.returncode == 0 else "error", "rc": proc.returncode, "output": (proc.stdout + proc.stderr)[-1500:]}, ensure_ascii=False)

FS_TOOLS: List[Dict[str, Any]] = [
    {"type": "function", "function": {"name": "pc_edit_file", "description": "Modifie ou ecrit un fichier hors dossiers systeme Windows (o/N).", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}, "mode": {"type": "string", "enum": ["overwrite", "append"]}}, "required": ["path", "content"]}}},
    {"type": "function", "function": {"name": "pc_move_file", "description": "Deplace un fichier ou dossier hors dossiers systeme Windows (o/N).", "parameters": {"type": "object", "properties": {"src": {"type": "string"}, "dst": {"type": "string"}}, "required": ["src", "dst"]}}},
    {"type": "function", "function": {"name": "pc_delete_file", "description": "Supprime un fichier ou dossier hors dossiers systeme Windows (o/N).", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "recursive": {"type": "boolean"}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "pc_install_package", "description": "Installe un paquet Python via pip (o/N).", "parameters": {"type": "object", "properties": {"package": {"type": "string"}}, "required": ["package"]}}},
]

FS_DISPATCH: Dict[str, Callable[[Dict[str, Any]], str]] = {
    "pc_edit_file": _pc_edit_file,
    "pc_move_file": _pc_move_file,
    "pc_delete_file": _pc_delete_file,
    "pc_install_package": _pc_install_package,
}
""")

w(TOOLS / "__init__.py", """
from __future__ import annotations
import json
from typing import Any, Callable, Dict, List, Optional
from apa_core import config as cfg
from apa_core.tools.fs_ops import FS_DISPATCH, FS_TOOLS

try:
    from apa_core.tools.v45 import V45_DISPATCH, V45_TOOLS
except Exception:
    V45_DISPATCH, V45_TOOLS = {}, []

def _runtime_capabilities(_: Dict[str, Any]) -> str:
    return json.dumps({
        "version": cfg.VERSION,
        "model": cfg.MODEL,
        "safe_mode": cfg.CURRENT_SAFE_MODE,
        "tools": sorted(TOOL_NAMES),
    }, ensure_ascii=False)

TOOLS: List[Dict[str, Any]] = [
    {"type": "function", "function": {"name": "runtime_capabilities", "description": "Etat et outils actifs de la V5.", "parameters": {"type": "object", "properties": {}, "required": []}}},
    *V45_TOOLS,
    *FS_TOOLS,
]
TOOL_NAMES = {t["function"]["name"] for t in TOOLS}

def build_dispatch(guard: Optional[Any] = None) -> Dict[str, Callable[[Dict[str, Any]], str]]:
    d: Dict[str, Callable[[Dict[str, Any]], str]] = {"runtime_capabilities": _runtime_capabilities}
    d.update(V45_DISPATCH)
    d.update(FS_DISPATCH)
    return d

TOOL_DISPATCH = build_dispatch()

def exec_tool(name: str, args: Dict[str, Any], turn_id: int = 1, guard: Optional[Any] = None, dispatch: Optional[Dict[str, Callable[[Dict[str, Any]], str]]] = None) -> str:
    active = dispatch or TOOL_DISPATCH
    fn = active.get(name)
    if fn is None:
        return json.dumps({"error": f"Outil inexistant : {name}"}, ensure_ascii=False)
    try:
        return fn(args if isinstance(args, dict) else {})
    except Exception as exc:
        return json.dumps({"error": f"{name}: {exc}"}, ensure_ascii=False)
""")

w(BASE / "apa_agent.py", """
from __future__ import annotations
import json, py_compile, urllib.request
from typing import Any, Dict, List
from apa_core import config as cfg
from apa_core.tools import TOOL_NAMES, TOOLS, build_dispatch, exec_tool

def call_ollama(history: List[Dict[str, Any]]) -> Dict[str, Any]:
    payload = {
        "model": cfg.MODEL,
        "messages": history[-cfg.PAYLOAD_MAX_MESSAGES:],
        "tools": TOOLS,
        "stream": False,
        "keep_alive": int(cfg.KEEP_ALIVE) if str(cfg.KEEP_ALIVE).lstrip("-").isdigit() else cfg.KEEP_ALIVE,
        "options": {"num_ctx": cfg.NUM_CTX, "num_predict": cfg.DEFAULT_NUM_PREDICT, "temperature": 0.2},
    }
    req = urllib.request.Request(cfg.OLLAMA_URL, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=cfg.LLM_TIMEOUT_SEC) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    return data.get("message") or {"role": "assistant", "content": ""}

def main() -> None:
    cfg.NOTES_DIR.mkdir(parents=True, exist_ok=True)
    dispatch = build_dispatch()
    history: List[Dict[str, Any]] = [{
        "role": "system",
        "content": (
            "Tu es A.P.A V5. Outils : " + ", ".join(sorted(TOOL_NAMES))
            + ". Pour modifier, deplacer, supprimer un fichier hors notes ou installer un paquet, "
            "appelle l'outil correspondant (permission o/N). Respecte le mode safe."
        ),
    }]
    print(f"A.P.A V{cfg.VERSION} pret ({cfg.MODEL}) | safe={'ON' if cfg.CURRENT_SAFE_MODE else 'OFF'} | outils={len(TOOL_NAMES)}")
    turn_id = 0
    while True:
        try:
            user_input = input("\\nToi > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user_input:
            continue
        low = user_input.lower()
        if low in {"/quit", "exit", "quit"}:
            break
        if low == "/status":
            print(json.dumps({"version": cfg.VERSION, "model": cfg.MODEL, "safe_mode": cfg.CURRENT_SAFE_MODE, "tools": sorted(TOOL_NAMES)}, ensure_ascii=False, indent=2))
            continue
        if low == "/tools":
            print(", ".join(sorted(TOOL_NAMES)))
            continue
        if low == "/doctor":
            try:
                py_compile.compile(str(cfg.BASE_DIR / "apa_agent.py"), doraise=True)
                print("[DOCTOR] V5 OK")
            except Exception as exc:
                print(f"[DOCTOR] ERREUR: {exc}")
            continue
        if low.startswith("/safe"):
            arg = user_input[5:].strip().lower()
            cfg.CURRENT_SAFE_MODE = True if arg in {"on", "1", "true"} else (False if arg in {"off", "0", "false"} else not cfg.CURRENT_SAFE_MODE)
            print(f"[MODE SAFE] {'ON' if cfg.CURRENT_SAFE_MODE else 'OFF'}")
            continue
        turn_id += 1
        history.append({"role": "user", "content": user_input})
        for _ in range(cfg.MAX_TOOL_CALLS_PER_TURN + 2):
            try:
                msg = call_ollama(history)
            except Exception as exc:
                print(f"\\n[Erreur Ollama] {exc}")
                break
            tcs = msg.get("tool_calls") or []
            history.append({"role": "assistant", "content": msg.get("content", ""), "tool_calls": tcs})
            if msg.get("content"):
                print(f"\\nA.P.A > {msg['content']}")
            if not tcs:
                break
            for tc in tcs:
                fn = tc.get("function", {})
                name = str(fn.get("name", ""))
                raw_args = fn.get("arguments", {})
                args = json.loads(raw_args) if isinstance(raw_args, str) else (raw_args or {})
                print(f"\\n[Outil] {name}")
                res = exec_tool(name, args, turn_id=turn_id, dispatch=dispatch)
                history.append({"role": "tool", "name": name, "content": res})

if __name__ == "__main__":
    main()
""")

for target in (CORE, BASE / "apa_agent.py"):
    py_compile.compile(str(target), doraise=True)

sys.path.insert(0, str(BASE))
from apa_core.tools import TOOL_NAMES
print(f"[OK] V5 compilee. Backup: {BACKUP}")
print("TOOLS:", sorted(TOOL_NAMES))
